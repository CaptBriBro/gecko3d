"""Geometric port alignment and bounded conservative orthogonal cable routing."""
from heapq import heappush, heappop
from math import degrees, dist, prod
from itertools import product
from ..domain.spatial_connections import SpatialMateSettings, SpatialRouteSettings
from ..domain.spatial_package import PackagePose, unit_key
from ..domain.package_optimizer import SpatialCablePath, SpatialCaseSettings
from ..domain.rigid import apply, matmul, euler
from ..domain.models import Project
from ..cad.cable import CableCurve
from .spatial_package import SpatialPackageService
from .spatial_mounting import SpatialMounting

class SpatialConnections:
    def __init__(self,assembly):self.spatial=SpatialPackageService(assembly)

    @staticmethod
    def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
    @classmethod
    def frame(cls,n,u):return tuple(zip(cls.cross(u,n),u,n))

    def study(self,p):
        r=self.spatial.preview(p,include_geometry=True)
        if r['errors'] or not r['spatial']['complete']:raise ValueError('Studio spaziale incompleto.')
        return r

    def mate(self,p,settings):
        s=SpatialMateSettings.model_validate(settings)
        if not s.compatibility_confirmed:raise ValueError('Conferma esplicitamente la compatibilità fisica dei connettori.')
        if any(o.get('generated_group')=='enclosure' for o in p.cad_objects):raise ValueError('Rimuovi esplicitamente il case prima di spostare un connettore.')
        if p.spatial_cables:raise ValueError('Rimuovi i percorsi cavo salvati prima di riposizionare le unità.')
        r=self.study(p);ports=r['spatial']['ports'];ins={i.id:i for i in p.instances}
        def get(ref):
            hits=[v for v in ports if v['instance_id']==ref.instance_id and v['name']==ref.name]
            if len(hits)!=1 or not hits[0]['confirmed']:raise ValueError('Porta ambigua, mancante o non confermata.')
            return hits[0],unit_key(ins[ref.instance_id])
        a,ka=get(s.fixed);b,kb=get(s.moving)
        if ka==kb:raise ValueError('Seleziona porte su due unità fisiche distinte.')
        old=p.package_poses.get(kb,PackagePose())
        target=tuple(x+s.gap*n for x,n in zip(a['center'],a['normal']))
        delta=matmul(self.frame(tuple(-x for x in a['normal']),a['up']),tuple(zip(*self.frame(b['normal'],b['up']))))
        rot=tuple(degrees(v) for v in euler(matmul(delta,old.matrix())))
        translation=tuple(x+y-z for x,y,z in zip(target,apply(delta,tuple(x+y-z for x,y,z in zip(old.pivot,old.translation,b['center']))),old.pivot))
        pose=PackagePose(pivot=old.pivot,rotation=rot,translation=translation)
        q=self.spatial.set_pose(p,kb,pose);after=self.study(q)
        if after['collisions']:raise ValueError('Posa di accoppiamento con sovrapposizioni conservative.')
        c=next(v for v in after['spatial']['ports'] if v['instance_id']==s.moving.instance_id and v['name']==s.moving.name)
        if dist(c['center'],target)>1e-6 or dist(c['normal'],tuple(-x for x in a['normal']))>1e-6 or dist(c['up'],a['up'])>1e-6:raise ValueError('Allineamento numericamente incoerente.')
        return dict(project=q,fixed=a,moving_before=b,moving_after=c,gap=s.gap,warnings=['Allineamento geometrico nominale di centri, normali opposte e asse superiore. Compatibilità e profondità di innesto dichiarate dall’utente, non verificate.','Non è un vincolo permanente; nessuna modifica a netlist o ruoli porte interne. Nessuna verifica della traiettoria di inserimento.'])

    @staticmethod
    def path_check(report,path):
        return SpatialMounting(None).access(report,SpatialCaseSettings(cable_paths=[path]),'')['cables'][0]

    def route(self,p,settings):
        s=SpatialRouteSettings.model_validate(settings);r=self.study(p)
        if any(c.name==s.name for c in p.spatial_cables) and not s.replace:raise ValueError('Nome cavo già presente; sostituzione esplicita richiesta.')
        if len(p.spatial_cables)>=6 and not any(c.name==s.name for c in p.spatial_cables):raise ValueError('Massimo sei percorsi salvati.')
        if not p.instances:raise ValueError('Serve almeno una unità elettronica.')
        if dist(s.start,s.end)<1e-6:raise ValueError('Terminali geometrici coincidenti.')
        radius=s.diameter/2+s.clearance;pad=radius+.001+s.min_bend_radius
        others=[c for c in p.spatial_cables if c.name!=s.name]
        boxes=[]
        for _,_,shape,_ in r['_bodies']:
            b=self.spatial.bounds([shape]);boxes.append(tuple([x-pad for x in b[:3]]+[x+pad for x in b[3:]]))
        for c in others:
            curve=CableCurve.from_path(c);padding=curve.radius(c)+pad
            # Each capsule AABB is conservative; cap the search as before.
            for a,b in zip(curve.points,curve.points[1:]):
                boxes.append(tuple([min(a[i],b[i])-padding for i in range(3)]+[max(a[i],b[i])+padding for i in range(3)]))
        if len(boxes)>60:raise ValueError('Router: massimo 60 ostacoli.')
        def inside(v,b):return all(b[i]+1e-9<v[i]<b[i+3]-1e-9 for i in range(3))
        if any(inside(v,b) for b in boxes for v in (s.start,s.end)):raise ValueError('Terminale nel volume conservativo di un ostacolo: specifica un punto libero.')
        axes=[]
        for i in range(3):
            lo=max(-1000,min([s.start[i],s.end[i]]+[b[i] for b in boxes])-s.margin);hi=min(1000,max([s.start[i],s.end[i]]+[b[i+3] for b in boxes])+s.margin)
            axes.append(sorted({lo,hi,s.start[i],s.end[i],*[b[j] for b in boxes for j in (i,i+3) if lo<=b[j]<=hi]}))
        if prod(map(len,axes))>150000:raise ValueError('Router: griglia oltre il budget; riduci gli ostacoli.')
        start=tuple(axes[i].index(s.start[i]) for i in range(3));end=tuple(axes[i].index(s.end[i]) for i in range(3))
        def point(k):return tuple(axes[i][k[i]] for i in range(3))
        def edge(a,b,k):
            return not any(all(box[i]+1e-9<a[i]<box[i+3]-1e-9 for i in range(3) if i!=k) and min(max(a[k],b[k]),box[k+3])-max(min(a[k],b[k]),box[k])>1e-9 for box in boxes)
        def heuristic(a):return sum(abs(x-y) for x,y in zip(point(a),s.end))
        # Direction in state adds a small bend preference, not a mechanical bend radius.
        first=(start,-1);cost={first:0.};parent={};heap=[(heuristic(start),0.,first)];expanded=0;last=None
        while heap:
            _,g,state=heappop(heap)
            if g>cost[state]+1e-9:continue
            k,prior=state
            if k==end:last=state;break
            expanded+=1
            if expanded>40000:raise ValueError('Router: budget ricerca superato.')
            a=point(k)
            for i,sign in product(range(3),(-1,1)):
                n=list(k);n[i]+=sign
                if not 0<=n[i]<len(axes[i]):continue
                n=tuple(n);b=point(n)
                if not edge(a,b,i):continue
                nxt=(n,i);ng=g+abs(a[i]-b[i])+(0.05 if prior not in (-1,i) else 0)
                if ng+1e-9<cost.get(nxt,float('inf')):
                    cost[nxt]=ng;parent[nxt]=state;heappush(heap,(ng+heuristic(n),ng,nxt))
        if last is None:raise ValueError('Nessun percorso trovato nella griglia conservativa.')
        raw=[]
        while last!=first:raw.append(point(last[0]));last=parent[last]
        raw.append(s.start);raw.reverse();points=[]
        for v in raw:
            if len(points)>=2 and sum(abs(x-y)>1e-8 for x,y in zip(points[-2],v))==1:points[-1]=v
            else:points.append(v)
        path=SpatialCablePath(name=s.name,points=points,diameter=s.diameter,clearance=s.clearance,min_bend_radius=s.min_bend_radius)
        curve=CableCurve.from_path(path)
        result=self.path_check(r,path)
        for c in others:
            oc=CableCurve.from_path(c)
            if curve.overlaps(oc,curve.radius(path)+oc.radius(c)):
                result['clear']=False;result['obstacles'].append('cable:'+c.name)
        if not result['clear']:raise ValueError('Percorso trovato ma verifica geometrica finale non libera.')
        poses=dict(p.package_poses) or {unit_key(p.instances[0]):PackagePose()}
        q=Project.model_validate({**p.model_dump(),'package_poses':poses,'spatial_cables':[*[c for c in p.spatial_cables if c.name!=s.name],path]})
        return dict(project=q,path=path.model_dump(mode='json'),report=result,expanded=expanded,warnings=['Ricerca ortogonale conservativa su AABB dilatati, con controllo finale cilindri/sfere B-rep. Le cavità dei solidi possono risultare inaccessibili alla ricerca.','Punti liberi dichiarati, non terminali elettrici; raccordi circolari opzionali con raggio dichiarato e controllo conservativo cavo-cavo; nessuna verifica della flessibilità reale.'])
