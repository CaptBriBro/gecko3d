"""Rectangular enclosure kits: printable parts and explicit nominal assembly poses.
No elastic, fatigue, or print process model. Units mm, local Z up.
"""
from math import pi, hypot, isfinite
from uuid import uuid4
import cadquery as cq
from .mechanisms import MechanismKernel as M
from .parametric import TimelineKernel
from .geometry import transform
from .rounded_box import RoundedBox as R
from .lid_stack import LidStack
from .access import AccessKernel as A
from .joints import JointKernel as J

class ClosureKernel:
    @staticmethod
    def flange_positions(s):
        """Local XY centres, origin at the shell centre. Minimum solid web 0.8 mm."""
        w,l=s.width,s.length; W=w+2*s.flange_x; L=l+2*s.flange_y
        r=s.flange_hole_diameter/2; web=.8; edge=s.flange_edge_distance; corner=s.flange_corner_distance
        if s.flange_thickness>s.height-s.floor:raise ValueError('Flangia: spessore oltre la parete utile')
        if s.flange_holes is not None:points=list(s.flange_holes)
        else:
            def distribute(n,span):
                if n==0:return []
                if n==1:return [0.]
                if 2*corner>=span:raise ValueError('Flangia: distanza angoli eccessiva')
                return [-span/2+corner+i*(span-2*corner)/(n-1) for i in range(n)]
            points=[(x,-L/2+edge) for x in distribute(s.flange_front_count,W)]
            points += [(x,L/2-edge) for x in distribute(s.flange_back_count,W)]
            points += [(-W/2+edge,y) for y in distribute(s.flange_left_count,L)]
            points += [(W/2-edge,y) for y in distribute(s.flange_right_count,L)]
        for i,(x,y) in enumerate(points):
            if not all(map(isfinite,(x,y))) or abs(x)+r+web>W/2+1e-8 or abs(y)+r+web>L/2+1e-8:
                raise ValueError('Flangia: foro troppo vicino al bordo esterno')
            # Exact distance from the rectangular shell envelope; no hole may cut its wall.
            if hypot(max(abs(x)-w/2,0),max(abs(y)-l/2,0))<r+web-1e-8:
                raise ValueError('Flangia: foro troppo vicino alla parete della scatola')
            if any(hypot(x-a,y-b)<2*r+web-1e-8 for a,b in points[:i]):
                raise ValueError('Flangia: fori sovrapposti o troppo vicini')
        return points

    @classmethod
    def generate(cls,s):
        w,l,h,t,f,d,g=s.width,s.length,s.height,s.wall,s.floor,s.lid,s.clearance
        body=[];lid=[];notes=[]
        def box(fs,op,x,y,z,width,length,height,label):
            fs.append(dict(kind='box_'+op,x=x,y=y,z=z,width=width,length=length,height=height,label=label))
        def cyl(fs,op,x,y,z,diameter,length,label):
            fs.append(dict(kind='cylinder_'+op,axis='x',x=x,y=y,z=z,diameter=diameter,height=length,label=label))
        ro,ri=R.radii(w,l,t,s.corner_radius,s.inner_corner_radius)
        R.feature(body,'cut',f,w-2*t,l-2*t,h-f+.05,ri,'Cavità')
        lr=ro
        lw,ll,lz=w,l,h
        pin=None;panel=None
        lid_profile=None
        rail_reserved=[];stack=None
        if s.side_rails and s.style not in ('recess_adjustable','panel_frame'):
            raise ValueError('Guide universali: usa coperchio incassato regolabile o cornice')
        if s.style=='flange':
            points=cls.flange_positions(s)
            lw,ll=w+2*s.flange_x,l+2*s.flange_y
            # Add the full plate, then remove the cavity again: ring fused to the shell.
            R.feature(body,'add',h-s.flange_thickness,lw,ll,s.flange_thickness,ro,'Flangia perimetrale')
            R.feature(body,'cut',h-s.flange_thickness,w-2*t,l-2*t,s.flange_thickness+.05,ri,'Riapertura cavità flangia')
            for i,(x,y) in enumerate(points):
                if not R.contains(lw,ll,ro,x,y,s.flange_hole_diameter/2+.8):raise ValueError('Foro flangia troppo vicino all’angolo arrotondato')
                for fs,z,depth in ((body,h-s.flange_thickness,s.flange_thickness),(lid,0,d)):
                    fs.append(dict(kind='cylinder_cut',axis='z',x=x,y=y,z=z-.05,diameter=s.flange_hole_diameter,height=depth+.1,label=f'Foro vite {i+1}'))
            notes.append(f'Flangia superiore e coperchio con {len(points)} fori passanti allineati; usare viti e dadi separati. Nessuna filettatura o tenuta modellata; svasature opzionali.')
        elif s.style in ('recess_adjustable','panel_frame'):
            stack=LidStack(s,ro,s.style=='panel_frame')
            stack.support(body);stack.pocket(body)
            lid_profile=stack.lid_profile;lz=stack.z
            lw,ll,lr=stack.dimensions(stack.lid_inset)
            if stack.framed:
                if s.frame_pilot_diameter>=s.frame_screw_diameter:raise ValueError('Pilota cornice troppo grande')
                raw=TimelineKernel.build(dict(profile=R.profile(w,l,ro),height=h,features=body))
                # Automatic screws along long sides, outside the panel pocket.
                y=l/2-(stack.lid_inset+s.panel_inset-stack.pg)/2
                n=s.frame_screw_count
                if s.frame_holes is not None:points=s.frame_holes
                else:
                    if n>1 and 2*s.frame_screw_edge>=w:raise ValueError('Distanza viti cornice incompatibile')
                    xs=[0] if n==1 else [-w/2+s.frame_screw_edge+i*(w-2*s.frame_screw_edge)/(n-1) for i in range(n)]
                    points=[(x,sign*y) for sign in (-1,1) for x in xs]
                if any(not all(isfinite(q) for q in p) for p in points):raise ValueError('Coordinate viti non finite')
                for i,(x,yy) in enumerate(points):
                    stack.screw(x,yy,s.frame_screw_diameter)
                    if any(hypot(x-a,yy-b)<s.frame_screw_diameter+.8 for a,b in points[:i]):raise ValueError('Viti cornice troppo vicine')
                    dep=s.frame_pilot_depth
                    if lz-dep-.6<f:raise ValueError('Pilota cornice troppo profondo')
                    J.require_material(raw,J.cylinder(x,yy,lz-dep-.6,s.frame_pilot_diameter+1.6,dep+.6),'Appoggio pilota cornice')
                    rail_reserved.append(J.cylinder(x,yy,lz-dep-.6,s.frame_screw_diameter+2,dep+d+.6))
                    A.cyl(body,'cut',x,yy,lz-dep,s.frame_pilot_diameter,dep+.02,'Pilota vite cornice')
                    A.cyl(lid,'cut',x,yy,-.02,s.frame_screw_diameter,d+.04,'Foro vite cornice')
                stack.frame(lid);panel=stack.panel()
            notes.append('Battuta superiore parametrica, inserimento dall’alto. Cornice aperta e pannello separato se selezionati; nessuna prova di tenuta o forza di serraggio.')
        elif s.style=='recess':
            # Top ledge machined in the wall; lid sits below the outer edge.
            rim=t/2
            if t/2-g<.5 or h-f-d-g<1:raise ValueError('Battuta insufficiente: aumenta parete o altezza')
            lw,ll=w-2*rim-2*g,l-2*rim-2*g;lz=h-d-g
            rr=max(0,ro-rim);lr=max(0,rr-g)
            R.feature(body,'cut',lz,w-2*rim,l-2*rim,d+g+.05,rr,'Scasso per coperchio a filo')
            # Finger access in front edge, retaining most of the ledge.
            box(body,'cut',0,-l/2+rim/2,h-d-g,min(12,w/3),rim+.1,d+g+.05,'Scasso presa dita')
            notes.append('Coperchio a battuta incassata, estraibile in Z; nessuna ritenzione positiva.')
        elif s.style=='slide':
            rim=t/2
            if t-rim-g<.5:raise ValueError('Appoggio insufficiente: aumenta la parete o riduci il gioco')
            lw=w-2*(rim+g);ll=l-rim-g;lz=h
            lr=ro
            # Keep straight guide spans away from the rounded corners.
            if ro and min(w-2*ro,l-2*ro)<4:raise ValueError('Raccordo e guide: tratto rettilineo insufficiente')
            guide_length=l-2*ro
            # Open at front (-Y), stop at rear (+Y).
            for sign in (-1,1):
                box(body,'add',sign*(w/2-rim/2),0,h-.05,rim,guide_length,d+g+rim+.05,'Spalla guida')
                cap=rim+max(1.2,g+.8)
                box(body,'add',sign*(w/2-cap/2),0,h+d+g-.01,cap,guide_length,rim+.01,'Labbro guida scorrevole')
            box(body,'add',0,l/2-rim/2,h-.05,w-2*ro,rim,d+g+.05,'Arresto posteriore')
            notes.append('Coperchio inserito dal fronte lungo +Y; guide aperte e arresto posteriore. Nessun fermo anti-sfilamento.')
        elif s.style=='snap':
            B=s.beam_length;b=s.beam_thickness;bw=s.beam_width;k=s.hook_depth
            if h-f-B<1 or t-k-g<.7 or bw+4>l or B<4*b:raise ValueError('Snap: aumentare altezza/parete/lunghezza braccio o ridurre gancio')
            if ro and bw/2>l/2-ro:raise ValueError('Raccordo troppo vicino alle linguette')
            kh=max(1.6,2*k);z0=-B
            for sign in (-1,1):
                # Cantilever outside body, linked to lid by integral horizontal bridge.
                inner=w/2+g;outer=inner+b
                box(lid,'add',sign*(w/2+(g+b-.8)/2),0,0,g+b+.8,bw,d,'Ponte linguetta')
                box(lid,'add',sign*(inner+b/2),0,z0,b,bw,B+.5,'Linguetta flessibile')
                # Ramp faces the insertion direction; square shoulder retains after seating.
                pts=[(sign*(inner+.04),z0),(sign*(w/2-k),z0+kh*.65),(sign*(w/2-k),z0+kh),(sign*(inner+.04),z0+kh)]
                lid.append(dict(kind='prism_add',plane='xz',points=pts,z=bw/2,height=bw,label='Gancio a rampa'))
                box(body,'cut',sign*(w/2-(k+g-.1)/2),0,h+z0-g,k+g+.1,bw+2*g,kh+2*g,'Sede del gancio')
            notes.append('Snap-fit a due linguette esterne con rampa e spalla. Flessione richiesta durante inserimento: non simulata. Verificare materiale, orientamento layer, fatica e forza di apertura; stampare un provino prima dell’uso.')
        elif s.style=='hinge':
            r=s.pin_diameter/2+g+1.5;D=2*r; y=l/2+r+g
            span=min(w-4, max(18,w*.72));section=(span-2*g)/3
            if ro and span/2>w/2-ro:raise ValueError('Raccordo troppo vicino alla cerniera')
            if section<4 or r>h-f-1:raise ValueError('Dimensioni cerniera incompatibili')
            for i,fs in enumerate((body,lid,body)):
                x=-span/2+i*(section+g);z=h if fs is body else 0
                # The support web stops short of the axis bore, then the bore is cut through both.
                zz=z-r*.8 if fs is body else 0
                box(fs,'add',x+section/2,(l/2-.6+y)/2,zz,section,y-(l/2-.6)+.08,r*.8 if fs is body else min(d,r*.8),'Ponte cerniera')
                cyl(fs,'add',x,y,z,D,section,'Nocca cerniera')
                cyl(fs,'cut',x-.03,y,z,s.pin_diameter+2*g,section+.06,'Foro assiale')
            pin=M.body('Perno cerniera',M.circle(s.pin_diameter/2),span+2)
            pin['mechanical_role']='pin';pin['assembly_pose']={'position':[-span/2-1,y,h],'rotation':[0,pi/2,0]}
            notes.append('Cerniera a tre nocche e perno separato, asse X. Perno liscio senza fermo assiale: prevedere ritenzione o perno metallico reale.')
        if s.side_rails:
            from .nest_accessories import append_connectors
            append_connectors(s,body,ro,rail_reserved,stack,lid)
            notes.append('Guide universali condivise con modular_nest; posa fra scatole esplicita, non ancora persistente.')
        a=M.body('Scatola · corpo',R.profile(w,l,ro),h,body); b=M.body('Scatola · cornice' if panel else 'Scatola · coperchio',lid_profile or R.profile(lw,ll,lr),d,lid)
        a['mechanical_role']='body';b['mechanical_role']='lid';a['color']='#399c8b';b['color']='#729ac3'
        a['assembly_pose']={'position':[0,0,0],'rotation':[0,0,0]}
        b['assembly_pose']={'position':[0, -(l-ll)/2 if s.style=='slide' else 0,lz],'rotation':[0,0,0]}
        parts=[a,b]+([pin] if pin else [])+([panel] if panel else [])
        if pin:pin['color']='#d3ad6c'
        shapes=[transform(TimelineKernel.build(o['timeline']),{**o,**o['assembly_pose']}) for o in parts]
        if any(x.intersect(y).Volume()>1e-5 for i,x in enumerate(shapes) for y in shapes[i+1:]):raise ValueError('Interferenza nella posa nominale della chiusura')
        # Sample only rigid paths, not elastic insertion of snaps.
        if s.style=='slide':
            for dist in (l, .75*l,.5*l,.25*l,0):
                if shapes[0].intersect(shapes[1].translate((0,-dist,0))).Volume()>1e-5:raise ValueError('Interferenza nel percorso campionato di inserimento')
        if s.style=='hinge':
            for angle in (0,-15,-30,-45,-60,-75,-90):
                moved=shapes[1].rotate((0,y,h),(1,y,h),angle)
                if shapes[0].intersect(moved).Volume()>1e-5 or shapes[2].intersect(moved).Volume()>1e-5:raise ValueError('Interferenza nel percorso campionato della cerniera')
            notes.append('Verifica geometrica campionata da 0 a 90°, ogni 15°; non è una simulazione continua.')
        for i,o in enumerate(parts):
            if s.layout=='assembly':o.update(o['assembly_pose'])
            elif s.layout=='exploded':
                o.update(o['assembly_pose']);o['position']=list(o['position']);o['position'][2]+=i*16
            else:
                # Put largest flat lid face on build plate for snap; other lids remain Z up.
                o['rotation']=[pi,0,0] if i==1 and s.style=='snap' else [0,0,0]
                shape=transform(TimelineKernel.build(o['timeline']),{**o,'position':[0,0,0]});bb=shape.BoundingBox()
                o['position']=[i*(max(w,lw)+15),0,-bb.zmin]
        if s.vertical_ports:
            from .xyz_ports import append_ports
            append_ports(s,parts)
        if s.lid_countersink_diameter:
            from .integrated_seals import countersink_existing
            countersink_existing(b,s.lid_countersink_diameter,s.lid_countersink_depth,('Foro vite ',))
            notes.append('Svasature coniche coordinate con i fori vite del coperchio.')
        if s.seal_width:
            from .integrated_seals import append_seal
            append_seal(s,parts,ro)
            notes.append('Gola e guarnizione separata a filo; tenuta e compressione non validate.')
        if s.side_cartridges:
            from .recipe_cartridge import append_cartridges
            append_cartridges(s,parts)
        return parts,notes+['Solidi separati, validi nella posa nominale. Tolleranze geometriche, non certificazione di stampabilità, resistenza o tenuta.']
