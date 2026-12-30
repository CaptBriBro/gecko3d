"""Graph connectivity: intrinsic contacts, then explicitly installed wires."""
from collections import defaultdict
from math import dist
from ..domain.prototyping import PrototypeRecipe
from ..domain.models import Project
from .prototype_geometry import geometry, hole_point

class UnionFind:
    def __init__(self): self.parents={}
    def root(self,k):
        self.parents.setdefault(k,k)
        while self.parents[k]!=k:
            self.parents[k]=self.parents[self.parents[k]]; k=self.parents[k]
        return k
    def join(self,a,b):
        a,b=self.root(a),self.root(b)
        if a!=b: self.parents[max(a,b)]=min(a,b)

def intrinsic_groups(board):
    """Single source of truth for check and routing; cuts interrupt an edge, not a hole."""
    if board.groups is not None:
        return board.groups
    if board.kind=='breadboard':
        return [[(r,c) for c in range(a,z)] for r in range(board.rows)
                for a,z in ((0,board.split),(board.split,board.columns))]
    if board.kind=='stripboard':
        cuts=set(board.cuts); groups=[]
        for r in range(board.rows):
            group=[]
            for c in range(board.columns):
                group.append((r,c))
                if (r,c) in cuts or c==board.columns-1:
                    groups.append(group); group=[]
        return groups
    return []

class PrototypeService:
    def check(self, project: Project, recipe: PrototypeRecipe):
        # Revalidate because callers may have mutated Pydantic objects in Python.
        project=Project.model_validate(project.model_dump())
        recipe=PrototypeRecipe.model_validate(recipe.model_dump())
        boards={b.id:b for b in recipe.boards}; uf=UnionFind(); occupied=defaultdict(list)
        issues=[]
        def issue(code, message, severity='error', **details):
            issues.append(dict(code=code,message=message,severity=severity,**details))
        for b in recipe.boards:
            for g in intrinsic_groups(b):
                for h in g[1:]: uf.join((b.id,*g[0]),(b.id,*h))
        components={c.id:c for c in project.components}
        known={(i.id,p.number) for i in project.instances for p in components[i.component_id].pins}
        mapping={}; net_for={(e.instance_id,e.pin):n.id for n in project.nets for e in n.endpoints}
        derived, physical = geometry(project,recipe)
        for p in [*recipe.placements,*derived]:
            k=(p.endpoint.instance_id,p.endpoint.pin); h=p.hole.key()
            if k not in known: raise ValueError('Pin di progetto inesistente')
            mapping[k]=h; occupied[h].append(('pin',k)); uf.root(h)
        physical['pins']=[dict(instance_id=k[0],pin=k[1],board=h[0],row=h[1],column=h[2]) for k,h in sorted(mapping.items())]
        lengths=[]
        def point(h):
            b=boards[h[0]]; return hole_point(b,h[1],h[2])
        for idx,w in enumerate(recipe.wires):
            a,b=w.first.key(),w.second.key()
            for h in (a,b): occupied[h].append(('wire',idx))
            uf.join(a,b)
            item=dict(index=idx,kind=w.kind,straight_mm=round(dist(point(a),point(b)),3))
            if w.kind!='jumper':
                ends=[hole_point(boards[h[0]],h[1],h[2], 'top' if boards[h[0]].kind=='breadboard' else 'bottom') for h in (a,b)]
                item['termination_mm']=round(dist(*ends),3)
            lengths.append(item)
        for h,uses in sorted(occupied.items()):
            pin_count=sum(t=='pin' for t,_ in uses)
            if pin_count>1 or (boards[h[0]].kind=='breadboard' and len(uses)>1) or (boards[h[0]].kind=='terminal_block' and sum(t=='wire' for t,_ in uses)>1):
                issue('HOLE_OCCUPIED',f'Foro occupato più volte: {h}',hole=h)
        clusters=defaultdict(list)
        for k,h in sorted(mapping.items()): clusters[uf.root(h)].append(k)
        for root, pins in sorted(clusters.items()):
            nets={net_for[p] for p in pins if p in net_for}
            if len(nets)>1: issue('SHORT',f'Reti distinte collegate fisicamente: {", ".join(sorted(nets))}',net_ids=sorted(nets),pins=pins)
            if len(pins)>1 and any(p not in net_for for p in pins):
                issue('UNEXPECTED_CONTACT','Contatto fisico con pin non collegato nello schema',pins=pins)
        reports=[]
        for n in project.nets:
            ends=[(e.instance_id,e.pin) for e in n.endpoints]; missing=[p for p in ends if p not in mapping]
            roots={uf.root(mapping[p]) for p in ends if p in mapping}
            if missing: issue('UNPLACED',f'{n.name}: pin non assegnati a una basetta',net_ids=[n.id],pins=missing)
            if len(roots)>1: issue('OPEN',f'{n.name}: {len(roots)} gruppi elettrici ancora separati',net_ids=[n.id])
            reports.append(dict(net_id=n.id,name=n.name,groups=len(roots),missing=missing,connected=not missing and len(roots)==1))
        if not project.nets: issue('NO_NETS','Nessuna rete da verificare')
        return dict(boards=len(boards),placed_pins=len(mapping),wires=lengths,nets=reports,issues=issues,
                    geometry=physical,
                    complete=bool(reports) and not any(i['severity']=='error' for i in issues),
                    note='Continuità nominale del cablaggio dichiarato; controlli di ingombro separati in geometry; nessuna saldatura reale, portata o simulazione elettrica. straight_mm misura le superfici superiori per compatibilità; termination_mm, se presente, usa le facce di terminazione nominali. Non lunghezze di taglio.')
