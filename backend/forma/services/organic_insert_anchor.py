"""Optional mechanical attachment of an insert to a pre-existing planar cavity floor.
No physical screw retention rating. Geometry uses the mesh-local mm frame.
"""
from pydantic import Field,model_validator
from ..cad.organic_mounting import Strict
from .organic_port_fastening import blind_bottom
import numpy as np
import cadquery as cq

class InsertAnchors(Strict):
    xy_mm:list[tuple[float,float]]=Field(min_length=2,max_length=12)
    pilot_mm:float=Field(default=2.4,ge=.8,le=10)
    pilot_depth_mm:float=Field(default=4,ge=1,le=30)
    clearance_mm:float=Field(default=3.2,ge=1,le=12)
    head_diameter_mm:float=Field(default=5.5,ge=2,le=20)
    head_height_mm:float=Field(default=2,ge=.5,le=10)
    land_mm:float=Field(default=1,ge=.5,le=10)
    @model_validator(mode='after')
    def dimensions(self):
        if self.pilot_mm>=self.clearance_mm or self.head_diameter_mm<self.clearance_mm+1 or self.pilot_depth_mm<self.pilot_mm:raise ValueError('Quote fissaggio inserto incompatibili')
        if max(abs(x) for p in self.xy_mm for x in p)>300:raise ValueError('Coordinate fissaggi fuori limite')
        return self

def anchor_insert(data,scale,r,shape):
    f=r.anchors;w,d=r.size_mm;x,y=r.center_xy_mm;z=r.floor_z_mm;head=f.head_diameter_mm/2;g=f.land_mm;rad=f.clearance_mm/2
    if f.head_height_mm>r.rail_height_mm:raise ValueError('Testa vite oltre altezza guide: spazio assiale insufficiente')
    centers=[]
    for u,v in f.xy_mm:
        if abs(u)+head+g>=w/2 or abs(v)+head+g>=d/2-r.rail_width_mm:raise ValueError('Testa vite interferisce con guide o bordo')
        p=np.array([x+u,y+v]);
        if any(np.linalg.norm(p-q)<=2*(head+g) for q in centers):raise ValueError('Teste viti troppo vicine')
        centers.append(p)
    # The existing helper verifies a fully supported planar patch, blind material
    # depth plus land, volume balance, and winding probes after retriangulation.
    derived,rows,removed=blind_bottom(data,scale,z,[tuple(p) for p in centers],f,normal_sign=1)
    for p,row in zip(centers,rows):
        drill=cq.Solid.makeCylinder(rad,r.plate_mm+.2,cq.Vector(*p,z-.05))
        expected=np.pi*rad**2*r.plate_mm
        if abs(shape.intersect(drill).Volume()-expected)>max(.001,expected*1e-6):raise ValueError('Foro inserto non attraversa la sola piastra')
        shape=shape.cut(drill).clean()
        if shape.intersect(drill).Volume()>1e-7:raise ValueError('Foro inserto ostruito')
        # Check nominal head envelope at installed height, not just its radius.
        cap=cq.Solid.makeCylinder(head,f.head_height_mm,cq.Vector(*p,z+.05+r.plate_mm))
        if shape.intersect(cap).Volume()>1e-7:raise ValueError('Interferenza testa vite con inserto')
        row.update(head_diameter_mm=f.head_diameter_mm,head_height_mm=f.head_height_mm)
    if not shape.isValid() or len(shape.Solids())!=1:raise ValueError('Inserto forato non valido')
    return derived,shape,rows,removed
