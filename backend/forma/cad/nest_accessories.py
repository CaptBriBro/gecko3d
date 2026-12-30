"""Mechanical-only side/stack interfaces and removable hydration cartridge."""
import cadquery as cq
from .access import AccessKernel as A
from .mechanisms import MechanismKernel as M
from .rounded_box import RoundedBox as R
from .rail_joints import flare_value,male_section,female_section,retainer_geometry
EPS=.02

def prism(points,z,height):
    return cq.Workplane('XY',origin=(0,0,z)).polyline(points).close().extrude(height).val()

def append_connectors(s,fs,ro,reserved,stack=None,lf=None):
    w,l,h,t,g=s.width,s.length,s.height,s.wall,s.clearance
    occupied=list(reserved)
    def reserve(shape):
        for other in occupied:A.free(shape,other,'attacco meccanico e accessorio')
        occupied.append(shape)
    for i,r in enumerate(s.side_rails or []):
        along_x=r.side in ('left','right');sign=1 if r.side in ('right','top') else -1
        span,cross=(w,l) if along_x else (l,w)
        def xy(u,v):
            a=sign*(span/2+u);b=r.offset+v
            return (a,b) if along_x else (b,a)
        flare=flare_value(r.style,r.flare)
        half=r.width/2;tip=half+flare;extra=g+flare*g/r.depth
        if abs(r.offset)+tip+extra+2>cross/2-ro:raise ValueError('Guida troppo vicina all’angolo')
        top=r.insertion=='top'
        if top:
            seat_z=stack.z if stack else h
            roof=seat_z+s.lid
            if r.role!='female' or lf is None or abs(r.z+r.height-roof)>1e-8 or r.z<s.floor+g+1 or r.z>=seat_z-2 or (stack and abs(stack.depth-s.lid)>1e-8):
                raise ValueError('Sede dall’alto: femmina, coperchio a filo se incassato, quota finale alla sommità e fondo residuo')
            if stack and stack.framed and r.depth+g+1>min(stack.panel_inset-stack.pg,stack.open_inset):
                raise ValueError('Guida superiore invade la sede del pannello o la finestra')
        elif r.z+r.height>h-1:raise ValueError('Guida oltre altezza corpo')
        if getattr(s,r.side+'_enabled',False) and r.role=='male':raise ValueError('Guida maschio su lato con tunnel: sequenze di inserimento incompatibili')
        lock=retainer_geometry(r,g)
        if lock and not top:raise ValueError('Fermo a vite disponibile solo per chiave dall’alto')
        if lock and stack and lock[0]<stack.lid_inset+r.retainer_diameter/2+.6:
            raise ValueError('Fermo troppo vicino al bordo coperchio incassato')
        if r.role=='male':
            pts=[xy(u,v) for u,v in male_section(r.width,r.depth,flare,EPS)]
            reserve(prism(pts,r.z,r.height))
            fs.append(dict(kind='prism_add',points=pts,z=r.z,height=r.height,label=f'Guida maschio {i+1}'))
        else:
            reach=r.depth+g+max(t,2);wide=max(tip+extra+2,lock[2] if lock else 0)
            if lock and abs(r.offset)+wide>cross/2-ro:raise ValueError('Supporto guida troppo vicino all’angolo')
            pad=[xy(-reach,-wide),xy(EPS,-wide),xy(EPS,wide),xy(-reach,wide)]
            pad_h=(stack.z if top else stack.panel_z) if stack else h
            if top and stack and stack.framed and reach>stack.panel_inset-stack.pg:
                raise ValueError('Supporto guida invade la sede del pannello')
            if not top and r.z+r.height>pad_h-1:raise ValueError('Guida oltre battuta coperchio')
            reserve(prism(pad,0,pad_h))
            fs.append(dict(kind='prism_add',points=pad,z=0,height=pad_h,label=f'Supporto guida femmina {i+1}'))
            slot=[xy(u,v) for u,v in female_section(r.width,r.depth,flare,g,EPS)]
            low=r.z-g if top else -EPS
            fs.append(dict(kind='prism_cut',points=slot,z=low,height=(h if top else pad_h)-low+EPS,label=f'Cava guida femmina {i+1}'))
            if top:
                lf.append(dict(kind='prism_cut',points=slot,z=-EPS,height=s.lid+2*EPS,label=f'Accesso superiore guida {i+1}'))
                if lock:
                    px,py,_=lock
                    if pad_h-r.retainer_depth<s.floor+.8:raise ValueError('Fermo: materiale insufficiente sotto il pilota')
                    for sign_y in (-1,1):
                        x,y=xy(-px,sign_y*py)
                        if r.retainer_mode=='bayonet':
                            from .bayonet_lock import BayonetProfile
                            BayonetProfile(r.retainer_pilot,r.retainer_lug,g,r.retainer_depth).socket(fs,x,y,pad_h,'x' if along_x else 'y')
                        else:A.cyl(fs,'cut',x,y,pad_h-r.retainer_depth,r.retainer_pilot,r.retainer_depth+EPS,'Pilota fermo chiave')
                        A.cyl(lf,'cut',x,y,-EPS,r.retainer_diameter,s.lid+2*EPS,'Foro coperchio fermo chiave')
    if getattr(s,'stack_posts',False):
        d,p,ext,dep,offset,gap=s.stack_post_diameter,s.stack_pin_diameter,s.stack_pin_length,s.stack_socket_depth,s.stack_offset_y,s.stack_gap
        if not (s.stack_top or s.stack_bottom) or p+2*g+2.4>d or ext>dep-g or dep>=h+gap-2:raise ValueError('Perno/sede impilamento incompatibili')
        if offset+d/2+1>l/2-ro or offset<d/2+.5:raise ValueError('Posizione supporti impilamento incompatibile')
        for sx in (-1,1):
            for sy in (-1,1):
                x=sx*(w/2+d/2+g);y=sy*offset
                top=h+gap if s.stack_top else h
                tool=cq.Workplane('XY').circle(d/2).extrude(top).translate((x,y,0)).val()
                bridge_width=g+d/3+EPS
                bx=sx*(w/2+bridge_width/2-EPS)
                bridge=cq.Workplane('XY').box(bridge_width,d/2,h,centered=(True,True,False)).translate((bx,y,0)).val()
                reserve(tool.fuse(bridge))
                A.box(fs,'add',bx,y,0,bridge_width,d/2,h,'Ponte supporto impilamento')
                A.cyl(fs,'add',x,y,0,d,top,'Supporto impilamento')
                if s.stack_top:A.cyl(fs,'cut',x,y,top-dep,p+2*g,dep+EPS,'Sede superiore impilamento')
                if s.stack_bottom:A.cyl(fs,'add',x,y,-ext,p,ext+EPS,'Perno inferiore impilamento')
    return occupied

