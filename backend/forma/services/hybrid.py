"""Compile an independent hybrid recipe against canonical Project.nets.
PCB islands are derived from fresh routed edges, not from intended net labels.
"""
from collections import defaultdict
from hashlib import sha256
import json
from ..domain.models import Project
from ..domain.hybrid import HybridRecipe
from ..domain.prototyping import PrototypeRecipe,PrototypeRoutingOptions
from .electronics import CircuitService
from .layout import LayoutService
from .prototyping import PrototypeService,UnionFind
from .prototype_routing import route_prototype
from .erc import ERCService

def key(e):return (e.instance_id,e.pin)

def compile_hybrid(project,recipe):
    project=Project.model_validate(project.model_dump());recipe=HybridRecipe.model_validate(recipe.model_dump())
    instances={i.id:i for i in project.instances};comps={c.id:c for c in project.components}
    boards=[b.model_dump() for b in recipe.boards];placements=[p.model_dump() for p in recipe.placements];reports=[]
    for carrier in recipe.carriers:
        if any(i not in instances for i in carrier.instances):raise ValueError(f'{carrier.id}: istanza inesistente')
        ins=[instances[i] for i in carrier.instances];owned=set(carrier.instances)
        known={(i.id,p.number) for i in ins for p in comps[i.component_id].pins}
        order=[key(t.endpoint) for t in carrier.terminals]
        if set(order)!=known:raise ValueError(f'{carrier.id}: elencare tutti i pin, inclusi quelli interni, nell’ordine stabile dei terminali')
        modes=[t.mode for t in carrier.terminals];groups=[];layout=None
        if carrier.kind=='pcb':
            # Local subproject carries only actual internal nets; crossing singleton nets remain external.
            nets=[]
            for n in project.nets:
                ends=[e for e in n.endpoints if e.instance_id in owned]
                if len(ends)>=2:nets.append(n.model_copy(update={'endpoints':ends}))
            sub=Project(id=project.id,name=project.name,method='pcb',components=[comps[c] for c in sorted({i.component_id for i in ins})],instances=[i.model_copy(update={'carrier':None,'elevation':0,'cable_pins':[],'internal_ports':[]}) for i in ins],nets=nets,layout=project.layout,enclosure=project.enclosure)
            plan=LayoutService(CircuitService()).plan(sub)
            if not plan.board or any(i.severity=='error' for i in plan.issues) or not all(p.verified_footprint for p in plan.pads) or not all(comps[i.component_id].verified for i in ins):
                raise ValueError(f'{carrier.id}: PCB non validato (DRC, footprint o componenti non confermati): '+', '.join(i.code for i in plan.issues))
            pads={key(p.endpoint):p for p in plan.pads};board=plan.board;thickness=board.thickness;rect=[board.xmin,board.ymin,board.xmax,board.ymax];height=max(0,plan.max_z-plan.mounting_z)
            positions=[]
            for k,mode in zip(order,modes):
                pad=pads[k]
                if mode=='solder' and not pad.drill:raise ValueError(f'{carrier.id}: terminale esterno {k} non THT')
                positions.append([pad.x,pad.y,-thickness if mode=='solder' else 0])
            uf=UnionFind()
            for edge in plan.connections:
                if edge.status!='planned' or edge.kind!='copper' or not edge.copper:raise ValueError(f'{carrier.id}: pista interna non instradata')
                uf.join(key(edge.start),key(edge.end))
            islands=defaultdict(list)
            for i,k in enumerate(order):islands[uf.root(k)].append([0,i])
            groups=[g for g in islands.values() if len(g)>1]
            # Require all intended local connections, not merely a report without errors.
            if any(len({uf.root(key(e)) for e in n.endpoints})!=1 for n in nets):raise ValueError(f'{carrier.id}: continuità PCB interna incompleta')
            layout=plan.model_dump(mode='json')
        else:
            i=ins[0];c=comps[i.component_id];pins={p.number:p for p in c.pins}
            # Module frame uses its declared component pin coordinates; no inferred shorts inside a module.
            thickness=c.height;rect=[-c.width/2,-c.length/2,c.width/2,c.length/2];height=0
            positions=[[pins[k[1]].x,pins[k[1]].y,0] for k in order]
            exposed=[tuple(pos) for pos,mode in zip(positions,modes) if mode!='internal']
            if len(exposed)!=len(set(exposed)):raise ValueError(f'{carrier.id}: coordinate terminali esterni coincidenti')
        boards.append(dict(id=carrier.id,kind='terminal_block',rows=1,columns=len(order),origin=carrier.origin,rotation=carrier.rotation,thickness=thickness,terminal_rect=rect,terminal_height=height,terminal_positions=positions,terminal_modes=modes,groups=groups))
        for j,t in enumerate(carrier.terminals):placements.append(dict(endpoint=t.endpoint.model_dump(),hole=dict(board=carrier.id,row=0,column=j)))
        reports.append(dict(id=carrier.id,kind=carrier.kind,terminals=[dict(column=j,endpoint=t.endpoint.model_dump(),mode=t.mode) for j,t in enumerate(carrier.terminals)],internal_groups=groups,layout=layout))
    compiled=PrototypeRecipe(boards=boards,placements=placements,mounts=recipe.mounts,wires=[w.model_dump(exclude={'first_terminal','second_terminal'}) for w in recipe.wires])
    # Explicit carriers do not permit jumpers pretending a soldered termination is a plug.
    from ..domain.prototyping import terminal_mode
    byid={b.id:b for b in compiled.boards}
    for w in compiled.wires:
        if any(byid[h.board].kind=='terminal_block' for h in (w.first,w.second)):
            modes={terminal_mode(byid[h.board],h.column) for h in (w.first,w.second)}
            expected='jumper' if modes=={'plug'} else 'soldered_wire' if modes=={'solder'} else 'hybrid_wire'
            if w.kind!=expected:raise ValueError('Terminazioni del collegamento carrier incompatibili')
    return compiled,reports

