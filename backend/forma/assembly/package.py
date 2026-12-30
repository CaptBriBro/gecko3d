"""Build real STEP solids for explicitly specified component bodies; no inferred details."""
from pathlib import Path
from tempfile import TemporaryDirectory
import cadquery as cq
from ..domain.models import Component
from ..domain.builder import PackageRecipe

class PackageGeometry:
    @staticmethod
    def box(w,l,h,x,y,z):return cq.Workplane('XY').box(w,l,h,centered=(True,True,False)).translate((x,y,z)).val()
    def build(self,c:Component,recipe:PackageRecipe):
        if c.pcb_thickness>c.height:raise ValueError('Spessore PCB maggiore dell’altezza')
        bodies=[self.box(c.width,c.length,c.pcb_thickness,0,0,0)]
        def bounds(x,y,w,l,z,h):
            if abs(x)+w/2>c.width/2+1e-6 or abs(y)+l/2>c.length/2+1e-6 or z+h>c.height+1e-6:raise ValueError('Geometria fuori dall’ingombro dichiarato')
        for b in recipe.blocks:
            bounds(b.x,b.y,b.width,b.length,b.bottom,b.height)
            if b.kind=='cylinder':shape=cq.Workplane('XY').circle(b.width/2).extrude(b.height).translate((b.x,b.y,b.bottom)).val()
            else:shape=self.box(b.width,b.length,b.height,b.x,b.y,b.bottom)
            bodies.append(shape)
        if recipe.include_ports:
            for p in c.ports:
                d=recipe.port_depth
                x,y,w,l={'front':(p.offset,-c.length/2+d/2,p.width,d),'back':(p.offset,c.length/2-d/2,p.width,d),'left':(-c.width/2+d/2,p.offset,d,p.width),'right':(c.width/2-d/2,p.offset,d,p.width)}[p.side]
                bounds(x,y,w,l,p.bottom,p.height);bodies.append(self.box(w,l,p.height,x,y,p.bottom))
        shape=cq.Compound.makeCompound(bodies)
        if not shape.isValid():raise ValueError('Modello componente non valido')
        return shape
    def step_bytes(self,c,recipe):
        shape=self.build(c,recipe)
        with TemporaryDirectory() as d:
            file=Path(d)/'component.step';cq.exporters.export(shape,str(file));return file.read_bytes()