def hydration_parts(s,body,lid,panel,others,reserved,ri,stack):
    if not s.hydration_enabled:return []
    w,l,h,t,f,d,n=s.hydration_width,s.hydration_length,s.hydration_height,s.hydration_wall,s.hydration_floor,s.hydration_hole,s.hydration_holes
    x,y,z=s.hydration_x,s.hydration_y,s.floor;plate=s.hydration_plate;g=s.clearance
    roof=stack.panel_z if stack else s.height
    if min(w,l)<=2*t+2 or h<=f+2 or z+h+plate+2>roof:raise ValueError('Serbatoio: dimensioni o altezza libera insufficienti')
    if not all(R.contains(s.width-2*s.wall,s.length-2*s.wall,ri,x+sx*w/2,y+sy*l/2,.2) for sx in (-1,1) for sy in (-1,1)):raise ValueError('Serbatoio fuori dalla cavità')
    env=cq.Workplane('XY').box(w,l,h+plate,centered=(True,True,False)).translate((x,y,z)).val()
    for shape in [A.shape(body),A.shape(lid)]+([A.shape(panel)] if panel else [])+[A.shape(o) for o in others]+list(reserved):A.free(env,shape,'serbatoio e geometria/ingresso esistente')
    fs=[];A.box(fs,'cut',0,0,f,w-2*t,l-2*t,h-f+EPS,'Cavità acqua')
    cup=M.body('Cartuccia idratazione',M.rect(w,l),h,fs)
    pf=[];lip_h=1.2;lw=w-2*t-2*g;ll=l-2*t-2*g
    if min(lw,ll)<=d+2:raise ValueError('Piastra serbatoio troppo piccola')
    A.box(pf,'add',0,0,-lip_h,lw,ll,lip_h+EPS,'Guida centraggio')
    pitch=(lw-d-2)/(n-1) if n>1 else 0
    if n>1 and pitch<d+1:raise ValueError('Fori idratazione troppo vicini')
    for i in range(n):A.cyl(pf,'cut',0 if n==1 else (i-(n-1)/2)*pitch,0,-lip_h-EPS,d,plate+lip_h+2*EPS,'Foro per stoppino')
    cap=M.body('Piastra portastoppini',M.rect(w,l),plate,pf)
    for o,role,pos,color in [(cup,'hydration_cup',(x,y,z),'#63a9bf'),(cap,'hydration_cap',(x,y,z+h),'#d8b27b')]:o.update(mechanical_role=role,color=color,assembly_pose={'position':list(pos),'rotation':[0,0,0]})
    A.free(A.shape(cup),A.shape(cap),'cartuccia e piastra')
    return [cup,cap]

