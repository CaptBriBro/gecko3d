"""Exact B-rep circular ports and stepped communication sleeve. No load or seal model."""
from math import hypot
from .access import AccessKernel as A
from .joints import JointKernel as J
from .mechanisms import MechanismKernel as M
from .parametric import TimelineKernel
from ..domain.xyz_ports import TubeAdapterSettings

EPS=.02

def append_ports(s, rows):
    if not s.vertical_ports:return
    if s.layout!='assembly':raise ValueError('Attacchi Z: usare posa assembly')
    if getattr(s,'style',None) in ('slide','snap','hinge'):
        raise ValueError('Attacchi Z: chiusura mobile non ancora supportata')
    byrole={o['mechanical_role']:o for o in rows}
    plugs=[]
    for i,p in enumerate(s.vertical_ports):
        if any(q.face==p.face and hypot(p.x-q.x,p.y-q.y)<(p.diameter+q.diameter)/2+1.6 for q in s.vertical_ports[:i]):
            raise ValueError('Attacchi Z sovrapposti o troppo vicini')
        o=byrole['body'] if p.face=='lower' else byrole.get('panel',byrole['lid'])
        z=o['assembly_pose']['position'][2];depth=s.floor if p.face=='lower' else o['timeline']['height']
        raw=TimelineKernel.build(o['timeline']);x,y,d=p.x,p.y,p.diameter
        # Require full plate material, including 0.8 mm radial web. This prevents
        # machining across prior openings, rounded edges and screw bores.
        J.require_material(raw,J.cylinder(x,y,0,d+1.6,depth),'Sede attacco Z')
        # Require direct access to cavity: no wall, raised floor or screw boss.
        zz=z+depth if p.face=='lower' else z-2
        witness=J.cylinder(x,y,zz,d,2)
        for part in rows:
            if part is o:
                A.free(A.shape(part),witness,'accesso interno attacco Z')
            else:
                # For framed lids the full diameter must pass through the frame.
                a=z if p.face=='lower' else z-2
                b=z+depth+2 if p.face=='lower' else max(s.height,z+depth)+2
                A.free(A.shape(part),J.cylinder(x,y,a,d,b-a),'attacco Z e altro componente')
        fs=o['timeline']['features'];A.cyl(fs,'cut',x,y,-EPS,d,depth+2*EPS,f'Attacco Z {p.face} {i+1}')
        from ..domain.parametric import BodyTimeline
        o['timeline']=BodyTimeline.model_validate(o['timeline']).model_dump(mode='json')
        out=TimelineKernel.build(o['timeline'])
        if not out.isValid() or len(out.Solids())!=1:raise ValueError('Attacco Z: corpo non valido')
        A.free(out,J.cylinder(x,y,0,d,depth),'luce attacco Z')
        if p.plugged:
            from ..domain.fastener_kits import PortPlugSettings
            from .fastener_kits import generate as plug_generate
            from math import pi
            plug=plug_generate(PortPlugSettings(diameter=d,insert_depth=depth,clearance=p.plug_clearance,flange_margin=p.plug_flange_margin,grip_width=min(8,d),grip_height=3))[0][0]
            # Ensure the complete flange has a supporting annulus at the exposed face.
            ann=J.cylinder(x,y,depth-.5 if p.face=='upper' else 0,d+2*p.plug_flange_margin,.5).cut(J.cylinder(x,y,depth-.5 if p.face=='upper' else 0,d,.5))
            J.require_material(out,ann,'Appoggio flangia tappo')
            plug.update(mechanical_role=f'port_plug_{p.face}_{i}',assembly_pose={'position':[x,y,z if p.face=='upper' else z+depth],'rotation':[0,0,0] if p.face=='upper' else [pi,0,0]})
            plug.update(plug['assembly_pose']);plugs.append(plug)
    for plug in plugs:
        for o in rows:A.free(A.shape(plug),A.shape(o),'tappo e modulo')
        rows.append(plug)



def generate(s):
    ld=s.lower_diameter-2*s.clearance;ud=s.upper_diameter-2*s.clearance
    if min(ld,ud)-s.bore<1.6:raise ValueError('Adattatore: parete radiale minima 0,8 mm')
    d=max(s.lower_diameter,s.upper_diameter)+2*s.flange_margin
    h=s.bridge_height;lo=s.lower_insert;hi=s.upper_insert
    fs=[]
    A.cyl(fs,'add',0,0,-lo,ld,lo+EPS,'Innesto inferiore')
    A.cyl(fs,'add',0,0,h-EPS,ud,hi+EPS,'Innesto superiore')
    A.cyl(fs,'cut',0,0,-lo-EPS,s.bore,lo+h+hi+2*EPS,'Luce passante')
    o=M.body('Raccordo passante a doppio innesto',M.circle(d/2),h,fs)
    o.update(mechanical_role='adapter',color='#d6a044',assembly_pose={'position':[0,0,0],'rotation':[0,0,0]})
    shape=A.shape(o)
    if not shape.isValid() or len(shape.Solids())!=1:raise ValueError('Raccordo non valido')
    A.free(shape,J.cylinder(0,0,-lo,s.bore,lo+h+hi),'luce raccordo')
    if s.layout=='print':A.print_layout([o])
    return [o],['Raccordo rigido passante: doppio innesto con gioco radiale dichiarato. Non è un fissaggio strutturale, una guarnizione o un raccordo a pressione validato.']


