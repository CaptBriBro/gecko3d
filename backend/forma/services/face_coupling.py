"""Atomic pair creation, update, re-alignment and removal for autonomous bodies."""
from copy import deepcopy
from ..domain.access import FaceCoupleSettings,FaceCoupleUpdateSettings,FaceCoupleRemoveSettings
from ..domain.face import CouplingParameters,FaceReference
from ..domain.parametric import FaceCouplingFeature
from ..domain.rigid import euler_matrix,euler,matmul,apply,rotate_pose,matrix
from ..cad.coupling import CouplingKernel
from math import radians,dist
from ..domain.mechanical import MechanicalResult
from ..cad.faces import FaceKernel
from ..cad.parametric import TimelineKernel
from ..cad.geometry import solid
from ..cad.model import validate,create


def transpose(m):return tuple(zip(*m))
def frame(plane):return transpose(tuple(v.toTuple() for v in (plane.xDir,plane.yDir,plane.zDir)))
def prefix(o,f):
    t=deepcopy(o['timeline']);t['features']=t['features'][:next(i for i,v in enumerate(t['features']) if v['kind']=='face_coupling')]
    return TimelineKernel.build(t)

def linked_pairs(objects):
    pairs={}
    for o in objects:
        for f in o.get('timeline',{}).get('features',[]):
            if f.get('kind')=='face_coupling':pairs.setdefault(f['coupling_id'],{})[f['role']]=(o,f)
    return pairs

def connected(pairs,ids):
    ids=set(ids);group={}
    while True:
        more={cid:pair for cid,pair in pairs.items() if cid not in group and any(o['id'] in ids for o,_ in pair.values())}
        if not more:return group,ids
        group.update(more);ids.update(o['id'] for pair in more.values() for o,_ in pair.values())

