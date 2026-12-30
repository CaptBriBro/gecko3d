"""Opt-in graph-based strip cuts, preserving existing wires and cut edges."""
from collections import defaultdict
from .prototyping import UnionFind, intrinsic_groups


def plan_strip_cuts(project, recipe, pins, max_new_cuts):
    uf=UnionFind(); edges=[]
    for b in sorted(recipe.boards,key=lambda b:b.id):
        if b.kind=='stripboard' and b.groups is None:
            old=set(b.cuts)
            edges.extend(((b.id,r,c),(b.id,r,c+1)) for r in range(b.rows) for c in range(b.columns-1) if (r,c) not in old)
        else:
            for group in intrinsic_groups(b):
                for h in group[1:]:uf.join((b.id,*group[0]),(b.id,*h))
    for w in recipe.wires:uf.join(w.first.key(),w.second.key())
    labels={(e.instance_id,e.pin):('net',n.id) for n in project.nets for e in n.endpoints}
    marks=defaultdict(set)
    for p in pins:
        k=(p['instance_id'],p['pin']); h=(p['board'],p['row'],p['column'])
        marks[uf.root(h)].add(labels.get(k,('pin',*k)))
    if any(len(v)>1 for v in marks.values()):return [],'FIXED_CONNECTIVITY_CONFLICT'
    cuts=[]
    for a,b in edges:
        ra,rb=uf.root(a),uf.root(b)
        if ra==rb:continue
        joined=marks[ra]|marks[rb]
        if len(joined)>1:
            cuts.append(dict(board=a[0],row=a[1],column=a[2]))
            if len(cuts)>max_new_cuts:return [],'CUT_LIMIT'
            continue
        uf.join(ra,rb);root=uf.root(ra);other=rb if root==ra else ra
        marks[root]=joined;marks.pop(other,None)
    return cuts,None