def mating_offset(a,b,axis='z'):
    """Explicit static placement and sampled vertical insertion, not persistent Z."""
    from .nest import NestKernel
    g=a.clearance; direction=1
    if abs(g-b.clearance)>1e-8:raise ValueError('Giochi differenti')
    if axis=='z':
        if not (a.stack_posts and a.stack_top and b.stack_posts and b.stack_bottom):raise ValueError('Supporti impilamento mancanti')
        for k in ('width','stack_offset_y','stack_post_diameter','stack_pin_diameter','stack_pin_length','stack_socket_depth','stack_gap'):
            if abs(getattr(a,k)-getattr(b,k))>1e-8:raise ValueError('Impilamento incompatibile: '+k)
        off=(0,0,a.height+a.stack_gap);travel=b.stack_pin_length
    elif axis in ('x','y'):
        side1,side2=('right','left') if axis=='x' else ('top','bottom')
        aa=sorted([r for r in a.side_rails or [] if r.side==side1],key=lambda r:r.offset);bb=sorted([r for r in b.side_rails or [] if r.side==side2],key=lambda r:r.offset)
        if not aa or len(aa)!=len(bb):raise ValueError('Guide complementari mancanti')
        delta=aa[0].offset-bb[0].offset
        if len({r.role for r in aa})!=1:raise ValueError('Guide miste: direzioni di inserimento incompatibili')
        direction=1 if aa[0].role=='male' else -1
        for x,y in zip(aa,bb):
            if {x.role,y.role}!={'male','female'} or x.insertion!='bottom' or y.insertion!='bottom' or x.style!=y.style or any(abs(getattr(x,k)-getattr(y,k))>1e-8 for k in ('width','depth','flare','height','z')) or abs(x.offset-y.offset-delta)>1e-8:raise ValueError('Guide incompatibili')
        off=((a.width+b.width)/2+g,delta,0) if axis=='x' else (delta,(a.length+b.length)/2+g,0)
        travel=max(a.height,b.height)+max(a.lid,b.lid)+max(a.gate_grip,b.gate_grip)+1
    else:raise ValueError('Asse x, y o z')
    from .recipe_cartridge import assembly_shapes
    sa=assembly_shapes(NestKernel.generate(a.model_copy(update={'layout':'assembly'}))[0])
    sb=assembly_shapes(NestKernel.generate(b.model_copy(update={'layout':'assembly'}))[0])
    for i in range(5):
        v=(off[0],off[1],off[2]+direction*travel*i/4)
        for u in sa:
            for q in sb:A.free(u,q.translate(v),'accoppiamento meccanico campionato')
    return off
