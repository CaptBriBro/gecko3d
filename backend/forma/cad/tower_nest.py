"""Cylindrical multipart nest with exact circular shelves and alternating passages."""
from itertools import combinations
from math import hypot
from .joints import JointKernel as J
from .mechanisms import MechanismKernel as M
from .access import AccessKernel as A

EPS=.02

def generate(s):
    r=s.diameter/2; inner=r-s.tube_wall; g=s.clearance; core=inner-g
    seat=s.seat_depth; z=s.base_height-seat; top=z+s.tube_height
    core_h=s.tube_height-seat-s.top_chamber_height
    pitch=(core_h-s.shelf_thickness)/(s.levels-1)
    if z<2 or pitch-s.shelf_thickness<3:raise ValueError('Fondo o spazio fra ripiani insufficiente')
    if s.passage_offset-s.passage_diameter/2<s.shaft_diameter/2+1 or s.passage_offset+s.passage_diameter/2>core-1:raise ValueError('Passaggio incompatibile con albero o bordo')
    if inner-g<=0 or s.base_margin<=g+1:raise ValueError('Sede tubo incompatibile')
    if s.top_port and hypot(s.top_port_x,s.top_port_y)+s.top_port_diameter/2+s.top_port_wall>inner-g-1:raise ValueError('Attacco superiore fuori dal coperchio')
    def part(name,role,radius,height,fs,pos,color):
        o=M.body(name,M.circle(radius),height,fs,pos)
        o.update(mechanical_role=role,color=color,assembly_pose={'position':list(pos),'rotation':[0,0,0]});return o
    fs=[];A.cyl(fs,'cut',0,0,z,2*(r+g),seat+EPS,'Sede tubo e nucleo')
    if s.bottom_port:
        if hypot(s.bottom_port_x-s.passage_offset,s.bottom_port_y)+s.bottom_port_diameter/2>s.passage_diameter/2+1e-8:
            raise ValueError('Attacco inferiore torre: deve coincidere con il passaggio del primo ripiano')
        A.cyl(fs,'cut',s.bottom_port_x,s.bottom_port_y,-EPS,s.bottom_port_diameter,z+2*EPS,'Foro inferiore passante')
    base=part('Base torre','base',r+s.base_margin,s.base_height,fs,(0,0,0),'#456780')
    fs=[];A.cyl(fs,'cut',0,0,-EPS,2*inner,s.tube_height+2*EPS,'Cavità tubo')
    if s.side_ports:
        from .organic_tower import side_features
        fs.extend(side_features(s,inner,r))
    tube=part('Tubo trasparente (geometria nominale)','tube',r,s.tube_height,fs,(0,0,z),'#8ecbd9')
    fs=[]
    if s.core_style=='organic':
        from .organic_tower import features,verify_passages
        fs,core_h,shelves=features(s,core,core_h)
        insert=part('Nucleo a camere organiche','core',core,core_h,fs,(0,0,z),'#d7cdb5')
        verify_passages(s,A.shape(insert),z,shelves)
    else:
        if s.organic_chambers:raise ValueError('Ricette camere richiedono core_style=organic')
        for i in range(s.levels):
            zz=i*pitch
            A.cyl(fs,'add',0,0,zz,2*core,s.shelf_thickness,'Ripiano '+str(i+1))
            A.cyl(fs,'cut',(-1)**i*s.passage_offset,0,zz-EPS,s.passage_diameter,s.shelf_thickness+2*EPS,'Passaggio '+str(i+1))
        insert=part('Nucleo a ripiani alternati','core',s.shaft_diameter/2,core_h,fs,(0,0,z),'#d7cdb5')
    if s.side_ports:
        from .organic_tower import verify_side_ports
        verify_side_ports(s,A.shape(insert),z,inner)
    fs=[];A.cyl(fs,'add',0,0,-seat,2*(inner-g),seat+EPS,'Battuta tappo')
    if s.top_port:
        A.cyl(fs,'add',s.top_port_x,s.top_port_y,s.lid_thickness-EPS,s.top_port_diameter+2*s.top_port_wall,s.top_port_height+EPS,'Bocchettone superiore')
        A.cyl(fs,'cut',s.top_port_x,s.top_port_y,-seat-EPS,s.top_port_diameter,seat+s.lid_thickness+s.top_port_height+2*EPS,'Foro superiore passante')
    lid=part('Tappo superiore','lid',r+s.base_margin/2,s.lid_thickness,fs,(0,0,top),'#456780')
    parts=[base,tube,insert,lid]
    if s.top_port and s.top_plug:
        fs=[];plug_h=3;depth=min(s.top_port_height-1,5)
        A.cyl(fs,'add',0,0,-depth,s.top_port_diameter-2*g,depth+EPS,'Perno tappo removibile')
        parts.append(part('Tappo cieco','plug',s.top_port_diameter/2+s.top_port_wall,plug_h,fs,(s.top_port_x,s.top_port_y,top+s.lid_thickness+s.top_port_height),'#d6a044'))
    shapes=[A.shape(o) for o in parts]
    for sh in shapes:
        if not sh.isValid() or len(sh.Solids())!=1:raise ValueError('Solido torre non valido')
    for a,b in combinations(shapes,2):A.free(a,b,'componenti torre')
    if s.bottom_port:
        witness=J.cylinder(s.bottom_port_x,s.bottom_port_y,0,s.bottom_port_diameter,z+s.shelf_thickness+1)
        for sh in shapes:A.free(sh,witness,'passaggio inferiore torre')
    if s.layout=='print':A.print_layout(parts)
    elif s.layout=='exploded':
        for i,o in enumerate(parts):o['position'][2]+=i*15
    return parts,['Torre sperimentale: camere organiche raccordate oppure ripiani circolari; tubo nominale e tappo superiore opzionale.','Il tappo cieco è removibile manualmente; non è una valvola anti-fuga. Verificare arrampicabilità, ventilazione, tenuta, materiali, montaggio e sicurezza fisica.']
