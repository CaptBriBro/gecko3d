"""Panel enclosure with rigid, independent sheets, grooves and screw-mounted roof.
All geometry is stored in the shared timeline. No sealing/load certification.
"""
from itertools import combinations
from math import hypot, sqrt
import cadquery as cq
from .access import AccessKernel as A
from .mechanisms import MechanismKernel as M
from .rounded_box import RoundedBox as R
from .rail_joints import flare_value, male_section, female_section
from .joints import JointKernel as J

EPS=.02

def generate(s):
    w,l,h,b,t,r,p,g,d,f,k,o=s.width,s.length,s.height,s.base_height,s.floor,s.rim,s.panel_thickness,s.clearance,s.seat_depth,s.roof_thickness,s.hatch_thickness,s.hatch_overlap
    cr=s.corner_radius; iw,il=w-2*r,l-2*r; groove=p+2*g
    inset=cr*(1-1/sqrt(2))+.05 if cr else 0
    post=r-inset; screw_edge=post/2-s.screw_diameter/2
    if min(iw,il)<15 or cr>r/2 or groove+2>r or b-d<t+2 or h-b<10 or d+k+1>f:
        raise ValueError('Arena: dimensioni, sedi pannelli o spessori incompatibili')
    if s.pilot_diameter>=s.screw_diameter or screw_edge<.8 or s.pilot_depth>h-b-1 or r/2+inset/2+s.screw_diameter/2+.5>r-o-g:
        raise ValueError('Arena: materiale insufficiente per fissaggi o battuta sportello')
    if o<=g+.8:raise ValueError('Arena: appoggio sportello insufficiente')
    fs=[];roof=[];hatch=[]
    A.box(fs,'cut',0,0,t,iw,il,b-t+EPS,'Cavità basamento')
    A.box(roof,'cut',0,0,-EPS,iw,il,f+2*EPS,'Apertura superiore')
    A.box(roof,'cut',0,0,f-k,iw+2*(o+g),il+2*(o+g),k+EPS,'Battuta sportello')
    for sign in (-1,1):
        y=sign*(l-r)/2;x=sign*(w-r)/2
        for features,z in ((fs,b-d),(roof,-EPS)):
            A.box(features,'cut',0,y,z,iw,groove,d+EPS,'Guida pannello lungo')
            A.box(features,'cut',x,0,z,groove,il,d+EPS,'Guida pannello corto')
    for sx in (-1,1):
        for sy in (-1,1):
            x=sx*(w/2-r+post/2);y=sy*(l/2-r+post/2)
            A.box(fs,'add',x,y,b-EPS,post,post,h-b+EPS,'Montante angolare')
            A.cyl(fs,'cut',x,y,h-s.pilot_depth,s.pilot_diameter,s.pilot_depth+EPS,'Pilota montante')
            A.cyl(roof,'cut',x,y,-EPS,s.screw_diameter,f+2*EPS,'Foro vite cornice')
    def side_xy(side,offset,u):
        if side=='right':return (w/2+u,offset)
        if side=='left':return (-w/2-u,offset)
        if side=='top':return (offset,l/2+u)
        return (offset,-l/2-u)
    occupied=[];witnesses=[]
    for i,port in enumerate(s.side_ports):
        span=l if port.side in ('left','right') else w
        if abs(port.offset)+port.diameter/2+1>span/2-r or port.z-port.diameter/2<t+.8 or port.z+port.diameter/2>b-d-.8:
            raise ValueError('Arena: apertura laterale fuori dal basamento utile')
        lo,hi=port.offset-port.diameter/2,port.offset+port.diameter/2
        if any(side==port.side and lo<end+.8 and hi>start-.8 for side,start,end in occupied):raise ValueError('Arena: attacchi laterali sovrapposti')
        occupied.append((port.side,lo,hi))
        x,y=side_xy(port.side,port.offset,-r-EPS);ex,ey=side_xy(port.side,port.offset,0);nx,ny=(ex-x)/(r+EPS),(ey-y)/(r+EPS)
        normal=(nx,ny,0);origin=(x,y,port.z)
        fs.append(dict(kind='oriented_extrude_cut',label=f'Passaggio laterale {i+1}',section=dict(plane=dict(origin=origin,normal=normal,x_dir=(-ny,nx,0)),profile=M.circle(port.diameter/2)),height=r+2*EPS))
        witnesses.append(cq.Solid.makeCylinder(port.diameter/2,r+2*EPS,cq.Vector(*origin),cq.Vector(*normal)))
    for i,rail in enumerate(s.side_rails):
        if rail.insertion!='bottom' or rail.retainer_diameter:
            raise ValueError('Arena: guide basamento dal basso, senza fermo superiore')
        flare=flare_value(rail.style,rail.flare);half=rail.width/2+flare+g+flare*g/rail.depth
        span=l if rail.side in ('left','right') else w
        if abs(rail.offset)+half+1>span/2-r or rail.z<0 or rail.z+rail.height>b-d-1 or rail.depth+g>r-1:
            raise ValueError('Arena: guida fuori dal basamento o parete residua insufficiente')
        if any(side==rail.side and rail.offset-half<end+.8 and rail.offset+half>start-.8 for side,start,end in occupied):raise ValueError('Arena: guida e altro attacco sovrapposti')
        occupied.append((rail.side,rail.offset-half,rail.offset+half))
        pts=[side_xy(rail.side,rail.offset+v,u) for u,v in (male_section(rail.width,rail.depth,flare,EPS) if rail.role=='male' else female_section(rail.width,rail.depth,flare,g,EPS))]
        if rail.role=='male':fs.append(dict(kind='prism_add',points=pts,z=rail.z,height=rail.height,label=f'Guida maschio {i+1}'))
        else:fs.append(dict(kind='prism_cut',points=pts,z=-EPS,height=b-d+EPS,label=f'Sede femmina {i+1}'))
    if s.hatch_grip:
        A.box(hatch,'add',0,il/2-8,k-EPS,12,5,s.hatch_grip+EPS,'Presa sportello')
    if s.vent_count:
        vw,vl=s.vent_width,s.vent_length
        span=(s.vent_count-1)*s.vent_pitch+vw
        if (s.vent_count>1 and s.vent_pitch-vw<.8) or abs(s.vent_x)+span/2+.8>iw/2 or abs(s.vent_y)+vl/2+.8>il/2:
            raise ValueError('Arena: feritoie fuori luce o nervature insufficienti')
        for i in range(s.vent_count):
            x=s.vent_x+(i-(s.vent_count-1)/2)*s.vent_pitch;y=s.vent_y
            if s.hatch_grip and abs(x)<6+vw/2+.8 and abs(y-(il/2-8))<2.5+vl/2+.8:
                raise ValueError('Arena: feritoia interferisce con presa')
            for q in s.vertical_ports:
                if q.face=='upper' and hypot(max(0,abs(q.x-x)-vw/2),max(0,abs(q.y-y)-vl/2))<q.diameter/2+.8:
                    raise ValueError('Arena: feritoia interferisce con attacco superiore')
            A.box(hatch,'cut',x,y,-EPS,vw,vl,k+2*EPS,'Feritoia ventilazione')
    def part(name,role,profile,th,features,pos,color):
        row=M.body(name,profile,th,features,pos);row.update(mechanical_role=role,color=color,assembly_pose={'position':list(pos),'rotation':[0,0,0]});return row
    parts=[part('Arena · basamento e montanti','body',R.profile(w,l,cr),b,fs,(0,0,0),'#456780'),part('Arena · cornice avvitabile','roof_frame',R.profile(w,l,cr),f,roof,(0,0,h),'#456780'),part('Arena · sportello removibile','lid',M.rect(iw+2*o,il+2*o),k,hatch,(0,0,h+f-k),'#8ecbd9')]
    ph=h-b+2*d-2*g;bottom=b-d+g
    for sign,label in ((-1,'front'),(1,'back')):
        parts.append(part('Lastra '+label,'sheet_'+label,M.rect(iw-2*g,p),ph,[],(0,sign*(l-r)/2,bottom),'#8ecbd9'))
    for sign,label in ((-1,'left'),(1,'right')):
        parts.append(part('Lastra '+label,'sheet_'+label,M.rect(p,il-2*g),ph,[],(sign*(w-r)/2,0,bottom),'#8ecbd9'))
    if s.vertical_ports:
        from .xyz_ports import append_ports
        # Hatch is the lid; grip must not intersect any upper bore.
        for q in s.vertical_ports:
            if q.face=='upper' and s.hatch_grip and abs(q.x)<6+q.diameter/2+.8 and abs(q.y-(il/2-8))<2.5+q.diameter/2+.8:raise ValueError('Arena: attacco superiore interferisce con presa')
        append_ports(s.model_copy(update={'layout':'assembly'}),parts)
    shapes=list(map(A.shape,parts))
    for sh in shapes:
        if not sh.isValid() or len(sh.Solids())!=1:raise ValueError('Arena: solido non valido')
    for a,c in combinations(shapes,2):A.free(a,c,'componenti arena')
    for witness in witnesses:
        for sh in shapes:A.free(sh,witness,'passaggio laterale arena')
    # Sample vertical placement: roof removed before sheets, hatch removed before roof.
    for i in range(5):
        lift=(h-b+2*d+2)*i/4
        for sh in shapes[3:7]:A.free(sh.translate((0,0,lift)),shapes[0],'inserimento pannello')
        for sh in [shapes[0],*shapes[3:7]]:A.free(shapes[1].translate((0,0,(d+2)*i/4)),sh,'montaggio cornice')
        A.free(shapes[2].translate((0,0,(k+2)*i/4)),shapes[1],'estrazione sportello')
    if s.layout=='print':A.print_layout(parts)
    elif s.layout=='exploded':
        for i,row in enumerate(parts):row['position'][2]+=([0,24,42,8,8,8,8][i] if i<7 else 54 if row['mechanical_role'].startswith('port_plug_upper') else -12)
    return parts,['Arena: quattro lastre nominali indipendenti in guide inferiore e superiore, quattro piloti nei montanti e cornice avvitabile. Sportello appoggiato, non bloccato.', 'Guide laterali dal basso e passaggi indipendenti. Raccordi non strutturali. Ferramenta, tenuta, ventilazione, lavorazione delle lastre e sicurezza anti-fuga non validate.']
