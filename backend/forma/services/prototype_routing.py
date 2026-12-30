"""Conservative connection suggestions, not a 3D wire path or soldering certification."""
from collections import defaultdict
from itertools import combinations
from math import dist
from hashlib import sha256
import json
from .stripboard_planning import plan_strip_cuts
from ..domain.prototyping import PrototypeRecipe, PrototypeRoutingOptions, PrototypeWire, terminal_mode
from ..domain.models import Project
from .prototype_geometry import axes, hole_point
from .prototyping import PrototypeService, UnionFind, intrinsic_groups

PAIR_BUDGET = 300_000
CANDIDATE_LIMIT = 32


def route_prototype(project: Project, recipe: PrototypeRecipe, options: PrototypeRoutingOptions | None = None):
    """Return a new recipe; never remove a manual wire or change the canonical netlist.

    Search only existing conductive islands with a logical net; no hidden copper edits.
    A bounded greedy search selects feasible ends, not a global optimum.
    """
    project = Project.model_validate(project.model_dump())
    recipe = PrototypeRecipe.model_validate(recipe.model_dump())
    opts = PrototypeRoutingOptions.model_validate((options or PrototypeRoutingOptions()).model_dump())
    service = PrototypeService()
    before = service.check(project, recipe)
    original = recipe
    proposed = []
    cuts_added = []
    diagnostics = []
    checks = 0
    budget=min(PAIR_BUDGET,opts.pair_budget)

    def result(candidate, after, status):
        report=dict(status=status, recipe=candidate.model_dump(mode='json'), before=before,
                    after=after, added=proposed, cuts_added=cuts_added, diagnostics=diagnostics, candidate_checks=checks,
                    note='Proposta di continuità nominale; non è un percorso 3D, una lunghezza di taglio o una verifica di saldabilità. Verificare ERC, terminali e hardware reale.')
        report['approval_token']=sha256(json.dumps(dict(project=project.model_dump(mode='json'),recipe=original.model_dump(mode='json'),options=opts.model_dump(mode='json'),report=report),sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
        return report

    initial = before
    if opts.suggest_strip_cuts and opts.allow_wired_strip_cuts and before['geometry']['valid'] and any(i['code'] in ('SHORT','UNEXPECTED_CONTACT') for i in before['issues']):
        if not any(i['severity']=='error' and i['code'] not in ('SHORT','OPEN','UNEXPECTED_CONTACT') for i in before['issues']):
            cuts,error=plan_strip_cuts(project,recipe,before['geometry']['pins'],opts.max_new_cuts)
            if error:diagnostics.append(dict(code=error,message='Impossibile separare le reti mantenendo i fili e i tagli esistenti o entro il limite.'))
            elif cuts:
                updates=defaultdict(list)
                for c in cuts:updates[c['board']].append((c['row'],c['column']))
                trial=PrototypeRecipe.model_validate({**recipe.model_dump(),'boards':[{**b.model_dump(),'cuts':[*b.cuts,*updates[b.id]]} for b in recipe.boards]})
                checked=service.check(project,trial)
                if not any(i['severity']=='error' and i['code']!='OPEN' for i in checked['issues']):
                    cuts_added.extend(cuts);recipe=trial;initial=checked
                else:diagnostics.append(dict(code='CUT_ROLLBACK',message='Verifica dei tagli fallita.'))
    elif opts.suggest_strip_cuts and before['geometry']['valid'] and any(i['code']=='SHORT' for i in before['issues']):
        # Only unmodified, standard strips without existing manual wiring on that board.
        # Distinguish unassigned logical pins as individual labels, never join them by default.
        net_for={(e.instance_id,e.pin):('net',n.id) for n in project.nets for e in n.endpoints}
        pins=defaultdict(list)
        for p in before['geometry']['pins']:
            k=(p['instance_id'],p['pin'])
            pins[p['board'],p['row']].append((p['column'],net_for.get(k,('pin',*k))))
        wired={h.board for w in recipe.wires for h in (w.first,w.second)}
        updates=[]
        for b in recipe.boards:
            data=b.model_dump()
            if b.kind=='stripboard' and b.groups is None and b.id not in wired:
                existing_cuts=set(b.cuts)
                for r in range(b.rows):
                    for (c1,l1),(c2,l2) in zip(sorted(pins[b.id,r]),sorted(pins[b.id,r])[1:]):
                        if c1<c2 and l1!=l2 and not any((r,c) in existing_cuts for c in range(c1,c2)):
                            c=(c1+c2-1)//2
                            existing_cuts.add((r,c))
                            cuts_added.append(dict(board=b.id,row=r,column=c))
                data['cuts']=sorted(existing_cuts)
            updates.append(data)
        if len(cuts_added)>opts.max_new_cuts:
            cuts_added.clear();diagnostics.append(dict(code='CUT_LIMIT',message='Limite nuovi tagli raggiunto.'))
        if cuts_added:
            trial=PrototypeRecipe.model_validate({**recipe.model_dump(),'boards':updates})
            checked=service.check(project,trial)
            if not any(i['severity']=='error' and i['code']!='OPEN' for i in checked['issues']):
                recipe=trial; initial=checked
            else:
                cuts_added.clear()
                diagnostics.append(dict(code='CUT_ROLLBACK',message='Tagli automatici non sufficienti: nessuna modifica applicata.'))
    blockers = [i for i in initial['issues'] if i['severity']=='error' and i['code']!='OPEN']
    blockers += [i for i in initial['geometry']['issues'] if i['severity']=='error']
    if blockers:
        diagnostics.extend(blockers)
        return result(original,before,'blocked')
    if initial['complete']:
        return result(recipe,initial,'complete')

    boards = {b.id:b for b in recipe.boards}
    uf = UnionFind()
    used = defaultdict(int)
    for b in boards.values():
        for group in intrinsic_groups(b):
            for h in group[1:]:
                uf.join((b.id,*group[0]),(b.id,*h))
    for w in recipe.wires:
        a,b=w.first.key(),w.second.key()
        uf.join(a,b); used[a]+=1; used[b]+=1
    mapping = {}
    for pin in before['geometry']['pins']:
        h=(pin['board'],pin['row'],pin['column'])
        mapping[pin['instance_id'],pin['pin']]=h
        used[h]+=1
    relevant = {uf.root(mapping[e.instance_id,e.pin]) for n in project.nets for e in n.endpoints}
    islands=defaultdict(list)
    points={}
    # Candidates under a nominal mounted body are not offered on its mounting face.
    bodies=defaultdict(list)
    for body in before['geometry']['bodies']:
        bodies[body['board'],body['side']].append(body['rect'])
    for board in boards.values():
        if board.kind=='terminal_block':
            for c,mode in enumerate(board.terminal_modes):
                h=(board.id,0,c);root=uf.root(h)
                if mode!='internal' and root in relevant:
                    islands[root].append(h);points[h]=hole_point(board,0,c)
            continue
        xs,ys=axes(board)
        side='top' if board.kind=='breadboard' else 'bottom'
        for r,y in enumerate(ys):
            for c,x in enumerate(xs):
                h=(board.id,r,c); root=uf.root(h)
                if root not in relevant:
                    continue
                if any(rect[0]<=x<=rect[2] and rect[1]<=y<=rect[3] for rect in bodies[board.id,side]):
                    continue
                islands[root].append(h)
                points[h]=hole_point(board,r,c,side)
    existing={tuple(sorted((w.first.key(),w.second.key()))) for w in recipe.wires}
    wires=list(recipe.wires)
    limit=min(opts.max_new_wires,800-len(wires))

    def available(h):
        # Breadboard: one terminal per hole. Solder pads: configurable nominal terminal capacity.
        if boards[h[0]].kind=='terminal_block':return used[h]<2 # one mapped pin and at most one external wire
        return used[h] < (1 if boards[h[0]].kind=='breadboard' else opts.solder_pad_capacity)

    def sample(root):
        pool=[h for h in islands[root] if available(h)]
        if len(pool)<=CANDIDATE_LIMIT: return pool
        # Deterministic evenly spaced sample of ordered holes; can miss feasible routes.
        return [pool[i*(len(pool)-1)//(CANDIDATE_LIMIT-1)] for i in range(CANDIDATE_LIMIT)]

    def kind(a,b,length):
        ba,bb=boards[a[0]],boards[b[0]]
        ma,mb=terminal_mode(ba,a[2]),terminal_mode(bb,b[2])
        if ma==mb=='plug':return 'jumper'
        if ma!=mb:return 'hybrid_wire'
        if (opts.prefer_solder_bridges and ba.kind in ('perfboard','stripboard') and a[0]==b[0] and abs(a[1]-b[1])+abs(a[2]-b[2])==1
                and length<=opts.max_bridge_span):
            # Never silently undo an explicitly cut strip edge with a bridge.
            if ba.kind!='stripboard' or (ba.groups is None and (a[1]!=b[1] or (a[1],min(a[2],b[2])) not in ba.cuts)):
                return 'solder_bridge'
        return 'soldered_wire'

    def ref(h): return dict(board=h[0],row=h[1],column=h[2])
    exhausted=False
    for net in sorted(project.nets,key=lambda n:n.id):
        roots={uf.root(mapping[e.instance_id,e.pin]) for e in net.endpoints}
        while len(roots)>1:
            if len(proposed)>=limit or checks>=budget:
                exhausted=True; break
            best=None
            candidates={root:sample(root) for root in sorted(roots)}
            for ra,rb in combinations(sorted(roots),2):
                for a in candidates[ra]:
                    for b in candidates[rb]:
                        if checks>=budget: break
                        checks+=1
                        key=tuple(sorted((a,b)))
                        if key in existing: continue
                        length=dist(points[a],points[b])
                        if length>opts.max_wire_length: continue
                        k=kind(a,b,length)
                        score=(length, k!='solder_bridge',key)
                        if best is None or score<best[0]: best=(score,a,b,k,length,ra,rb)
                    if checks>=budget: break
                if checks>=budget: break
            if best is None:
                diagnostics.append(dict(code='ROUTE_UNAVAILABLE',net_id=net.id,message='Nessun collegamento trovato nei candidati disponibili e nei limiti configurati.'))
                break
            _,a,b,k,length,ra,rb=best
            w=PrototypeWire(first=ref(a),second=ref(b),kind=k)
            wires.append(w); existing.add(tuple(sorted((a,b))))
            used[a]+=1; used[b]+=1
            uf.join(ra,rb); root=uf.root(ra); other=rb if root==ra else ra
            islands[root]=sorted(islands[root]+islands[other]); del islands[other]
            roots.remove(other)
            proposed.append(dict(net_id=net.id,wire=w.model_dump(mode='json'),straight_mm=round(length,3)))
        if exhausted: break
    if exhausted or checks>=budget:
        diagnostics.append(dict(code='ROUTE_LIMIT',message='Raggiunto il limite di ricerca o di nuovi collegamenti.'))
    candidate=PrototypeRecipe.model_validate({**recipe.model_dump(),'wires':[w.model_dump() for w in wires]})
    after=service.check(project,candidate)
    if any(i['severity']=='error' and i['code']!='OPEN' for i in after['issues']) or not after['geometry']['valid']:
        proposed.clear(); cuts_added.clear()
        diagnostics.append(dict(code='ROUTE_ROLLBACK',message='La verifica finale ha rifiutato la proposta; ricetta originale conservata.'))
        return result(original,before,'blocked')
    return result(candidate,after,'complete' if after['complete'] else 'partial')


def approve_prototype(project,recipe,options,approval_token,*,confirmed=False,allow_partial=False):
    """Recompute against the same snapshot. No database or host mutation."""
    if confirmed is not True:raise ValueError('Approvazione esplicita necessaria')
    fresh=route_prototype(project,recipe,options)
    if fresh['approval_token']!=approval_token:raise ValueError('Proposta obsoleta o modificata: ricalcolare')
    if fresh['status']=='blocked':raise ValueError('Proposta bloccata')
    if fresh['status']=='partial' and allow_partial is not True:raise ValueError('Proposta parziale: approvazione separata necessaria')
    return fresh
