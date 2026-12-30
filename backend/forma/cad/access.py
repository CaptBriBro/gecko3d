"""Independent parametric printable hatch and interlocking enclosure portal kits."""
import math
from .mechanisms import MechanismKernel as M
from .parametric import TimelineKernel
from .rounded_box import RoundedBox as R
from .geometry import transform
from .joints import JointKernel as J

EPS=.02
class AccessKernel:
    @staticmethod
    def box(fs,op,x,y,z,w,l,h,label):
        fs.append(dict(kind='box_'+op,x=x,y=y,z=z,width=w,length=l,height=h,label=label))
    @staticmethod
    def cyl(fs,op,x,y,z,d,h,label):
        fs.append(dict(kind='cylinder_'+op,x=x,y=y,z=z,diameter=d,height=h,label=label))
    @staticmethod
    def part(name,role,w,l,h,fs,pos,corner_radius=0):
        o=M.body(name,R.profile(w,l,corner_radius),h,fs,pos)
        o.update(mechanical_role=role,assembly_pose={'position':list(pos),'rotation':[0,0,0]})
        o['color']={'frame':'#399c8b','panel':'#729ac3','stop':'#d3ad6c','male':'#399c8b','female':'#729ac3'}[role]
        return o
    @staticmethod
    def shape(o):return transform(TimelineKernel.build(o['timeline']),{**o,**o['assembly_pose']})
    @staticmethod
    def free(a,b,label):
        if a.intersect(b).Volume()>1e-5:raise ValueError('Interferenza: '+label)
    @staticmethod
    def print_layout(parts):
        x=0
        for o in parts:
            bb=TimelineKernel.build(o['timeline']).BoundingBox()
            o['position']=[x-bb.xmin,-bb.ymin,-bb.zmin];x+=bb.xlen+8
    @classmethod
    def hatch(cls,s):
        w,l,ov,f,p,r,g=s.opening_width,s.opening_length,s.overlap,s.frame_thickness,s.panel_thickness,s.rail_wall,s.clearance
        pw,pl=w+2*ov,l+2*ov;travel=l+ov+g
        y0=-travel/2;span=pl+travel+2*g;end=span/2
        stop_l=4;fw=pw+2*(g+r+3);fl=span+2*(stop_l+3)
        a=[];b=[];c=[];box=cls.box;cyl=cls.cyl
        box(a,'cut',0,y0,-EPS,w,l,f+2*EPS,'Apertura passante')
        # Panel rides on frame, retained by two L-shaped lips along entire stroke.
        for sign in (-1,1):
            x=sign*(pw/2+g+r/2)
            box(a,'add',x,0,f-EPS,r,span,p+g+r+EPS,'Spalla guida')
            lip=r+max(1.2,g+.8)
            box(a,'add',sign*(pw/2+g+r-lip/2),0,f+p+g-EPS,lip,span,r+EPS,'Labbro guida')
        box(a,'add',0,end+stop_l/2,f-EPS,pw+2*g+2*r,stop_l,p+g+EPS,'Fine corsa apertura')
        # Finger notch: side of panel facing the insertion end; does not pierce the opening when closed.
        box(b,'cut',0,-pl/2,-EPS,min(12,w/3),2*min(ov/3,2),p+2*EPS,'Presa dita')
        if s.magnet=='round':
            d=s.magnet_diameter+2*s.glue_clearance;dep=s.magnet_thickness+s.glue_clearance
            if ov<d+1 or min(p,f)<dep+.8:raise ValueError('Magnete: sovrapposizione o spessore insufficiente')
            # Place one pair on rear overlap, clear of the grip and aperture.
            my=l/2+ov/2
            cyl(a,'cut',0,y0+my,f-dep,d,dep+EPS,'Sede magnete telaio')
            cyl(b,'cut',0,my,-EPS,d,dep+EPS,'Sede magnete sportello')
        parts=[cls.part('Telaio con guide','frame',fw,fl,f,a,(0,0,0)),cls.part('Sportellino','panel',pw,pl,p,b,(0,y0,f))]
        if s.stop=='screw':
            if f<2.8:raise ValueError('Fondo troppo sottile per il fermo avvitato')
            sy=-end-stop_l/2
            for x in (-pw/4,pw/4):
                cyl(a,'cut',x,sy,f-2,1.8,2+EPS,'Foro pilota fermo')
                cyl(c,'cut',x,0,-EPS,2.4,p+g+2*EPS,'Foro vite fermo')
            parts[0]=cls.part('Telaio con guide','frame',fw,fl,f,a,(0,0,0))
            parts.append(cls.part('Fermo removibile a due viti','stop',pw,stop_l,p+g,c,(0,sy,f)))
        shapes=list(map(cls.shape,parts))
        for i,v in enumerate(shapes):
            for u in shapes[i+1:]:cls.free(v,u,'posa chiusa')
        for i in range(9):
            panel=shapes[1].translate((0,travel*i/8,0))
            for fixed in shapes[:1]+shapes[2:]:cls.free(fixed,panel,'corsa campionata sportello')
        # Geometric full access at the open position.
        if shapes[1].translate((0,travel,0)).BoundingBox().ymin<y0+l/2-1e-6:raise ValueError('Apertura non liberata')
        if s.layout=='open':parts[1]['position'][1]+=travel
        elif s.layout=='print':cls.print_layout(parts)
        return parts,[f'Corsa utile {travel:.2f} mm, 9 pose campionate; apertura completamente libera a fine corsa.', 'Fermo anteriore removibile con due viti (fori 2,4 mm, pilota 1,8 mm) se selezionato. Hardware e magneti non inclusi; verificare polarità e viti reali.', 'Guide a doppio labbro; verificare orientamento di stampa e giochi reali. Nessun detent elastico o simulazione della forza.']
    @classmethod
    def portal(cls,s):
        wa,wb,l,h,t,w,z,d,c,g=s.width_a,s.width_b,s.length,s.height,s.wall,s.opening_width,s.opening_height,s.overlap_depth,s.collar,s.clearance
        outer_w,outer_h=w+2*c,z+2*c;socket_w,socket_h=outer_w+2*g,outer_h+2*g
        rw,rh=socket_w+2*c,socket_h+2*c;zc=h/2
        if rw>l-2*t or rh>h-2*t or d+g+c>wb-2*t or wa<=2*t:raise ValueError('Portale troppo grande per pareti e cavità')
        if d<=2*g:raise ValueError('Innesto troppo corto')
        a=[];b=[];box=cls.box;cyl=cls.cyl
        ra,ia=R.radii(wa,l,t,s.corner_radius_a,s.inner_corner_radius_a);rb,ib=R.radii(wb,l,t,s.corner_radius_b,s.inner_corner_radius_b)
        if (ra and outer_w/2+.5>l/2-ra) or (rb and rw/2+.5>l/2-rb) or (ia and outer_w/2+.5>(l-2*t)/2-ia) or (ib and rw/2+.5>(l-2*t)/2-ib):raise ValueError('Portale troppo vicino agli angoli arrotondati')
        for fs,x,ri in ((a,wa,ia),(b,wb,ib)):R.feature(fs,'cut',t,x-2*t,l-2*t,h-t+EPS,ri,'Cavità scatola')
        # A sleeve starts inside A wall and ends d mm outside it. B socket begins at exterior face.
        box(a,'add',wa/2+d/2-EPS/2,0,zc-outer_h/2, d+EPS,outer_w,outer_h,'Cornice maschio')
        box(a,'cut',wa/2+(d-t)/2,0,zc-z/2,d+t+2*EPS,w,z,'Passaggio maschio')
        extent=t+d+c+g
        box(b,'add',-wb/2+extent/2,0,zc-rh/2,extent,rw,rh,'Collare femmina')
        box(b,'cut',-wb/2+(d+g)/2,0,zc-socket_h/2,d+g+EPS,socket_w,socket_h,'Scasso ricevente')
        box(b,'cut',-wb/2+extent/2,0,zc-z/2,extent+2*EPS,w,z,'Passaggio femmina')
        # Vertical locking screw accessible from open box B; pilot ends before the passage.
        if s.locking=='screw':
            if d<5 or c<2:raise ValueError('Fissaggio: innesto >=5 mm, collare >=2 mm')
            x=d/2;top=zc+outer_h/2
            cyl(a,'cut',wa/2+x,0,top-min(1.5,c-.6),1.8,min(1.5,c-.6)+EPS,'Foro pilota vite di arresto')
            cyl(b,'cut',-wb/2+x-g,0,zc+socket_h/2-EPS,2.4,c+2*EPS,'Foro passante vite arresto')
        parts=[cls.part('Scatola A · portale maschio','male',wa,l,h,a,(-wa/2,0,0),ra),cls.part('Scatola B · sede femmina','female',wb,l,h,b,(wb/2+g,0,0),rb)]
        sa,sb=map(cls.shape,parts)
        for i in range(9):cls.free(sa,sb.translate((d*i/8,0,0)),'innesto portale campionato')
        if s.layout=='exploded':parts[1]['position'][0]+=d+8
        elif s.layout=='print':cls.print_layout(parts)
        return parts,[f'Passaggio nominale {w:g} × {z:g} mm; innesto effettivo {d-g:.2f} mm. 9 pose campionate lungo X.', 'Scatole aperte superiormente; collare femmina occupa volume interno. Verificare che non interferisca con PCB e cablaggi.', 'Vite di arresto opzionale, inserita dall’interno di B; ferramenta non inclusa. Nessuna garanzia di tenuta, resistenza o impermeabilità.']

    @classmethod
    def fastener_features(cls,shape,s,tag,top=None):
        """Append local top features; verify complete cutter envelope and backing."""
        import cadquery as cq
        fs=[];top=shape.BoundingBox().zmax if top is None else top
        x,y=s.x,s.y;d=s.diameter+2*s.clearance;length=s.length+2*s.clearance;dep=s.depth+s.clearance;back=s.backing
        def disk(diameter,z,h):return J.cylinder(x,y,z,diameter,h)
        def rect(w,l,z,h):return cq.Workplane('XY',origin=(x,y,z)).rect(w,l).extrude(h).val()
        if s.boss_height:
            if s.boss_diameter<max(d,length if s.style=='magnet_rect' else d)+2*back:raise ValueError('Colonnina troppo stretta per la sede')
            J.require_material(shape,disk(s.boss_diameter,top-.2,.2),'Appoggio colonnina')
            cls.cyl(fs,'add',x,y,top-EPS,s.boss_diameter,s.boss_height+EPS,'Colonnina fissaggio');top+=s.boss_height
            from ..domain.parametric import CylinderFeature
            shape=TimelineKernel.apply(shape,CylinderFeature.model_validate(fs[-1]))
        if s.style=='magnet_rect':
            J.require_material(shape,rect(d+2*back,length+2*back,top-dep-back,dep+back),'Sede e fondo magnete')
            cls.box(fs,'cut',x,y,top-dep,d,length,dep+EPS,'Sede magnete rettangolare')
        elif s.style in ('counterbore','nut_trap','countersink'):
            if s.bore>=d:raise ValueError('Foro passante maggiore della sede')
            J.require_material(shape,disk((d/math.cos(math.pi/6) if s.style=='nut_trap' else d)+2*back,top-dep-back,dep+back),'Materiale attorno alla sede')
            bottom=shape.BoundingBox().zmin
            J.require_material(shape,disk(s.bore+2*back,bottom,top-bottom),'Materiale attorno al foro passante')
            if s.style=='nut_trap':
                radius=d/(2*math.cos(math.pi/6));pts=[(x+radius*math.cos(math.pi/6+i*math.pi/3),y+radius*math.sin(math.pi/6+i*math.pi/3)) for i in range(6)]
                fs.append(dict(kind='prism_cut',plane='xy',points=pts,z=top-dep,height=dep+EPS,label='Tasca esagonale dado (quota tra facce)'))
            elif s.style=='countersink':
                # Depth and diameters determine the included angle; extend the cone linearly beyond the face.
                slope=(d-s.bore)/(2*dep)
                fs.append(dict(kind='loft_cut',ruled=True,sections=[dict(plane=dict(origin=(x,y,top-dep)),profile=M.circle(s.bore/2)),dict(plane=dict(origin=(x,y,top+EPS)),profile=M.circle(d/2+slope*EPS))],label='Svasatura conica'))
            else:cls.cyl(fs,'cut',x,y,top-dep,d,dep+EPS,'Lamatura testa vite')
            cls.cyl(fs,'cut',x,y,bottom-EPS,s.bore,top-dep-bottom+2*EPS,'Foro passante')
        else:
            J.require_material(shape,disk(d+2*back,top-dep-back,dep+back),'Sede, pareti e fondo')
            cls.cyl(fs,'cut',x,y,top-dep,d,dep+EPS,{'magnet_round':'Sede magnete cilindrico','pilot':'Foro pilota','heat_insert':'Sede inserto termico'}[s.style])
        for i,v in enumerate(fs):
            if not v.get('id'):v['id']=f'{tag}-{i}'
        return fs

    @classmethod
    def fastener(cls,body,s,tag):
        o=J.prepare(body)
        o['timeline']['features'].extend(cls.fastener_features(TimelineKernel.build(o['timeline']),s,tag))
        TimelineKernel.build(o['timeline'])
        return o

    @classmethod
    def mount_hatch(cls,body,s,tag):
        """Apply frame features to an existing flat plate without changing its identity."""
        import cadquery as cq
        o=J.prepare(body);shape=TimelineKernel.build(o['timeline']);bb=shape.BoundingBox()
        if abs(bb.zlen-s.frame_thickness)>1e-5:raise ValueError('Lo spessore del telaio deve coincidere con quello della piastra piana')
        if s.layout=='print':raise ValueError('Per montaggio diretto seleziona posa chiusa o aperta')
        parts,notes=cls.hatch(s);frame=parts[0];profile=frame['timeline']['profile'];x,y=s.x,s.y;z=bb.zmin
        tool=cq.Workplane('XY',origin=(x,y,z)).rect(profile['width'],profile['length']).extrude(s.frame_thickness).val()
        J.require_material(shape,tool,'Area sportellino sulla piastra')
        for i,v in enumerate(frame['timeline']['features']):
            v={**v,'id':f'{tag}-{i}','x':v['x']+x,'y':v['y']+y,'z':v['z']+z};o['timeline']['features'].append(v)
        world=[o['position'][0]+x,o['position'][1]+y,o['position'][2]+z]
        for p in parts[1:]:
            for k in ('position',):p[k]=[a+b for a,b in zip(p[k],world)]
            p['assembly_pose']['position']=[a+b for a,b in zip(p['assembly_pose']['position'],world)]
        fixed=transform(TimelineKernel.build(o['timeline']),o)
        for p in parts[1:]:cls.free(fixed,cls.shape(p),'sportello montato')
        return o,parts[1:],notes+['Apertura, guide e sedi applicate alla piastra originale; corpo, sportello e fermo esportabili separatamente.']

    @classmethod
    def couple_boxes(cls,first,second,s,tag):
        """Apply portal to two autonomous open rectangular shells; align B to A."""
        import cadquery as cq
        if s.layout!='assembly':raise ValueError('Accoppiamento diretto: usa la posa innestata')
        if s.corner_radius_a or s.corner_radius_b or s.inner_corner_radius_a!=-1 or s.inner_corner_radius_b!=-1:raise ValueError('I raggi delle scatole esistenti si modificano nella ricetta originale, non durante l’accoppiamento')
        if first['id']==second['id']:raise ValueError('Seleziona due scatole distinte')
        bodies=[J.prepare(first),J.prepare(second)]
        if any(o.get('mechanical_group') or o.get('joint_recipes') for o in bodies):raise ValueError('Usa scatole autonome senza gruppi o giunzioni preesistenti')
        parts,notes=cls.portal(s)
        for i,(o,p,width) in enumerate(zip(bodies,parts,(s.width_a,s.width_b))):
            shape=TimelineKernel.build(o['timeline']);bb=shape.BoundingBox()
            if any(abs(a-b)>1e-5 for a,b in zip((bb.xmin,bb.xmax,bb.ymin,bb.ymax,bb.zmin,bb.zmax),(-width/2,width/2,-s.length/2,s.length/2,0,s.height))):
                raise ValueError('Quote esterne o origine locale non corrispondenti alla scatola')
            # Require the open interior behind the intended passage (not a solid block).
            sign=1 if i==0 else -1;zc=s.height/2
            x=sign*(width/2-s.wall-1)
            passage=cq.Workplane('XY',origin=(x,0,zc-s.opening_height/2)).rect(1,s.opening_width).extrude(s.opening_height).val()
            if shape.intersect(passage).Volume()>1e-5:raise ValueError('Cavità interna ostruita dietro il portale')
            # Wall ring must already exist around the opening; existing matching port is allowed.
            ow=s.opening_width+2*s.collar;oh=s.opening_height+2*s.collar
            x=sign*(width/2-s.wall/2)
            ring=cq.Workplane('XY',origin=(x,0,zc-oh/2)).rect(s.wall,ow).extrude(oh).val()
            hole=cq.Workplane('XY',origin=(x,0,zc-s.opening_height/2)).rect(s.wall+EPS,s.opening_width).extrude(s.opening_height).val()
            J.require_material(shape,ring.cut(hole),'Parete attorno al portale')
            for j,f in enumerate(p['timeline']['features'][1:]):
                o['timeline']['features'].append({**f,'id':f'{tag}-{i}-{j}'})
            TimelineKernel.build(o['timeline'])
        a,b=bodies;b['position']=[a['position'][0]+(s.width_a+s.width_b)/2+s.clearance,a['position'][1],a['position'][2]]
        sa,sb=[transform(TimelineKernel.build(o['timeline']),o) for o in bodies]
        for i in range(9):cls.free(sa,sb.translate((s.overlap_depth*i/8,0,0)),'innesto scatole esistenti')
        # Verify the full bore through both assembled wall interfaces, extending slightly inside each cavity.
        start=a['position'][0]+s.width_a/2-s.wall-.5;end=b['position'][0]-s.width_b/2+s.wall+s.overlap_depth+s.collar+s.clearance+.5
        path=cq.Workplane('XY',origin=((start+end)/2,a['position'][1],a['position'][2]+s.height/2-s.opening_height/2)).rect(end-start,s.opening_width).extrude(s.opening_height).val()
        if sa.intersect(path).Volume()+sb.intersect(path).Volume()>1e-5:raise ValueError('Passaggio finale ostruito')
        return bodies,notes+['Scatola A conservata; B allineata automaticamente lungo +X. ID e lavorazioni preesistenti conservati.']
