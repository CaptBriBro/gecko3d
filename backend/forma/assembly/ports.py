"""Shared connector geometry: port metadata is reviewed, never inferred from STEP."""
from dataclasses import dataclass
from math import cos,sin,radians

@dataclass(frozen=True)
class PlacedPort:
    x:float
    y:float
    z:float
    dx:int
    dy:int
    width:float
    height:float
    def opening(self,bounds,wall,clearance):
        x0,y0,x1,y1=bounds;w=self.width+2*clearance;h=self.height+2*clearance
        if self.dy:
            edge=y1 if self.dy>0 else y0;gap=(edge-self.y)*self.dy
            center=(self.x,edge+self.dy*wall/2,self.z);dims=(w,wall+2,h)
        else:
            edge=x1 if self.dx>0 else x0;gap=(edge-self.x)*self.dx
            center=(edge+self.dx*wall/2,self.y,self.z);dims=(wall+2,w,h)
        return center,dims,gap
    def access_bounds(self,bounds,clearance):
        x0,y0,x1,y1=bounds;half=self.width/2+clearance;low=self.z-self.height/2-clearance;high=self.z+self.height/2+clearance
        if self.dy:
            edge=y1 if self.dy>0 else y0
            return (self.x-half,min(self.y,edge),low,self.x+half,max(self.y,edge),high)
        edge=x1 if self.dx>0 else x0
        return (min(self.x,edge),self.y-half,low,max(self.x,edge),self.y+half,high)

class PortPlacement:
    @staticmethod
    def place(i,c,port,mount):
        x,y,dx,dy={'front':(port.offset,-c.length/2,0,-1),'back':(port.offset,c.length/2,0,1),'left':(-c.width/2,port.offset,-1,0),'right':(c.width/2,port.offset,1,0)}[port.side]
        a=radians(i.rotation);co,si=cos(a),sin(a)
        return PlacedPort(i.x+x*co-y*si,i.y+x*si+y*co,mount+port.bottom+port.height/2,round(dx*co-dy*si),round(dx*si+dy*co),port.width,port.height)
