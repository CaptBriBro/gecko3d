"""Recipe-owned planar cartridges. Reuse face machining and dependent solids.
Side positions are local mm; U is reversed for upward extraction.
"""
from itertools import combinations
from ..domain.face import FacePick
from ..domain.parametric import FaceCartridgeFeature
from .faces import FaceKernel
from .parametric import TimelineKernel
from .model import create, validate
from .geometry import solid
from .access import AccessKernel as A


def append_cartridges(s, rows):
    if not s.side_cartridges:
        return
    if s.layout != 'assembly':
        raise ValueError('Cartucce in ricetta: scegliere posa assembly; esportare i pezzi singolarmente')
    if len({c.side for c in s.side_cartridges}) != len(s.side_cartridges):
        raise ValueError('Una cartuccia per lato nella ricetta attuale')
    host = next(o for o in rows if o.get('mechanical_role') == 'body')
    mounted=[]
    for c in s.side_cartridges:
        if c.wall_depth is not None and abs(c.wall_depth-s.wall)>1e-8:
            raise ValueError('Profondità cartuccia deve coincidere con spessore parete box')
        if c.side == 'right': point,normal,u=(s.width/2,c.offset,c.z),(1,0,0),(0,1,0)
        elif c.side == 'left': point,normal,u=(-s.width/2,c.offset,c.z),(-1,0,0),(0,-1,0)
        elif c.side == 'top': point,normal,u=(c.offset,s.length/2,c.z),(0,1,0),(-1,0,0)
        else: point,normal,u=(c.offset,-s.length/2,c.z),(0,-1,0),(1,0,0)
        if c.extract_direction=='up':u=tuple(-v for v in u)
        shape=TimelineKernel.build(host['timeline'])
        reference=FaceKernel.make_reference(shape,host,FacePick(point=point,normal=normal,x_dir=u))
        f=FaceCartridgeFeature(**c.model_dump(exclude={'side','offset','z','wall_depth','extract_direction'}),wall_depth=s.wall,reference=reference,label='Cartuccia ricetta '+c.side).model_dump(mode='json')
        plane=FaceKernel.resolve(shape,reference)
        host['timeline']['features'].append(f)
        children=[]
        roles=[('cartridge_frame','#548db8'),('cartridge_insert','#e2aa43'),('cartridge_pin','#29966b')]
        if c.pin_captive:roles += [('cartridge_keeper_left','#7993a6'),('cartridge_keeper_right','#7993a6')]
        for role,color in roles:
            o=create('face_part',name=c.side+' / '+role)
            o.update(face_part_recipe=dict(host_id=host['id'],feature_id=f['id'],role=role), mechanical_role=c.side+'_'+role,color=color)
            rows.append(o);children.append(o)
        mounted.append((c,plane,children))
    validate(rows)
    byid={o['id']:o for o in rows};cache={}
    for o in rows:solid(o,byid,cache)
    for a,b in combinations(rows,2):
        if a['type']=='face_part' or b['type']=='face_part':
            A.free(cache[a['id']],cache[b['id']],'cartuccia e componente del box')
    # Host machining already checks its own sampled motion. Check other assembled pieces too.
    from .door_cartridge import pin_motion
    for c,plane,children in mounted:
        others=[cache[o['id']] for o in rows if o is not host and o not in children]
        if not others:continue
        pl=c.opening_length+2*c.overlap;head=c.pin_diameter+3
        py=-pl/2-c.clearance-head/2;low=py-head/2-1.5;travel=pl/2-low+1
        panel=cache[children[1]['id']].moved(plane.location.inverse)
        pin=cache[children[2]['id']].moved(plane.location.inverse)
        for i in range(9):
            moved=panel.translate((0,-travel*i/8,0)).moved(plane.location)
            for other in others:A.free(other,moved,'corsa cartuccia e altri componenti')
        for moved in pin_motion(pin,c,py):
            moved=moved.moved(plane.location)
            for other in others:A.free(other,moved,'corsa perno e altri componenti')



def remap_face_parts(rows, ids, feature_ids):
    """Rewrite generated children after service-level deterministic ID assignment."""
    for o in rows:
        if o['type']=='face_part':
            r=o['face_part_recipe'];key=(r['host_id'],r['feature_id'])
            r['host_id']=ids[r['host_id']];r['feature_id']=feature_ids[key]


def assembly_shapes(rows):
    """Resolve dependent parts in nominal assembly, never as independent timelines."""
    byid={o['id']:o for o in rows};cache={}
    return [solid(o,byid,cache) for o in rows]
