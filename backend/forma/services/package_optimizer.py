"""Deterministic bounded envelope packing; no physical mating or cable solver."""
from itertools import product
from math import prod
from ..domain.models import Project
from ..domain.spatial_package import PackagePose,unit_key
from ..domain.package_optimizer import SpatialOptimizeSettings,SpatialCaseSettings
from ..cad.geometry import solid
from ..cad.enclosure import EnclosureRecipe
from ..cad.rounded_box import RoundedBox as R
from .spatial_package import SpatialPackageService
from .spatial_mounting import SpatialMounting

class SpatialPackageOptimizer:
    def __init__(self,assembly):self.spatial=SpatialPackageService(assembly)

    @staticmethod
    def union(boxes):
        return [min(b[i] for b in boxes) for i in range(3)]+[max(b[i+3] for b in boxes) for i in range(3)]

    @staticmethod
    def dims(b):return [b[i+3]-b[i] for i in range(3)]

    @classmethod
    def metrics(cls,b):
        d=cls.dims(b);return dict(width=d[0],length=d[1],height=d[2],volume=prod(d),footprint=d[0]*d[1])

    @staticmethod
    def conflict(a,b,gap):
        return all(a[i]<b[i+3]+gap-1e-7 and b[i]<a[i+3]+gap-1e-7 for i in range(3))

    @staticmethod
    def turned(b,rotation):
        pose=PackagePose(rotation=rotation)
        corners=[pose.point(v) for v in product(*[(b[i],b[i+3]) for i in range(3)])]
        return [min(v[i] for v in corners) for i in range(3)]+[max(v[i] for v in corners) for i in range(3)]

    @staticmethod
    def ready(r):return not r['errors'] and r['spatial']['complete'] and not r['collisions']

    def optimize(self,p,settings=SpatialOptimizeSettings()):
        s=SpatialOptimizeSettings.model_validate(settings)
        if not p.package_mode or not p.instances:raise ValueError('Attiva package con almeno un componente.')
        if any(o.get('generated_group')=='enclosure' for o in p.cad_objects):raise ValueError('Rimuovi esplicitamente il case esistente prima di ottimizzare.')
        if p.spatial_cables:raise ValueError('Rimuovi i percorsi cavo salvati prima di ottimizzare le pose.')
        groups={unit_key(i) for i in p.instances}
        if len(groups)>10:raise ValueError('Ottimizzatore 3D: massimo 10 unità fisiche.')
        locked={unit_key(i) for i in p.instances if i.placement_locked}
        before=self.spatial.preview(p)
        if before['errors'] or not before['spatial']['complete']:raise ValueError('Studio iniziale incompleto.')
        # Unposed bounds are taken in the original local coordinate frame.
        local=p.model_copy(update={'package_poses':{}})
        local_report=self.spatial.preview(local)
        if local_report['errors']:raise ValueError('Ingombri locali non disponibili.')
        local_bounds={u['id']:u['bounds'] for u in local_report['spatial']['units']}
        current={u['id']:u['bounds'] for u in before['spatial']['units']}
        byid={o['id']:o for o in p.cad_objects};cache={};fixed=[]
        for o in p.cad_objects:
            if o['visible'] and o['type']!='line' and o.get('reference_kind')!='electronics':
                fixed.append(self.spatial.bounds([solid(o,byid,cache)]))
        fixed.extend(current[k] for k in sorted(locked))
        # Search positive contact positions relative to a stable XY origin and floor.
        origin=[min(b[i] for b in fixed) if fixed else 0 for i in range(2)]+[min([p.enclosure.floor]+[b[2] for b in fixed])]
        floor=p.enclosure.floor;limits=[s.max_width,s.max_length,s.max_height]
        def fits(b):return all(v<=m+1e-7 for v,m in zip(self.dims(b),limits))
        def score(b):
            m=self.metrics(b);return (round(m['volume'],7),round(m['footprint'],7),round(m['height'],7))
        rotations=[(0,0,0),(0,0,90)]
        if s.allow_vertical:rotations += [(90,0,0),(90,0,90),(0,90,0),(0,90,90)]
        keys=sorted(groups-locked)
        orders=[sorted(keys,key=lambda k:(-prod(self.dims(local_bounds[k])),k)),sorted(keys,key=lambda k:(-max(self.dims(local_bounds[k])),k)),keys]
        candidates=[];evaluated=0
        baseline=[current[k] for k in keys]
        if (self.ready(before) and fits(before['spatial']['bounds']) and all(b[2]>=floor-1e-7 for b in baseline)
            and all(not self.conflict(b,other,s.gap) for i,b in enumerate(baseline) for other in [*fixed,*baseline[:i]])):
            candidates.append((score(before['spatial']['bounds']),p))
        for order in orders:
            occupied=list(fixed);poses=dict(p.package_poses);failed=False
            for key in order:
                choices=[]
                # Axis contact positions, bounded to at most 12 values per axis (10 units + fixtures).
                axes=[]
                for i in range(3):
                    low=origin[i] if i<2 else floor
                    vals=sorted({round(low,8),*(round(b[i+3]+s.gap,8) for b in occupied if b[i+3]+s.gap>=low)})[:12]
                    axes.append(vals if i<2 or s.allow_stack else [floor])
                for rot in rotations:
                    b=self.turned(local_bounds[key],rot);d=self.dims(b)
                    for pos in product(*axes):
                        evaluated+=1;box=[*pos,*[pos[i]+d[i] for i in range(3)]]
                        if any(self.conflict(box,other,s.gap) for other in occupied):continue
                        combined=self.union([*occupied,box]);
                        if not fits(combined):continue
                        delta=tuple(round(pos[i]-b[i],8) for i in range(3))
                        if max(map(abs,delta))>1000:continue
                        choices.append((score(combined),rot,pos,box,delta))
                if not choices:failed=True;break
                _,rot,_,box,delta=min(choices);occupied.append(box);poses[key]=PackagePose(rotation=rot,translation=delta)
            if not failed:
                q=Project.model_validate({**p.model_dump(),'package_poses':poses})
                r=self.spatial.preview(q)
                if self.ready(r) and fits(r['spatial']['bounds']):candidates.append((score(r['spatial']['bounds']),q))
        if not candidates:raise ValueError('Nessuna disposizione senza sovrapposizioni trovata nel budget euristico.')
        _,q=min(candidates,key=lambda x:x[0]);r=self.spatial.preview(q)
        return dict(project=q,before=self.metrics(before['spatial']['bounds']),after=self.metrics(r['spatial']['bounds']),evaluated=evaluated,locked=sorted(locked),warnings=['Ricerca euristica su 6 orientamenti ortogonali al massimo; nessuna garanzia di ottimo globale.','Ingombri conservativi; cablaggi inter-unità, keepout, mating e montaggio non verificati.','Le unità bloccate e il CAD restano fissi; il gap è una riserva fra le scatole delle nuove pose, non una certificazione di distanza globale.'])

    def case(self,p,settings=SpatialCaseSettings()):
        s=SpatialCaseSettings.model_validate(settings)
        if not p.package_mode or not p.instances:raise ValueError('Attiva package con almeno un componente.')
        if any(o.get('generated_group')=='enclosure' for o in p.cad_objects):raise ValueError('Case esistente: rimuovilo esplicitamente prima di generarne uno nuovo.')
        r=self.spatial.preview(p,include_geometry=True)
        if not self.ready(r):raise ValueError('Correggi sovrapposizioni o studio incompleto prima del case.')
        if any(not c['clear'] for c in r['spatial'].get('cables',[])):raise ValueError('Ricalcola i cavi salvati prima di generare il case.')
        cable_boxes=[]
        from ..cad.cable import CableCurve
        for c in p.spatial_cables:
            cable_boxes.append(CableCurve.from_path(c).bounds(c))
        b=self.union([r['spatial']['bounds'],*cable_boxes]);d=self.dims(b);iw,il,ih=[x+2*s.clearance for x in d]
        ri=max(0,s.corner_radius-s.wall) if s.inner_corner_radius==-1 else s.inner_corner_radius
        iw+=2*max(0,ri);il+=2*max(0,ri)
        w,l,h=iw+2*s.wall,il+2*s.wall,ih+s.floor
        ro,ri=R.radii(w,l,s.wall,s.corner_radius,s.inner_corner_radius)
        cx,cy=[(b[i]+b[i+3])/2 for i in range(2)];z=b[2]-s.clearance-s.floor
        body=EnclosureRecipe(p.id,'body','Case spaziale · corpo',w,l,h,(cx,cy,z),'#759cb7',corner_radius=ro)
        body.rounded_box('cavity','cut',s.floor,iw,il,ih+.1,ri,label='Cavità studio 3D')
        mount=SpatialMounting(self.spatial)
        detail=mount.features(p,r,body,s,cx,cy,z,[cx-iw/2,cy-il/2,z+s.floor,cx+iw/2,cy+il/2,z+h])
        lid=EnclosureRecipe(p.id,'lid','Case spaziale · coperchio piano',w,l,s.lid,(cx,cy,z+h),'#a6c5d9',corner_radius=ro)
        objects=[body.finish(),lid.finish()]
        if s.seal_width:
            from ..cad.integrated_seals import cut_groove
            from uuid import uuid5,NAMESPACE_URL
            seal=cut_groove(s,objects[0],objects[1],w,l,ro,h)
            # Stable IDs for dependency regeneration and fingerprints.
            objects[0]['timeline']['features'][-1]['id']='auto-'+str(uuid5(NAMESPACE_URL,body.key+'/gasket-groove'))
            seal.update(id=str(uuid5(NAMESPACE_URL,f'{p.id}/enclosure/gasket')),generated_group='enclosure',generated_role='gasket',position=[cx,cy,z+h-s.seal_depth])
            seal.pop('assembly_pose',None);seal.pop('mechanical_role',None)
            objects.append(seal)
            detail['warnings'].append('Guarnizione a filo in posa nominale; tenuta e compressione non validate.')
        byid={o['id']:o for o in [*p.cad_objects,*objects]};cache={}
        for o in objects:
            shape=solid(o,byid,cache)
            if not shape.isValid() or len(shape.Solids())!=1:raise ValueError('Case non valido.')
        if s.seal_width:
            posed=[cache[o['id']] for o in objects]
            if any(a.intersect(b).Volume()>1e-5 for i,a in enumerate(posed) for b in posed[i+1:]):raise ValueError('Interferenza chiusura case spaziale')
        # Explicit identity pose keeps the legacy planar workflow suspended even for a planar input.
        poses=dict(p.package_poses)
        if not poses:poses[unit_key(p.instances[0])]=PackagePose()
        q=Project.model_validate({**p.model_dump(),'cad_objects':[*p.cad_objects,*objects],'package_poses':poses})
        check=self.spatial.preview(q,include_geometry=True)
        if not self.ready(check):raise ValueError('Case: verifica geometrica non riuscita.')
        if any(not c['clear'] for c in check['spatial'].get('cables',[])):raise ValueError('Case o supporti interferiscono con un cavo salvato.')
        if len({c.name for c in [*p.spatial_cables,*s.cable_paths]})!=len(p.spatial_cables)+len(s.cable_paths):raise ValueError('Nomi dei percorsi cavo duplicati.')
        # Explicit study paths also check against saved cables, without persisting them.
        if s.cable_paths and p.spatial_cables:
            saved=[(c,CableCurve.from_path(c)) for c in p.spatial_cables]
        else:saved=[]
        access=mount.access(check,s,objects[1]['id'])
        for c,cable_detail in zip(s.cable_paths,access['cables']):
            curve=CableCurve.from_path(c)
            for other,oc in saved:
                if curve.overlaps(oc,curve.radius(c)+oc.radius(other)):
                    cable_detail['clear']=False;cable_detail['obstacles'].append('cable:'+other.name)
        warnings=[*detail['warnings'],'Studio statico: appoggi non sono fissaggi; nessuna verifica di forza, mating, piegatura o montaggio reale.','Ingombri conservativi senza keepout; estrazione rettilinea +Z con coperchio rimosso; percorsi cavi dichiarati, non collegamenti elettrici.','Il coperchio è in posa montata; rigenerazione non automatica.']
        for e in access['extraction']:
            if not e['clear']:warnings.append(f"Estrazione {e['unit']}: ostacoli {', '.join(e['obstacles'])}")
        for e in access['cables']:
            if not e['clear']:warnings.append(f"Cavo {e['name']}: ostacoli {', '.join(e['obstacles'])}")
        return dict(project=q,outer_dimensions=[w,l,h+s.lid],printable_ids=[o['id'] for o in objects],mounting={**detail,**access},warnings=warnings)
