"""Raised rectangular areas and exact planar ramps on the nominal nest floor."""
import cadquery as cq
from .access import AccessKernel as A
from .rounded_box import RoundedBox as R
from .parametric import TimelineKernel

EPS=.02


def append_floor_levels(s, fs, ro, ri, stack, reserved):
    f=s.floor
    roof=stack.panel_z if stack else s.height
    if len(fs)+sum(1+(level.ramp_side!='none') for level in s.floor_levels)>80:
        raise ValueError('Configurazione oltre il limite di 80 lavorazioni')
    raw=TimelineKernel.build(dict(profile=R.profile(s.width,s.length,ro),height=s.height,features=fs))
    previous=[]
    def block(x,y,z,w,l,h):
        return cq.Workplane('XY').box(w,l,h,centered=(True,True,False)).translate((x,y,z)).val()
    for i,level in enumerate(s.floor_levels):
        x,y=level.center;w,l,r=level.width,level.length,level.rise
        label=f'Livello pavimento {i+1}'
        if f+r+2>roof:raise ValueError(label+': altezza libera minima 2 mm sotto chiusura')
        if level.ramp_side!='none' and level.ramp_length<r:raise ValueError(label+': rampa oltre 45 gradi')
        rw,rl=w,l;rx,ry=x,y
        side=level.ramp_side;run=level.ramp_length
        if side in ('left','right'):
            rw+=run;rx+=(-1 if side=='left' else 1)*run/2
        if side in ('bottom','top'):
            rl+=run;ry+=(-1 if side=='bottom' else 1)*run/2
        if any(not R.contains(s.width-2*s.wall,s.length-2*s.wall,ri,rx+sx*rw/2,ry+sy*rl/2) for sx in (-1,1) for sy in (-1,1)):
            raise ValueError(label+': fuori dalla cavità interna')
        footprint=block(rx,ry,f,rw,rl,roof-f)
        A.free(block(x,y,f,w,l,r+2),raw,label+' e materiale esistente (luce minima)')
        for obstacle in reserved:A.free(footprint,obstacle,label+' e passaggio/fissaggio')
        for old in previous:A.free(footprint,old,label+' e altro livello')
        features=[dict(kind='box_add',x=x,y=y,z=f-EPS,width=w,length=l,height=r+EPS,label=label)]
        if side!='none':
            ux,uy={'left':(1,0),'right':(-1,0),'bottom':(0,1),'top':(0,-1)}[side]
            cross=l if ux else w
            nx,ny=uy,-ux
            start=(x-ux*((w if ux else l)/2+run),y-uy*((w if ux else l)/2+run))
            origin=(start[0]-nx*cross/2,start[1]-ny*cross/2,f)
            plane=cq.Plane(origin=origin,xDir=(ux,uy,0),normal=(nx,ny,0))
            shape=cq.Workplane(plane).polyline([(0,0),(run,0),(run,r)]).close().extrude(cross).val()
            A.free(shape,raw,label+' rampa e materiale esistente')
            A.free(shape.translate((0,0,2)),raw,label+' rampa e materiale esistente (luce minima)')
            points=[(0,-EPS),(run+EPS,-EPS),(run+EPS,r),(run,r),(0,0)]
            features.append(dict(kind='oriented_extrude_add',section=dict(plane=dict(origin=origin,normal=(nx,ny,0),x_dir=(ux,uy,0)),profile=dict(kind='polygon',points=points)),height=cross,label=label+' · rampa'))
        fs.extend(features)
        previous.append(footprint)
