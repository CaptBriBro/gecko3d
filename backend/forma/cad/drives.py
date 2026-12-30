"""Parametric transmission geometry. No load or tooth contact solver."""
import math
from .shaft import ShaftKernel
from .mechanisms import MechanismKernel as M
from .parametric import TimelineKernel
from .geometry import solid
from ..domain.mechanical import GearSettings

class DriveKernel:
    @staticmethod
    def gear(s,z,position=(0,0,0),twist=0,scale=1):
        pts,root=M.involute(z,s.module,s.pressure_angle,s.backlash)
        if ShaftKernel.radius(s.bore_shape,s.bore,s.bore_clearance,s.bore_key_width,s.bore_key_depth)>=root*min(scale,1)-.8:raise ValueError('Foro albero troppo grande')
        o=M.body(f'Ruota Z{z}',M.poly(pts),s.thickness,[ShaftKernel.feature(s)],position)
        if twist or scale!=1:
            o['timeline']['twist_degrees']=twist;o['timeline']['top_scale']=scale
            TimelineKernel.build(o['timeline'])
        return o
    @staticmethod
    def tag(o,role,color):
        o['mechanical_role']=role;o['color']=color;return o
    @classmethod
    def generate(cls,s):
        tag=cls.tag; m=s.module
        if s.style in ('helical','bevel'):
            # Transverse module, signed helix angle at pitch radius; tapered profile is a bevel approximation.
            twist=math.degrees(s.thickness*math.tan(math.radians(s.helix_angle))/(m*s.teeth/2)) if s.style=='helical' else 0
            a=cls.gear(s,s.teeth,twist=twist,scale=s.top_scale if s.style=='bevel' else 1)
            rows=[tag(a,s.style,'#5cae9a')]
        elif s.style=='rack_pinion':
            rack=M.gear(GearSettings(style='rack',teeth=s.driven_teeth,module=s.module,pressure_angle=s.pressure_angle,thickness=s.thickness,backlash=s.backlash,bore=s.bore))[0]
            gear=cls.gear(s,s.teeth,(0,m*s.teeth/2,0));gear['rotation'][2]=-math.pi/2+(math.pi/s.teeth if s.driven_teeth%2 else 0)
            angle=math.radians(s.drive_angle);travel=angle*m*s.teeth/2
            if abs(travel)>m*math.pi*(s.driven_teeth/2-2):raise ValueError('Corsa fuori dalla zona dentata della cremagliera')
            rack['position'][0]+=travel;gear['rotation'][2]+=angle
            rows=[tag(rack,'rack','#729fc4'),tag(gear,'pinion','#5cae9a')]
        elif s.style=='planetary':
            zs,zp=s.teeth,s.planet_teeth;zr=zs+2*zp
            if zr>56 or (zs+zr)%3:raise ValueError('Per tre satelliti equidistanti: Zr=Zs+2Zp ≤ 56 e (Zs+Zr) multiplo di 3')
            r= m*zr/2;rb=r*math.cos(math.radians(s.pressure_angle));root=r-m;tip=r+1.25*m
            # Polygonal involute-space approximation for the internal ring (cavity boundary).
            def inv(rad):t=math.sqrt(max(0,(rad/rb)**2-1));return t-math.atan(t)
            def flank(rad):return math.pi/(2*zr)+s.backlash/(2*r)+inv(r)-inv(rad)
            radii=[max(rb,root)+(tip-max(rb,root))*k/4 for k in range(5)]
            pts=[]
            for i in range(zr):
                a=2*math.pi*i/zr;f=flank(radii[0]);pts.append(M.polar(root,a-math.pi/zr))
                if root<radii[0]-1e-8:pts.append(M.polar(root,a-f))
                pts.extend(M.polar(v,a-flank(v)) for v in radii)
                pts.extend(M.polar(v,a+flank(v)) for v in reversed(radii))
                if root<radii[0]-1e-8:pts.append(M.polar(root,a+f))
            ring=M.body(f'Corona interna Z{zr}',M.circle(tip+2*m),s.thickness,[dict(kind='polygon_cut',points=pts)])
            ring['rotation'][2]=math.pi/zr if zp%2==0 else 0
            sun=cls.gear(s,zs);rows=[tag(sun,'sun','#5cae9a'),tag(ring,'ring','#729fc4')]
            for i in range(3):
                a=i*2*math.pi/3; x,y=M.polar(m*(zs+zp)/2,a)
                p=cls.gear(s.model_copy(update={"bore_shape":"round","bore_clearance":0}),zp,(x,y,0));p['rotation'][2]=a+math.pi-math.pi/zp+zs*a/zp
                rows.append(tag(p,'planet','#c6a06b'))
            pin_d=s.bore-2*s.clearance
            if pin_d<.8:raise ValueError('Perni portasatelliti troppo sottili')
            features=[M.hole(s.bore)]
            for i in range(3):
                x,y=M.polar(m*(zs+zp)/2,i*2*math.pi/3)
                features.append(dict(kind='cylinder_add',x=x,y=y,z=1.99,diameter=pin_d,height=s.thickness+.76))
            carrier=M.body('Portasatelliti con perni',M.circle(r-2*m),2,features,(0,0,-3))
            rows.append(tag(carrier,'carrier','#9c8ac4'))
        elif s.style in ('pulley_pair','timing_pulley'):
            timing=s.style=='timing_pulley'
            r1,r2=((s.timing_pitch*s.teeth/(2*math.pi),s.timing_pitch*s.driven_teeth/(2*math.pi)) if timing else (m*s.teeth/2,m*s.driven_teeth/2))
            if timing and s.timing_depth>=s.timing_pitch*.48:raise ValueError('Profondità dente eccessiva per il passo')
            if s.center_distance<=r1+r2+4:raise ValueError('Interasse pulegge insufficiente')
            if ShaftKernel.radius(s.bore_shape,s.bore,s.bore_clearance,s.bore_key_width,s.bore_key_depth)>=min(r1,r2)-(s.timing_depth if timing else 0)-1.5:raise ValueError('Foro troppo grande')
            def pulley(r,x,z):
                from .timing import TimingKernel
                profile=M.poly(TimingKernel.profile(z,r,s.timing_depth)) if timing else M.circle(r)
                return M.body(f'Puleggia dentata Z{z}' if timing else 'Puleggia liscia',profile,s.thickness,[dict(kind='cylinder_add',x=0,y=0,z=0,diameter=2*(r+1.5),height=1),dict(kind='cylinder_add',x=0,y=0,z=s.thickness-1,diameter=2*(r+1.5),height=1),ShaftKernel.feature(s)],(x,0,0))
            a,b=pulley(r1,0,s.teeth),pulley(r2,s.center_distance,s.driven_teeth)
            # Exact tangent directions for an open belt; polygonal arcs. Inner surface at running radii + clearance.
            def hull(delta):
                u=math.acos((r1-r2)/s.center_distance)
                p=[((r1+delta)*math.cos(u+(2*math.pi-2*u)*i/48),(r1+delta)*math.sin(u+(2*math.pi-2*u)*i/48)) for i in range(49)]
                p += [(s.center_distance+(r2+delta)*math.cos(-u+2*u*i/48),(r2+delta)*math.sin(-u+2*u*i/48)) for i in range(49)]
                return p
            # Polygon chords are slightly inside nominal circles; offset avoids contact penetration.
            belt=M.body('Inviluppo cinghia dentata (riferimento)' if timing else 'Cinghia liscia (riferimento flessibile)',M.poly(hull(s.clearance+s.belt_thickness)),s.thickness-2,[dict(kind='polygon_cut',points=hull(s.clearance))],(0,0,1))
            belt['manufacturing_reference']=True
            rows=[tag(a,'driver','#5cae9a'),tag(b,'driven','#729fc4'),tag(belt,'belt','#c6a06b')]
        elif s.style=='linear_actuator':
            # Generic housing + sliding rod + foot, intentionally no internal screw or motor.
            r=s.bore/2;R=r+s.clearance+2
            housing=M.body('Corpo attuatore',M.circle(R),s.stroke+6,[dict(kind='cylinder_cut',x=0,y=0,z=3,diameter=2*(r+s.clearance),height=s.stroke+4)])
            rod=M.body('Stelo scorrevole',M.circle(r),s.stroke+8,position=(0,0,3+s.travel))
            rows=[tag(housing,'housing','#729fc4'),tag(rod,'rod','#c6a06b')]
        elif s.style=='shaft_adapter':
            from ..domain.parametric import ShaftBore
            # Two independent blind sockets, with central web and optional radial screw pilots.
            f=dict(kind='shaft_bore',shape=s.bore_shape,diameter=s.bore,flat_depth=s.bore_flat_depth,clearance=s.bore_clearance,angle=s.bore_angle,key_width=s.bore_key_width,key_depth=s.bore_key_depth,spline_count=s.bore_spline_count,blind_depth=s.socket_depth,side='bottom')
            g={**f,'shape':s.secondary_shape,'diameter':s.secondary_bore,'flat_depth':s.secondary_flat_depth,'side':'top'}
            h=2*s.socket_depth+s.thickness;R=s.width/2
            for spec in (f,g):
                ShaftBore.model_validate(spec)
                if ShaftKernel.radius(spec['shape'],spec['diameter'],spec['clearance'],spec['key_width'],spec['key_depth'])+1.5>R:raise ValueError('Parete adattatore insufficiente')
            features=[f,g]
            if s.set_screw_diameter:
                if s.set_screw_diameter+2>s.socket_depth:raise ValueError('Foro grano troppo largo per la sede')
                for z in (s.socket_depth/2,h-s.socket_depth/2):features.append(dict(kind='cylinder_cut',axis='x',x=0,y=0,z=z,diameter=s.set_screw_diameter,height=R+.1))
            a=M.body('Adattatore due alberi',M.circle(R),h,features)
            rows=[tag(a,'adapter','#5cae9a')]
        elif s.style=='lead_screw':
            p=s.thread_pitch; r=s.bore/2; h=s.stroke+s.thickness+3*p
            if s.width/2<r+s.thread_depth+2*s.clearance+1.5:raise ValueError('Parete dado insufficiente')
            common=dict(diameter=s.bore,pitch=p,thread_depth=s.thread_depth,thread_profile=s.thread_profile)
            screw=M.body('Vite a passo singolo',M.circle(r),h,[dict(kind='thread_add',**common,clearance=0)])
            screw['rotation'][2]=-2*math.pi*s.travel/p
            nut=M.body('Madrevite',M.circle(s.width/2),s.thickness,[dict(kind='thread_cut',**common,clearance=s.clearance)],(0,0,2*p+s.travel))
            rows=[tag(screw,'screw','#c6a06b'),tag(nut,'nut','#729fc4')]
        elif s.style=='toothed_belt':
            from .timing import TimingKernel
            outer,inner,center=TimingKernel.toothed_loop(s.belt_teeth,s.teeth,s.timing_pitch,s.timing_depth,s.belt_thickness)
            belt=M.body('Cinghia dentata generica',M.poly(outer),s.thickness,[dict(kind='polygon_cut',points=inner)])
            rows=[tag(belt,'toothed_belt','#c6a06b')]
        elif s.style=='worm_pair':
            # A single-start worm and non-conjugate wheel at a deliberate gap.
            # This is a geometry/layout prototype, NOT a working worm mesh.
            p=math.pi*m;r=s.bore/2;h=6*p
            if r<1.5 or s.thread_depth>=p*.4:raise ValueError('Vite senza fine: nucleo o profondità non compatibili')
            worm=M.body('Vite senza fine (prototipo)',M.circle(r),h,[dict(kind='thread_add',diameter=s.bore,pitch=p,thread_depth=s.thread_depth,thread_profile='trapezoid',clearance=0)])
            wheel=cls.gear(s,s.driven_teeth)
            worm['rotation'][1]=math.pi/2
            worm['position']=[-h/2,m*(s.driven_teeth/2+1)+r+s.thread_depth+s.clearance,s.thickness/2]
            rows=[tag(worm,'worm','#c6a06b'),tag(wheel,'worm_wheel_prototype','#729fc4')]
        elif s.style in ('clamp_hub','bearing_mount'):
            from .mounting import MountingKernel
            rows=MountingKernel.generate(s)
        elif s.style=='motor_kit':
            # Generic dimensioned motor envelope and shaft, mount built from existing generator.
            a=M.mount(s)[0]
            motor=M.body('Ingombro motore (riferimento)',M.rect(s.width,s.length),s.motor_depth,position=(0,0,-s.motor_depth))
            shaft=M.body('Albero motore (riferimento)',M.circle(s.bore/2),s.thickness+10,position=(0,0,0))
            motor['manufacturing_reference']=shaft['manufacturing_reference']=True
            rows=[tag(a,'mount','#5cae9a'),tag(motor,'motor_reference','#729fc4'),tag(shaft,'shaft_reference','#c6a06b')]
        else:raise ValueError('Trasmissione non supportata')
        # Every piece remains separate; nominal interference check, not motion validation.
        shapes=[solid(o,{}, {}) for o in rows]
        for i,a in enumerate(shapes):
            for b in shapes[i+1:]:
                if a.intersect(b).Volume()>1e-5:raise ValueError('Compenetrazione nella posa nominale: modifica quote o gioco')
        if s.style=='lead_screw':
            from .thread import ThreadKernel
            if ThreadKernel.pose_witnesses(*shapes,s.bore,s.thread_pitch,s.thread_depth,s.travel,s.thickness):raise ValueError('Interferenza locale rilevata nei campioni di filetto')
        for o in rows:o['assembly_pose']={'position':list(o['position']),'rotation':list(o['rotation'])}
        if s.layout=='print':
            x=0
            for o,sh in zip(rows,shapes):
                bb=sh.BoundingBox();o['position']=[o['position'][0]+x-bb.xmin,o['position'][1]-bb.ymin,o['position'][2]-bb.zmin];x+=bb.xlen+5
        return rows
    @staticmethod
    def warnings(s):
        notes=['Geometria nominale: nessuna certificazione di stampa, resistenza, carico o movimento continuo.']
        if s.style=='helical':notes+=['Elica approssimata da sezioni ruotate; modulo trasversale. Ruota singola, non coppia con ingranamento validato.']
        elif s.style=='bevel':notes+=['Profilo dentato rastremato: prototipo di ruota conica, non dentatura conica coniugata.']
        elif s.style=='rack_pinion':notes+=[f'Corsa teorica per giro: {math.pi*s.module*s.teeth:.3f} mm. Posa parametrica a angolo imposto, non accoppiamento cinematico permanente.']
        elif s.style=='planetary':notes+=[f'Rapporto ideale con corona fissa e portasatelliti in uscita: {1+(s.teeth+2*s.planet_teeth)/s.teeth:.3f}:1. Profilo albero personalizzato sul solo solare, satelliti e portasatelliti circolari. Corona interna approssimata; portasatelliti con perni integrati; nessun ingranamento dinamico, supporto corona o ritenzione assiale garantiti.']
        elif s.style=='timing_pulley':
            from .timing import TimingKernel
            length=TimingKernel.belt_length(s.teeth*s.timing_pitch/(2*math.pi),s.driven_teeth*s.timing_pitch/(2*math.pi),s.center_distance)
            notes+=[f'Passo nominale {s.timing_pitch:g} mm; rapporto ideale {s.teeth/s.driven_teeth:.4f}; lunghezza primitiva teorica {length:.2f} mm ({length/s.timing_pitch:.2f} passi). Profilo trapezoidale generico non GT2/HTD; cinghia rappresentata dal solo inviluppo non stampabile. Nessun accoppiamento denti o tensione validati.']
        elif s.style=='toothed_belt':notes+=['Denti reali generici su percorso a due pulegge uguali; passo sulla linea di riferimento, non dentatura GT2/HTD né accoppiamento validato. Materiale flessibile e prova fisica necessari.']
        elif s.style=='worm_pair':notes+=[f"Vite a un principio e ruota Z{s.driven_teeth}; rapporto teorico {s.driven_teeth}:1 soltanto per una coppia coniugata. Ruota cilindrica non coniugata, distanza deliberata: non trasmette moto."]
        elif s.style=='pulley_pair':notes+=[f'Rapporto ideale condotto/motore: {s.teeth/s.driven_teeth:.4f}. Cinghia liscia di riferimento, non dentata né stampabile garantita.']
        elif s.style=='shaft_adapter':notes+=['Due sedi cieche indipendenti; fori radiali non filettati per grani, ferramenta non inclusa. Verificare coppia e materiale.']
        elif s.style=='lead_screw':notes+=[f'Passo teorico {s.thread_pitch:g} mm/giro, corsa {s.travel:g} mm; filettatura {s.thread_profile} prototipo non ISO/ACME, nessuna guida antirotazione o supporto assiale inclusi. Posa geometrica con controlli campionati: booleane OCC possono mancare contatti tra filetti; nessuna garanzia di accoppiamento o montaggio.']
        elif s.style=='clamp_hub':notes+=['Mozzo con taglio radiale e foro trasversale passante per vite e dado esterni. Nessun filetto, precarico o deformazione elastica simulati. Albero nominale non incluso.']
        elif s.style=='bearing_mount':notes+=['Sede con battuta posteriore, cuscinetto nominale non stampabile. Apertura battuta = diametro interno + 2 mm: verificare diametro reale anello interno, accoppiamento, ritenzione assiale e carico. Piastra anteriore opzionale, non verificata rispetto alla reale geometria degli anelli.']
        elif s.style=='motor_kit':notes+=['Ingombro e albero generici di riferimento, non motore stampabile; verificare quote da datasheet.']
        elif s.style=='linear_actuator':notes+=['Modello di guida e stelo, non attuatore motorizzato. Ritenzione dello stelo non inclusa.']
        return notes
