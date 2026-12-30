"""Conservative mounting/access study. No inferred mating or electrical wiring."""
from ..cad.cable import CableCurve
import cadquery as cq

class SpatialMounting:
    def __init__(self,spatial):self.spatial=spatial;self.budget=500

    @staticmethod
    def axis(v):
        i=max(range(3),key=lambda j:abs(v[j]))
        return i if abs(abs(v[i])-1)<1e-6 and all(abs(v[j])<1e-6 for j in range(3) if j!=i) else None

    @staticmethod
    def box(b):
        d=[b[i+3]-b[i] for i in range(3)]
        return cq.Workplane('XY').box(*d).val().translate(tuple((b[i]+b[i+3])/2 for i in range(3)))

    def hits(self,shape,bodies,skip=lambda a,u:False):
        result=[];bb=shape.BoundingBox()
        for a,u,s,_ in bodies:
            if skip(a,u):continue
            b=s.BoundingBox()
            if any(min(getattr(bb,k+'max'),getattr(b,k+'max'))-max(getattr(bb,k+'min'),getattr(b,k+'min'))<=1e-7 for k in 'xyz'):continue
            self.budget-=len(shape.Solids())*len(s.Solids())
            if self.budget<0:raise ValueError("Limite verifiche montaggio/cablaggio superato.")
            # Fail closed on boolean errors.
            if sum(x.intersect(y).Volume() for x in shape.Solids() for y in s.Solids())>1e-6:result.append(a)
        return result

    def features(self,p,report,recipe,s,cx,cy,z,inner):
        bodies=report['_bodies'];supports=[];guides=[];ports=[];saddles=[];warnings=[];floor=z+s.floor
        if s.floor_supports:
            for i,u in enumerate(report['spatial']['units']):
                b=u['bounds'];h=b[2]-floor;d=[b[j+3]-b[j] for j in range(2)]
                # Horizontal bottom face of orthogonal envelope only; no guessed PCB edge geometry.
                pose=p.package_poses.get(u['id']);orthogonal=not pose or all(self.axis(pose.direction(tuple(int(j==k) for j in range(3)))) is not None for k in range(3))
                if not orthogonal or max(d)<2*s.support_width+.5 or min(d)<.5 or h<.05:
                    warnings.append(f"Appoggi {u['id']}: geometria non supportata.");continue
                a=0 if d[0]>=d[1] else 1;other=1-a;planned=[]
                for j in (0,1):
                    low=b[:2];high=b[3:5];low=list(low);high=list(high)
                    low[a]=b[a]+.1 if j==0 else b[a+3]-s.support_width-.1;high[a]=low[a]+s.support_width
                    low[other]+=.1;high[other]-=.1
                    bounds=[*low,floor-.05,*high,b[2]]
                    if self.hits(self.box(bounds),bodies):break
                    planned.append(bounds)
                if len(planned)!=2:
                    warnings.append(f"Appoggi {u['id']}: ostacolo sotto l’unità; nessun appoggio generato.");continue
                for j,bx in enumerate(planned):
                    recipe.box(f'support-{i}-{j}','add',(bx[0]+bx[3])/2-cx,(bx[1]+bx[4])/2-cy,bx[2]-z,bx[3]-bx[0],bx[4]-bx[1],bx[5]-bx[2],label=f'Appoggio {u["id"]} {j+1}')
                    bodies=[*bodies,(f'support:{i}:{j}',None,self.box(bx),False)]
                supports.append(u['id'])
        if s.vertical_guides:
            for i,u in enumerate(report['spatial']['units']):
                b=u['bounds'];pose=p.package_poses.get(u['id']);a=self.axis(pose.direction((0,0,1))) if pose else None
                if a not in (0,1):continue
                other=1-a;planned=[]
                for sign in (-1,1):
                    lo=list(b[:3]);hi=list(b[3:]);lo[other]+=.2;hi[other]-=.2
                    if sign<0:hi[a]=b[a]-s.guide_clearance;lo[a]=hi[a]-s.support_width
                    else:lo[a]=b[a+3]+s.guide_clearance;hi[a]=lo[a]+s.support_width
                    lo[2]=floor-.05;hi[2]=min(b[5]-.2,b[2]+s.guide_height)
                    if any(lo[k]<inner[k]-1e-6 or hi[k]>inner[k+3]+1e-6 for k in (0,1)) or any(hi[k]-lo[k]<.1 for k in range(3)) or self.hits(self.box([*lo,*hi]),bodies):break
                    planned.append([*lo,*hi])
                if len(planned)!=2:
                    warnings.append(f"Guide {u['id']}: spazio insufficiente o ostacolo.");continue
                for j,bx in enumerate(planned):
                    recipe.box(f'guide-{i}-{j}','add',(bx[0]+bx[3])/2-cx,(bx[1]+bx[4])/2-cy,bx[2]-z,bx[3]-bx[0],bx[4]-bx[1],bx[5]-bx[2],label=f'Guida {u["id"]} {j+1}')
                    bodies=[*bodies,(f'guide:{i}:{j}',None,self.box(bx),False)]
                guides.append(u['id'])
        if s.cable_saddles:
            # Open U guides on a horizontal straight section of each saved cable.
            # The cable clearance envelope is kept free; there is no clamping force.
            curves=[(p,CableCurve.from_path(p)) for p in p.spatial_cables]
            for i,(path,curve) in enumerate(curves):
                radius=curve.radius(path)+.1;wall=s.saddle_wall;width=s.saddle_width
                candidates=[]
                for a,b in zip(curve.points,curve.points[1:]):
                    axes=[j for j in range(3) if abs(a[j]-b[j])>1e-7]
                    if len(axes)!=1 or axes[0]==2:continue
                    k=axes[0];length=abs(a[k]-b[k])
                    if length>=width+.2:candidates.append((length,k,a,b))
                planned=None
                for _,k,a,b in sorted(candidates,reverse=True):
                    t=1-k;mid=[(x+y)/2 for x,y in zip(a,b)];low=[0.,0.,floor-.05];high=[0.,0.,mid[2]-radius]
                    low[k]=mid[k]-width/2;high[k]=mid[k]+width/2
                    low[t]=mid[t]-radius-wall;high[t]=mid[t]+radius+wall
                    if high[2]<floor+.1 or high[2]-floor>30 or mid[2]+radius>inner[5]-.1:continue
                    if any(low[j]<inner[j]+.05 or high[j]>inner[j+3]-.05 for j in (0,1)):continue
                    base=[*low,*high];boxes=[base]
                    for sign in (-1,1):
                        lo=low.copy();hi=high.copy();lo[2]=high[2]-.05;hi[2]=mid[2]+radius
                        if sign<0:hi[t]=mid[t]-radius
                        else:lo[t]=mid[t]+radius
                        boxes.append([*lo,*hi])
                    valid=True
                    for bx in boxes:
                        shape=self.box(bx)
                        if self.hits(shape,bodies):valid=False;break
                        # Test all cable envelopes, not just the supported cable.
                        for other,oc in curves:
                            cb=oc.bounds(other)
                            if any(min(cb[j+3],bx[j+3])-max(cb[j],bx[j])<=1e-7 for j in range(3)):continue
                            if self.hits(shape,[(other.name,None,c,False) for c in oc.capsules(oc.radius(other))]):valid=False;break
                        if not valid:break
                    if valid:planned=boxes;break
                if planned is None:
                    warnings.append(f'Guida cavo {path.name}: tratto orizzontale o spazio libero insufficiente.');continue
                for j,bx in enumerate(planned):
                    recipe.box(f'cable-saddle-{i}-{j}','add',(bx[0]+bx[3])/2-cx,(bx[1]+bx[4])/2-cy,bx[2]-z,bx[3]-bx[0],bx[4]-bx[1],bx[5]-bx[2],label=f'Guida cavo {path.name} {j+1}')
                    bodies=[*bodies,(f'cable-saddle:{i}:{j}',None,self.box(bx),False)]
                saddles.append(path.name)
        if s.port_openings:
            internal={(i.id,n) for i in p.instances for n in i.internal_ports}
            if len(report["spatial"]["ports"])>64:raise ValueError("Massimo 64 porte per studio aperture.")
            for i,port in enumerate(report['spatial']['ports']):
                if (port["instance_id"],port["name"]) in internal:continue
                name=f"{port['instance_id']}/{port['name']}";a=self.axis(port['normal']);up=self.axis(port['up']);center=port['center']
                if not port['confirmed'] or a not in (0,1) or up is None or up==a:
                    warnings.append(f'Porta {name}: quote non confermate o orientamento non supportato.');continue
                across=3-a-up;edge=inner[a+3] if port['normal'][a]>0 else inner[a];sign=1 if port['normal'][a]>0 else -1
                lo=list(center);hi=list(center)
                for k,dim in ((up,port['height']),(across,port['width'])):
                    lo[k]-=dim/2+s.port_clearance;hi[k]+=dim/2+s.port_clearance
                if any(lo[k]<inner[k]+.2 or hi[k]>inner[k+3]-.2 for k in (up,across)) or (edge-center[a])*sign<-.00001:
                    warnings.append(f'Porta {name}: apertura troppo vicina al bordo o esterna.');continue
                lo[a]=min(center[a],edge);hi[a]=max(center[a],edge)
                if hi[a]-lo[a]>1e-6 and self.hits(self.box([*lo,*hi]),bodies,lambda id,u:id==port['instance_id']):
                    warnings.append(f'Porta {name}: corridoio ostruito.');continue
                lo[a]=min(edge-sign*.05,edge+sign*(s.wall+.05));hi[a]=max(edge-sign*.05,edge+sign*(s.wall+.05))
                recipe.box(f'port-{i}','cut',(lo[0]+hi[0])/2-cx,(lo[1]+hi[1])/2-cy,lo[2]-z,hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2],label=f'Apertura {name}')
                ports.append(name)
        return dict(supports=supports,guides=guides,cable_saddles=saddles,openings=ports,warnings=warnings)

    def access(self,report,settings,lid_id):
        bodies=report['_bodies'];bounds=report['spatial']['bounds'];extraction=[];cables=[]
        if settings.check_extraction:
            for u in report['spatial']['units']:
                b=u['bounds'];sweep=self.box([*b[:3],b[3],b[4],bounds[5]+b[5]-b[2]+1]);hits=self.hits(sweep,bodies,lambda a,k:k==u['id'] or a=='cad:'+lid_id)
                extraction.append(dict(unit=u['id'],clear=not hits,obstacles=hits))
        curves=[(path,CableCurve.from_path(path)) for path in settings.cable_paths]
        for path,curve in curves:
            hits=set()
            for shape in curve.capsules(curve.radius(path)):
                hits.update(self.hits(shape,bodies))
            for other,other_curve in curves:
                if other is not path and curve.overlaps(other_curve,curve.radius(path)+other_curve.radius(other)):
                    hits.add('cable:'+other.name)
            cables.append(dict(name=path.name,length_mm=curve.length,clear=not hits,obstacles=sorted(hits),points=path.points,centerline=curve.points,diameter=path.diameter,min_bend_radius=path.min_bend_radius,bends=curve.bends,sagitta_mm=curve.sagitta))
        return dict(extraction=extraction,cables=cables)