def _module(recipe):
    kind=recipe.get('kind','modular_nest')
    if kind=='modular_nest':
        from ..domain.nest import NestSettings
        from .nest import NestKernel
        s=NestSettings.model_validate(recipe);parts=NestKernel.generate(s)[0]
    elif kind=='box_closure':
        from ..domain.mechanical import BoxClosureSettings
        from .closures import ClosureKernel
        s=BoxClosureSettings.model_validate(recipe);parts=ClosureKernel.generate(s)[0]
    elif kind=='modular_outworld':
        from ..domain.outworld import OutworldSettings
        from .outworld import generate as outworld
        s=OutworldSettings.model_validate(recipe);parts=outworld(s)[0]
    elif kind=='tower_nest':
        from ..domain.tower_nest import TowerNestSettings
        from .tower_nest import generate as tower
        s=TowerNestSettings.model_validate(recipe);parts=tower(s)[0]
    else:raise ValueError('Tipo modulo non supportato')
    if s.layout!='assembly':raise ValueError('Richiesta posa assembly')
    return s,parts


def plan(lower,upper,adapter,lower_index=0,upper_index=0):
    """Explicit nominal pose; does not mutate project or persist mates."""
    from .recipe_cartridge import assembly_shapes
    a,aa=_module(lower);b,bb=_module(upper)
    excluded=[]
    def port(s,parts,face,index):
        if s.kind=='tower_nest':
            if index!=0:raise ValueError('Torre: un solo attacco per superficie')
            if face=='lower' and s.bottom_port:
                return s.bottom_port_x,s.bottom_port_y,0,s.bottom_port_diameter,s.base_height-s.seat_depth
            if face!='upper' or not s.top_port:raise ValueError('Attacco torre non abilitato')
            if any(o['mechanical_role']=='plug' for o in parts):
                excluded.append('plug')
                parts[:]=[o for o in parts if o['mechanical_role']!='plug']
            return s.top_port_x,s.top_port_y,s.base_height-s.seat_depth+s.tube_height+s.lid_thickness+s.top_port_height,s.top_port_diameter,s.top_port_height
        ports=[p for p in s.vertical_ports or [] if p.face==face]
        if index<0 or index>=len(ports):raise ValueError('Attacco Z non presente')
        p=ports[index]
        if p.plugged:raise ValueError('Attacco Z chiuso da tappo')
        roles={o['mechanical_role']:o for o in parts}
        o=roles['body'] if face=='lower' else roles.get('panel',roles['lid'])
        d=s.floor if face=='lower' else o['timeline']['height']
        z=0 if face=='lower' else o['assembly_pose']['position'][2]+d
        return p.x,p.y,z,p.diameter,d
    x,y,z,d,t=port(a,aa,'upper',lower_index);u,v,w,e,k=port(b,bb,'lower',upper_index)
    s=TubeAdapterSettings.model_validate(adapter)
    if s.layout!='assembly' or abs(d-s.lower_diameter)>1e-8 or abs(e-s.upper_diameter)>1e-8:raise ValueError('Diametri raccordo incompatibili')
    if s.lower_insert>t+1e-8 or s.upper_insert>k+1e-8:raise ValueError('Innesto più profondo della sede')
    offset=(x-u,y-v,z+s.bridge_height-w);pos=(x,y,z)
    sa=assembly_shapes(aa);sb=assembly_shapes(bb);key=A.shape(generate(s)[0][0]).translate(pos)
    for sh in sa:A.free(sh,key,'raccordo inferiore')
    for i in range(5):
        dz=(4-i)*max(1,s.upper_insert)/4
        for sh in sb:
            moved=sh.translate((offset[0],offset[1],offset[2]+dz))
            A.free(moved,key,'inserimento modulo superiore')
            for fixed in sa:A.free(fixed,moved,'moduli sovrapposti')
    for i in range(5):
        moved=key.translate((0,0,(4-i)*s.lower_insert/4))
        for sh in sa:A.free(sh,moved,'inserimento raccordo inferiore')
    passage=J.cylinder(x,y,z-s.lower_insert,s.bore,s.lower_insert+s.bridge_height+s.upper_insert)
    for sh in sa+[q.translate(offset) for q in sb]+[key]:A.free(sh,passage,'luce continua raccordo')
    return {'offset':list(offset),'adapter_position':list(pos),'excluded_lower_roles':excluded,'bore':s.bore,'samples':5,'structural':False}
