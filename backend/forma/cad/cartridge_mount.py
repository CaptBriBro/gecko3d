"""Face-local cartridge machining: same standalone parts, no duplicated profiles."""
from copy import deepcopy
from functools import lru_cache
import cadquery as cq
from .door_cartridge import generate, pin_motion
from ..domain.door_cartridge import DoorCartridgeSettings
from .access import AccessKernel as A
from .joints import JointKernel as J

EPS=.02

@lru_cache(maxsize=32)
def _validated_parts(settings_json):
    # Cache only validated JSON-like recipes, not mutable OpenCascade shapes.
    return generate(DoorCartridgeSettings.model_validate_json(settings_json))[0]

def parts(f):
    settings=DoorCartridgeSettings(**{k:getattr(f,k) for k in DoorCartridgeSettings.model_fields if k not in ('kind','layout')})
    return deepcopy(_validated_parts(settings.model_dump_json()))

def machine(host,f):
    """Host in face coordinates, material behind local Z=0; conservatively require full backing."""
    d,r=f.wall_depth,f.recess_depth
    if r>f.frame_thickness or d-r<.8:raise ValueError('Scasso: profondità oltre telaio o parete residua insufficiente')
    if f.mount_diameter and (f.pilot_diameter>=f.mount_diameter or r+f.pilot_depth+.8>d):raise ValueError('Pilota: diametro o fondo residuo incompatibile')
    p=parts(f);frame=p[0];profile=frame['timeline']['profile']['points'];xs,ys=zip(*profile)
    x0,x1,y0,y1=min(xs),max(xs),min(ys),max(ys)
    def box(w,l,z,h,x=0,y=0):return cq.Workplane('XY',origin=(x,y,z)).rect(w,l).extrude(h).val()
    g=f.recess_clearance if r else 0
    footprint=lambda z,h:box(x1-x0+2*g,y1-y0+2*g,z,h,(x1+x0)/2,(y1+y0)/2)
    # Full wall footprint, including clearance, must exist before machining; no cut across rounded edge or pre-existing hole.
    J.require_material(host,footprint(-d,d),'Area di appoggio cartuccia')
    result=host
    if r:result=result.cut(footprint(-r,r+EPS))
    result=result.cut(box(f.opening_width,f.opening_length,-d-EPS,d+2*EPS))
    probe=box(f.opening_width-.02,f.opening_length-.02,-d-.15,.1)
    A.free(result,probe,'apertura non passante alla profondità indicata')
    for tool in frame['timeline']['features']:
        if tool['label']!='Foro montaggio':continue
        x,y=tool['x'],tool['y'];dep=f.pilot_depth;dia=f.pilot_diameter
        J.require_material(result,J.cylinder(x,y,-r-dep-.8,dia+1.6,dep+.8),'Materiale e fondo pilota cartuccia')
        result=result.cut(J.cylinder(x,y,-r-dep,dia,dep+EPS))
    result=result.clean()
    fixed,insert,pin,*keepers=[A.shape(o).translate((0,0,-r)) for o in p]
    for obj in (fixed,insert,pin,*keepers):A.free(result,obj,'cartuccia montata su host')
    travel=(f.opening_length+2*f.overlap)/2-y0+1
    for i in range(9):
        A.free(result,insert.translate((0,-travel*i/8,0)),'corsa inserto sul supporto')
    for moving in pin_motion(pin,f,p[2]['position'][1]):
        A.free(result,moving,'corsa perno sul supporto')
    return result