class FaceCouplingService:
    @classmethod
    def solve_closed(cls,group,root):
        """Propagate rigid poses from the fixed root; reject inconsistent cycles."""
        poses={root}; pending=set(group)
        while pending:
            ready=[cid for cid in sorted(pending) if any(o['id'] in poses for o,_ in group[cid].values())]
            if not ready:raise ValueError('Gruppo giunzioni non connesso')
            for cid in ready:
                a,fa=group[cid]['a'];b,fb=group[cid]['b']
                if a['id'] not in poses:a,b,fa,fb=b,a,fb,fa
                pa,pb=[FaceKernel.resolve(prefix(o,f),FaceReference.model_validate(f['reference'])) for o,f in ((a,fa),(b,fb))]
                expected=deepcopy(b);cls.align(a,expected,pa,pb)
                if b['id'] in poses:
                    if not cls.same_pose(expected,b):raise ValueError('Vincoli incompatibili: gli agganci richiedono pose diverse. Riallinea o rimuovi una coppia.')
                else:
                    b['position']=expected['position'];b['rotation']=expected['rotation'];poses.add(b['id'])
                pending.remove(cid)

    @staticmethod
    def same_pose(a,b):
        return dist(a['position'],b['position'])<=1e-5 and all(abs(x-y)<=1e-6 for er,ar in zip(euler_matrix(a['rotation']),euler_matrix(b['rotation'])) for x,y in zip(er,ar))

    @classmethod
    def check_closed(cls,objects,group,ids):
        """Check every mate against its expected rigid pose and all solids in group."""
        byid={o['id']:o for o in objects};cache={}
        for cid,pair in group.items():
            a,fa=pair['a'];b,fb=pair['b']
            pa,pb=[FaceKernel.resolve(prefix(o,f),FaceReference.model_validate(f['reference'])) for o,f in ((a,fa),(b,fb))]
            expected=deepcopy(b);cls.align(a,expected,pa,pb)
            if not cls.same_pose(expected,b):
                raise ValueError('Vincoli incompatibili: gli agganci richiedono pose diverse. Riallinea o rimuovi una coppia.')
            if fa['style']=='hinge':
                pin=next(o for o in objects if o.get('coupling_pin')==cid)
                params=CouplingParameters.model_validate({k:v for k,v in fa.items() if k in CouplingParameters.model_fields})
                _,y,_=CouplingKernel.hinge_spec(params);ra=euler_matrix(a['rotation']);center=pa.origin+pa.yDir*y
                pin['position']=list(x+v for x,v in zip(a['position'],apply(ra,center.toTuple())))
                pin['rotation']=list(euler(matmul(matmul(ra,frame(pa)),matrix((0,1,0),radians(90)))))
                ids.add(pin['id'])
        shapes=[(o,solid(o,byid,cache)) for o in objects if o['id'] in ids]
        for i,(a,sa) in enumerate(shapes):
            for b,sb in shapes[i+1:]:
                if sa.intersect(sb).Volume()>1e-5:raise ValueError(f'Interferenza nel gruppo: {a["name"]} / {b["name"]}')


    @staticmethod
    def align(a,b,pa,pb,gap=0):
        ra=euler_matrix(a['rotation']);fa=matmul(ra,frame(pa));fb=frame(pb)
        # U aligned, V and normal reversed. Both frames remain right-handed.
        target=matmul(fa,((1,0,0),(0,-1,0),(0,0,-1)))
        rb=matmul(target,transpose(fb));b['rotation']=list(euler(rb))
        p=apply(ra,pa.origin.toTuple());q=apply(rb,pb.origin.toTuple());n=apply(ra,pa.zDir.toTuple())
        b['position']=[a['position'][i]+p[i]-q[i]+gap*n[i] for i in range(3)]

    def execute(self,project,command,stable):
        objects=deepcopy(project.cad_objects);byid={o['id']:o for o in objects}
        if isinstance(command,FaceCoupleSettings):
            if command.first_id==command.second_id:raise ValueError('Seleziona due solidi diversi')
            if not {command.first_id,command.second_id}<=byid.keys():raise ValueError('Corpo non trovato')
            a,b=[FaceKernel.prepare(byid[i]) for i in (command.first_id,command.second_id)]
            ids={a['id'],b['id']}
            if any(ids.intersection(o.get('cuts',[])) or o.get('split_recipe',{}).get('source_id') in ids or o.get('face_part_recipe',{}).get('host_id') in ids for o in objects):raise ValueError('Corpi con dipendenze esterne: scollegale prima')
            cid=stable('coupling');params=CouplingParameters.model_validate(command.model_dump(include=set(CouplingParameters.model_fields)))
            for o,pick,role in ((a,command.first_face,'a'),(b,command.second_face,'b')):
                previous=next((f for f in o['timeline']['features'] if f['kind']=='face_coupling'),None)
                ref=FaceKernel.make_reference(prefix(o,previous) if previous else TimelineKernel.build(o['timeline']),o,pick)
                f=FaceCouplingFeature(**params.model_dump(),id=stable('face-'+role),reference=ref,coupling_id=cid,role=role,label='Giunzione faccia-faccia '+role.upper()).model_dump(mode='json')
                o['timeline']['features'].append(f)
            replacements={o['id']:o for o in (a,b)};objects=[replacements.get(o['id'],o) for o in objects]
        else:
            cid=command.coupling_id;pair={f['role']:(o,f) for o in objects for f in o.get('timeline',{}).get('features',[]) if f.get('coupling_id')==cid and f['kind']=='face_coupling'}
            if set(pair)!={'a','b'}:raise ValueError('Coppia facce non trovata')
            a,fa=pair['a'];b,fb=pair['b']
            if a.get('assembly_instance_id') or b.get('assembly_instance_id'):raise ValueError('Giunzione in classe: modifica i parametri dell’istanza o scollegala prima')
            if isinstance(command,FaceCoupleRemoveSettings):
                for o,f in pair.values():o['timeline']['features'].remove(f);TimelineKernel.build(o['timeline'])
                pin_ids={o['id'] for o in objects if o.get('coupling_pin')==cid}
                if any(o.get('split_recipe',{}).get('source_id') in pin_ids for o in objects):raise ValueError('Rimuovi prima le sezioni del perno')
                objects=[o for o in objects if o.get('coupling_pin')!=cid]
                validate(objects)
                remaining,ids=connected(linked_pairs(objects),{a['id'],b['id']})
                if remaining:self.check_closed(objects,remaining,ids)
                return MechanicalResult(objects=objects,printable_ids=sorted(ids),warnings=['Lavorazioni e perno collegato rimossi; posizione corrente conservata.'])
            if not set(command.changes)<=CouplingParameters.model_fields.keys():raise ValueError('Parametro coppia sconosciuto')
            params=CouplingParameters.model_validate({**{k:fa[k] for k in CouplingParameters.model_fields if k in fa},**command.changes})
            for o,f in pair.values():f.update(params.model_dump(mode='json'))
        # Keep a dedicated, stable pin for hinges, removable only as a pair.
        oldpin=next((o for o in objects if o.get('coupling_pin')==cid),None)
        if oldpin and any(o.get('split_recipe',{}).get('source_id')==oldpin['id'] for o in objects):raise ValueError('Rimuovi prima le sezioni del perno')
        objects=[o for o in objects if o.get('coupling_pin')!=cid]
        pin=None
        if params.style=='hinge':
            pin=create('cylinder',dict(radius=params.diameter/2,height=params.width+2),name='Perno cerniera')
            pin.update(id=oldpin['id'] if oldpin else stable('hinge-pin'),coupling_pin=cid,color='#d3ad6c')
            objects.append(pin)
        validate(objects)
        fa,fb=[next(f for f in o['timeline']['features'] if f.get('coupling_id')==cid) for o in (a,b)]
        pa,pb=[FaceKernel.resolve(prefix(o,f),FaceReference.model_validate(f['reference'])) for o,f in ((a,fa),(b,fb))]
        self.align(a,b,pa,pb)
        byid={o['id']:o for o in objects};sa,sb=[solid(o,byid,{}) for o in (a,b)]
        def free(x,y,label):
            if x.intersect(y).Volume()>1e-5:raise ValueError(label)
        free(sa,sb,'Interferenza dei due corpi nella posa nominale')
        group,ids=connected(linked_pairs(objects),{a['id'],b['id']})
        if len(group)>1:
            self.solve_closed(group,a['id'])
            self.check_closed(objects,group,ids)
            validate(objects)
            return MechanicalResult(objects=objects,printable_ids=sorted(ids),joint_id=cid,warnings=[f'{len(group)} giunzioni compatibili nella posa chiusa; gruppo riallineato dal corpo A, interferenze interne controllate.', 'Montaggio e movimento combinati non simulati. Rimuovi i vincoli aggiuntivi prima di aprire o separare.'])
        ra=euler_matrix(a['rotation']);n=apply(ra,pa.zDir.toTuple());u=apply(ra,pa.xDir.toTuple())
        notes=['Facce piane opposte, U allineato e V invertito. Posa nominale senza compenetrazione.']
        if params.style=='hinge':
            _,y,_=CouplingKernel.hinge_spec(params)
            center=pa.origin+pa.yDir*y
            pivot=tuple(x+v for x,v in zip(a['position'],apply(ra,center.toTuple())))
            pin['position']=list(pivot);pin['rotation']=list(euler(matmul(matmul(ra,frame(pa)),matrix((0,1,0),radians(90)))))
            sp=solid(pin,byid,{})
            free(sa,sp,'Perno interferisce con nocche A')
            for angle in sorted(set(range(0,91,15))|{params.angle}):
                pose=deepcopy(b);rotate_pose(pose,pivot,u,-radians(angle));moved=solid(pose,{**byid,b['id']:pose},{})
                free(sa,moved,'Interferenza cerniera lungo apertura campionata');free(sp,moved,'Interferenza del perno lungo apertura')
            rotate_pose(b,pivot,u,-radians(params.angle))
            notes.append('Cerniera con asse U, bordo comune alla distanza V dichiarata, perno separato. 7 pose campionate 0–90°. Perno liscio senza ritenzione assiale.')
        elif params.style=='dovetail':
            bb=prefix(b,fb).moved(pb.location.inverse).BoundingBox()
            travel=max(params.width/2-bb.xmin+params.clearance,params.separation)
            for i in range(1,9):free(sa,sb.translate(tuple(v*travel*i/8 for v in u)),'Interferenza lungo scorrimento campionato')
            free(sa,sb.translate(tuple(v*params.separation for v in u)),'Interferenza nella posa di scorrimento richiesta')
            b['position']=[x+v*params.separation for x,v in zip(b['position'],u)]
            notes.append('Coda di rondine con canale aperto sui due lati U; 9 pose campionate lungo inserimento laterale. Separazione lungo U; nessun fermo integrato.')
        elif params.style=='snap':
            notes.append('Snap-fit: posa chiusa verificata; inserimento richiede flessione, non simulata. Nessuna garanzia di montaggio o resistenza.')
        else:
            travel=max(params.depth+params.clearance,params.separation)
            for i in range(1,5):free(sa,sb.translate(tuple(v*travel*i/4 for v in n)),'Interferenza lungo inserimento campionato')
            self.align(a,b,pa,pb,params.separation)
            notes.append('5 pose campionate lungo inserimento normale.')
            if params.style=='gasket':notes.append('Solo scanalatura e piano di appoggio: guarnizione non generata, tenuta e compressione non simulate.')
        validate(objects)
        return MechanicalResult(objects=objects,printable_ids=[a['id'],b['id']]+([pin['id']] if pin else []),joint_id=cid,warnings=notes+['Usa Aggiorna / riallinea dopo modifiche manuali alle quote o alla posa; non è un vincolo cinematico continuo. Ferramenta, elasticità e stampa non simulate.'])