def check_hybrid(project,recipe):
    compiled,carriers=compile_hybrid(project,recipe)
    report=PrototypeService().check(project,compiled)
    return dict(carriers=carriers,physical=report,erc=ERCService().check(project),note='PCB generato dal layout corrente; moduli e terminali nominali dichiarati, non reverse engineering. Verificare hardware reale.')

def route_hybrid(project,recipe,options=None):
    recipe=HybridRecipe.model_validate(recipe.model_dump());options=PrototypeRoutingOptions.model_validate((options or PrototypeRoutingOptions()).model_dump())
    compiled,carriers=compile_hybrid(project,recipe);r=route_prototype(project,compiled,options)
    carrier_byid={c.id:c for c in recipe.carriers}
    def bind(w):
        w=dict(w)
        for side in ('first','second'):
            h=w[side];c=carrier_byid.get(h['board'])
            w[side+'_terminal']=c.terminals[h['column']].endpoint.model_dump(mode='json') if c else None
        return w
    for a in r['added']:a['wire']=bind(a['wire'])
    result=HybridRecipe.model_validate({**recipe.model_dump(),'boards':[b for b in r['recipe']['boards'] if b['kind']!='terminal_block'],'wires':[bind(w) for w in r['recipe']['wires']]})
    r['recipe']=result.model_dump(mode='json');r['carriers']=carriers;r['erc']=ERCService().check(project)
    r.pop('approval_token',None)
    r['approval_token']=sha256(json.dumps(dict(project=project.model_dump(mode='json'),recipe=recipe.model_dump(mode='json'),options=options.model_dump(mode='json'),proposal=r),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    return r

def approve_hybrid(project,recipe,options,approval_token,*,confirmed=False,allow_partial=False):
    if confirmed is not True:raise ValueError('Approvazione esplicita necessaria')
    r=route_hybrid(project,recipe,options)
    if r['approval_token']!=approval_token:raise ValueError('Proposta obsoleta o modificata: ricalcolare')
    if r['status']=='blocked' or (r['status']=='partial' and allow_partial is not True):raise ValueError('Proposta bloccata o parziale non approvata')
    return r
