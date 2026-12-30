"""Shared rigid quarter-turn socket and crossbar dimensions, local Z up.
No material, fatigue or spring model. Entry slot is along X (or Y if swapped).
"""
from dataclasses import dataclass
from math import hypot

@dataclass(frozen=True)
class BayonetProfile:
    shaft: float
    lug: float
    clearance: float
    embed: float
    stroke: float=0
    lug_z: float=.15
    lug_h: float=.8

    @property
    def bar_width(self):return self.shaft*.55
    @property
    def bar_length(self):return self.shaft+2*self.lug
    @property
    def chamber_height(self):return self.lug_z+self.lug_h+self.clearance
    @property
    def chamber_diameter(self):return 2*hypot(self.bar_length/2,self.bar_width/2)+2*self.clearance
    def check(self):
        if self.embed-self.chamber_height-self.stroke<.8 or self.lug<=self.clearance+.3 or (self.stroke and self.stroke<self.lug_h+self.clearance+.1):
            raise ValueError('Baionetta: sede, labbro o traversino insufficienti')
        return self
    def socket(self,fs,x,y,top,axis='x'):
        from .access import AccessKernel as A
        self.check();z=top-self.embed;g=self.clearance
        A.cyl(fs,'cut',x,y,z,self.shaft+2*g,self.embed+.02,'Sede cieca baionetta')
        A.cyl(fs,'cut',x,y,z,self.chamber_diameter,self.chamber_height,'Camera rotazione baionetta')
        w,l=self.bar_length+2*g,self.bar_width+2*g
        if axis=='y':w,l=l,w
        A.box(fs,'cut',x,y,z,w,l,self.embed+.02,'Asola ingresso baionetta')
        if self.stroke:A.box(fs,'cut',x,y,z,l,w,self.chamber_height+self.stroke,'Tasca bloccata: premere prima di ruotare')
    def crossbar(self,fs):
        from .access import AccessKernel as A
        A.box(fs,'add',0,0,self.lug_z,self.bar_width,self.bar_length,self.lug_h,'Traversino baionetta')
