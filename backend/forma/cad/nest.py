"""Reusable nest kit: timeline solids, guided gates and male/female passages."""
import cadquery as cq
from math import isfinite, isclose
from itertools import combinations
from .mechanisms import MechanismKernel as M
from .access import AccessKernel as A
from .parametric import TimelineKernel
from .rounded_box import RoundedBox as R
from .lid_stack import LidStack

EPS=.02

class NestKernel:
    @staticmethod
    def block(x,y,z,w,l,h):
        return cq.Workplane('XY').box(w,l,h,centered=(True,True,False)).translate((x,y,z)).val()

    @classmethod
    def generate(cls,s):
        w,l,h,t,f,d,g=s.width,s.length,s.height,s.wall,s.floor,s.lid,s.clearance
        p,q,c,dep=s.opening_width,s.opening_height,s.collar,s.overlap_depth
        ov,rail,gt=s.gate_overlap,s.gate_rail,s.gate_thickness
        sw=gt+2*g; gw=p+2*ov; sl=gw+2*g; blockw=sw+2*rail
        outerw,outerh=p+2*c,q+2*c; sockw,sockh=outerw+2*g,outerh+2*g
        rw,rh=sockw+2*c,sockh+2*c; extent=t+dep+c+g
        if dep<=2*g or f>=h or t*2>=min(w,l) or s.rim_thickness>=h-f:
            raise ValueError('Dimensioni di base incompatibili')
        if s.chambers>1 and s.chamber_mode=='straight' and s.chamber_passages is None and (s.passage_height>=h-f or abs(s.passage_offset)+s.passage_width/2+1>l/2-t):
            raise ValueError('Passaggio camere incompatibile')
        if s.pilot_diameter>=s.screw_diameter or s.screw_edge<s.screw_diameter/2+.8 or s.screw_edge>=w/2:
            raise ValueError('Quote viti incompatibili')
        if s.lock_screw and (s.lock_pilot>=s.lock_diameter or s.lock_depth>c-.6 or dep/2-g<s.lock_diameter/2+.5 or dep/2<s.lock_diameter/2+.5):
            raise ValueError('Fissaggio innesto incompatibile')
        if s.rim_width<s.screw_diameter+1.6 or s.rim_thickness<2:
            raise ValueError('Bordo coperchio insufficiente')
        fs=[]; lf=[]; gates=[]; boxes=[]; witnesses=[]; guide_boxes=[]; port_footprints=[]; extra_ports=s.top_enabled or s.bottom_enabled
        box=A.box;cyl=A.cyl
        ro,ri=R.radii(w,l,t,s.corner_radius,s.inner_corner_radius)
        R.feature(fs,'cut',f,w-2*t,l-2*t,h-f+EPS,ri,'Cavità')
        stack=LidStack(s,ro,s.lid_mode=='frame') if s.lid_mode!='surface' else None
        if stack:stack.support(fs)
        # Inward screw rails keep outer X faces free for adjacent modules.
        for sign in (() if s.screw_style=='boss' or stack else (-1,1)):
            yy=sign*(l/2-t-s.rim_width/2+EPS/2)
            if ro and not R.contains(w,l,ro,w/2-t+EPS,abs(yy)+s.rim_width/2+EPS):raise ValueError('Raggio esterno incompatibile con bordo viti; usa colonnine o riduci raggio')
            box(fs,'add',0,yy,h-s.rim_thickness,w-2*t+2*EPS,s.rim_width+EPS,s.rim_thickness,'Bordo interno coperchio')
        screw_points=s.lid_holes
        if screw_points is None:
            screw_points=[(0 if s.screw_count==1 else -w/2+s.screw_edge+i*(w-2*s.screw_edge)/(s.screw_count-1), sign*(l/2-t-s.rim_width/2+EPS/2)) for sign in (-1,1) for i in range(s.screw_count)]
        from math import hypot
        seats=[]
        if s.screw_style=='boss' and (s.screw_boss_diameter<s.screw_diameter+1.6 or s.screw_pilot_depth>h-f-.8):
            raise ValueError('Colonnina o profondità pilota incompatibile')
        for i,(x,yy) in enumerate(screw_points):
            if stack:stack.screw(x,yy,s.screw_diameter)
            r=s.screw_diameter/2+.8
            if not all(isfinite(v) for v in (x,yy)) or not R.contains(w,l,ro,x,yy,r):raise ValueError('Foro vite fuori dal contorno arrotondato')
            if s.screw_style=='rail' and (abs(x)+r>w/2-t or abs(yy)-r<l/2-t-s.rim_width or abs(yy)+r>l/2-t):
                raise ValueError('Foro fuori dal bordo interno del coperchio')
            if any(hypot(x-a,yy-b)<s.screw_diameter+.8 for a,b in screw_points[:i]):raise ValueError('Fori coperchio troppo vicini')
            if s.screw_style=='boss':
                br=s.screw_boss_diameter/2
                if not R.contains(w,l,ro,x,yy,br):
                    raise ValueError('Colonnina fuori dal corpo')
                if abs(x)+r>w/2 or abs(yy)+r>l/2 or (abs(x)-br>=w/2-t or abs(yy)-br>=l/2-t):
                    raise ValueError('Colonnina fuori dalla cavità')
                if any(hypot(x-a,yy-b)<2*br+.5 for a,b in screw_points[:i]):raise ValueError('Colonnine troppo vicine')
                cyl(fs,'add',x,yy,f-EPS,s.screw_boss_diameter,h-f+EPS,'Colonnina vite')
                seats.append(cq.Workplane('XY').circle(br).extrude(h-f).translate((x,yy,f)).val())
            elif s.chamber_mode not in ('grid','free','paths'):cyl(fs,'cut',x,yy,h-s.rim_thickness+.8,s.pilot_diameter,s.rim_thickness-.8+EPS,'Pilota vite')
            cyl(lf,'cut',x,yy,-EPS,s.screw_diameter,d+2*EPS,'Foro coperchio')
        # Same male sleeve / female socket topology as AccessKernel.portal,
        # but independent port offsets and gate guides on the inboard side.
        ports=[('left',-1,s.left_offset,s.left_bottom,s.left_open,s.left_enabled),('right',1,s.right_offset,s.right_bottom,s.right_open,s.right_enabled),('bottom',-1,s.bottom_offset,s.bottom_bottom,s.bottom_open,s.bottom_enabled),('top',1,s.top_offset,s.top_bottom,s.top_open,s.top_enabled)]
        port_labels={'left':'Sinistra (−X)','right':'Destra (+X)','top':'Alto (+Y)','bottom':'Basso (−Y)'}
        active_ports=[]
        for name,side,yy,bottom,opened,enabled in ports:
            if not enabled:continue
            pname=port_labels[name]
            rotated=name in ('top','bottom')
            # Local u points along the port normal axis, v along tangent. Swap
            # X/Y for Y ports (a reflection of symmetric rectangular hardware).
            span,cross=(l,w) if rotated else (w,l)
            def xy(u,v):return (v,u) if rotated else (u,v)
            def box(target,op,u,v,z,du,dv,dz,label):
                x,y=xy(u,v);A.box(target,op,x,y,z,*( (dv,du) if rotated else (du,dv) ),dz,label)
            def cyl(target,op,u,v,z,diam,dz,label):
                x,y=xy(u,v);A.cyl(target,op,x,y,z,diam,dz,label)
            def block(u,v,z,du,dv,dz):
                x,y=xy(u,v);return cls.block(x,y,z,*( (dv,du) if rotated else (du,dv) ),dz)
            h_port=rh if side==-1 else outerh
            zc=bottom+q/2;z0=bottom-ov
            min_b=max(f+.5+ov,f+h_port/2-q/2)
            max_b=h-s.rim_thickness-h_port/2-q/2
            if z0<f+.5 or zc-h_port/2<f or zc+h_port/2>h-s.rim_thickness:
                if min_b>max_b:
                    raise ValueError(f'Porta {pname}: altezza nido insufficiente per questa uscita (riduci Altezza luce o Collare, oppure aumenta Altezza).')
                raise ValueError(f'Porta {pname}: quota Z fondo ({bottom:g} mm) fuori dai limiti. Impostala tra {min_b:.1f} e {max_b:.1f} mm.')
            port_half=max(rw if side==-1 else outerw,sl+2*rail)/2+.5
            max_off=cross/2-t-(0 if rotated else s.rim_width)-port_half
            if abs(yy)>max_off:
                if max_off<0:
                    raise ValueError(f'Porta {pname}: parete troppo corta per questo ingombro (riduci Larghezza luce, Collare o Bordo viti, oppure aumenta {"Larghezza" if rotated else "Profondità"}).')
                raise ValueError(f'Porta {pname}: posizione {yy:g} mm troppo vicina al bordo. Spostala tra {-max_off:.1f} e {max_off:.1f} mm (oppure premi «Riallinea porte nei limiti»).')
            if ro:
                max_ro=cross/2-ro-port_half
                if abs(yy)>max_ro:
                    if max_ro<0:
                        raise ValueError(f'Porta {pname}: attacco incompatibile con il raggio angoli ({ro:g} mm). Riduci Raggio angoli o Larghezza luce.')
                    raise ValueError(f'Porta {pname}: troppo vicina all’angolo arrotondato. Spostala tra {-max_ro:.1f} e {max_ro:.1f} mm o riduci Raggio angoli.')
            active_ports.append((name,yy,zc-h_port/2,zc+h_port/2,port_half))
            if side==1:
                box(fs,'add',span/2+dep/2-EPS/2,yy,zc-outerh/2,dep+EPS,outerw,outerh,'Innesto maschio')
                if s.lock_screw:cyl(fs,'cut',span/2+dep/2,yy,zc+outerh/2-s.lock_depth,s.lock_pilot,s.lock_depth+EPS,'Pilota blocco innesto')
                xx=span/2-t-blockw/2+EPS
                tunnel_min=xx-blockw/2-EPS; tunnel_max=span/2+dep+EPS
            else:
                box(fs,'add',-span/2+extent/2,yy,zc-rh/2,extent,rw,rh,'Collare femmina')
                box(fs,'cut',-span/2+(dep+g)/2,yy,zc-sockh/2,dep+g+EPS,sockw,sockh,'Sede femmina')
                if s.lock_screw:cyl(fs,'cut',-span/2+dep/2-g,yy,zc+sockh/2-EPS,s.lock_diameter,c+2*EPS,'Vite blocco innesto')
                xx=-span/2+extent+blockw/2-EPS
                tunnel_min=-span/2-EPS;tunnel_max=xx+blockw/2+EPS
            # Guide anchored in the floor; gate slot stops above floor.
            box(fs,'add',xx,yy,f-EPS,blockw,sl+2*rail,h-f+EPS,'Guida porticina')
            box(fs,'cut',(tunnel_min+tunnel_max)/2,yy,bottom,tunnel_max-tunnel_min,p,q,'Passaggio porta')
            box(fs,'cut',xx,yy,z0,sw,sl,h-z0+EPS,'Cava porticina')
            box(lf,'cut',xx,yy,-EPS,sw,sl,d+2*EPS,'Fessura porticina')
            travel=q+ov+g
            gate=M.body('Porticina '+{'left':'sinistra','right':'destra','top':'superiore','bottom':'inferiore'}[name],M.rect(gw,gt) if rotated else M.rect(gt,gw),h+d-z0+s.gate_grip)
            gate.update(mechanical_role='gate_'+name,color='#d3ad6c',assembly_pose={'position':[*xy(xx,yy),z0+(travel if opened else 0)],'rotation':[0,0,0]})
            gates.append((gate,travel,z0))
            if not rotated:boxes.append((xx-blockw/2,xx+blockw/2))
            guide_boxes.append(block(xx,yy,f,blockw,sl+2*rail,h-f))
            footprint=block((tunnel_min+tunnel_max)/2,yy,f,tunnel_max-tunnel_min,max(rw if side==-1 else outerw,sl+2*rail),h-f)
            for previous in port_footprints:A.free(previous,footprint,'ingombro attacchi')
            port_footprints.append(footprint)
            for seat in seats:A.free(seat,footprint,'attacco e colonnina vite')
            if rotated and s.screw_style=='rail':
                for sx,sy in screw_points:
                    margin=s.screw_diameter/2+.8
                    seat=cls.block(sx,sy,h-s.rim_thickness,2*margin,2*margin,s.rim_thickness)
                    A.free(seat,footprint,'attacco e sede vite coperchio')
            witnesses.append(block((tunnel_min+tunnel_max)/2,yy,bottom,tunnel_max-tunnel_min,p,q))
        box=A.box;cyl=A.cyl
        chamber_witnesses=[]
        if s.free_walls is not None and s.chamber_mode!='free':raise ValueError('Pareti libere richiedono modalità free')
        if s.path_walls is not None and s.chamber_mode!='paths':raise ValueError('Pareti curve richiedono modalità paths')
        if s.chamber_mode=='paths':
            from .nest_paths import append_path_walls
            append_path_walls(s,fs,guide_boxes,chamber_witnesses,ro,ri,seats)
            if s.screw_style=='rail':
                for x,yy in screw_points:
                    cyl(fs,'cut',x,yy,h-s.rim_thickness+.8,s.pilot_diameter,s.rim_thickness-.8+EPS,'Pilota vite')
        elif s.chamber_mode=='grid':
            cls.grid(s,fs,guide_boxes,chamber_witnesses)
            # Partitions may meet a screw rail: recut its pilot after adding them.
            if s.screw_style=='rail':
                for x,yy in screw_points:
                    cyl(fs,'cut',x,yy,h-s.rim_thickness+.8,s.pilot_diameter,s.rim_thickness-.8+EPS,'Pilota vite')
        elif s.chamber_mode=='free':
            cls.free_walls(s,fs,guide_boxes,chamber_witnesses,ro)
            if s.screw_style=='rail':
                for x,yy in screw_points:
                    cyl(fs,'cut',x,yy,h-s.rim_thickness+.8,s.pilot_diameter,s.rim_thickness-.8+EPS,'Pilota vite')
        else:
            # Default equal spacing, fractional split positions, or exact nominal clear widths.
            if s.chamber_widths is not None:
                if s.chamber_splits is not None:raise ValueError('Usa larghezze camere oppure frazioni, non entrambe')
                widths=s.chamber_widths
                if len(widths)!=s.chambers or any(not isfinite(v) or v<3 for v in widths):raise ValueError('Larghezze camere: numero o dimensioni non validi')
                available=w-2*t-(s.chambers-1)*s.chamber_wall
                if not isclose(sum(widths),available,rel_tol=0,abs_tol=1e-6):raise ValueError(f'La somma delle larghezze camere deve essere {available:g} mm')
                xs=[-w/2+t]+[-w/2+t+sum(widths[:i])+(i-.5)*s.chamber_wall for i in range(1,s.chambers)]+[w/2-t]
            else:
                splits=s.chamber_splits if s.chamber_splits is not None else [i/s.chambers for i in range(1,s.chambers)]
                if len(splits)!=s.chambers-1 or sorted(set(splits))!=splits or any(not 0<x<1 for x in splits):raise ValueError('Suddivisioni camere non valide')
                xs=[-w/2+t]+[-w/2+t+x*(w-2*t) for x in splits]+[w/2-t]
                # Keep the historical conservative minimum for fractional recipes.
                if min(b-a for a,b in zip(xs,xs[1:]))-s.chamber_wall<3:raise ValueError('Camere troppo strette')
            if s.chamber_passages is not None:
                passages=s.chamber_passages
            elif s.chamber_mode=='maze':
                passages=[(s.maze_offset*(-1)**i,s.passage_width,s.passage_height) for i in range(s.chambers-1)]
            else:
                passages=[(s.passage_offset,s.passage_width,s.passage_height)]*(s.chambers-1)
            if len(passages)!=s.chambers-1:raise ValueError('Numero passaggi diverso dal numero di paratie')
            # In maze mode adjacent openings must not have a shared straight corridor.
            for py,pw,ph in passages:
                if not all(isfinite(v) for v in (py,pw,ph)) or not (pw>=3 and ph>=2 and ph<h-f-s.rim_thickness and abs(py)+pw/2+1<=l/2-t):raise ValueError('Passaggio camera incompatibile')
            if s.chamber_mode=='maze':
                for (a,aw,_),(b,bw,_) in zip(passages,passages[1:]):
                    if abs(a-b)<(aw+bw)/2+1:raise ValueError('Labirinto: passaggi consecutivi devono essere sfalsati di almeno 1 mm fra i bordi')
            for x,(py,pw,ph) in zip(xs[1:-1],passages):
                if any(a-s.chamber_wall/2-.5<x<b+s.chamber_wall/2+.5 for a,b in boxes):
                    raise ValueError('Paratia interferisce con guida porticina')
                if extra_ports:
                    wall_shape=cls.block(x,0,f,s.chamber_wall,l-2*t,h-f)
                    for guide in guide_boxes:A.free(wall_shape,guide,'paratia e guida porticina')
                box(fs,'add',x,0,f-EPS,s.chamber_wall,l-2*t+2*EPS,h-f+EPS,'Paratia camera')
                box(fs,'cut',x,py,f-EPS,s.chamber_wall+2*EPS,pw,ph+EPS,'Passaggio fra camere')
                chamber_witnesses.append(cls.block(x,py,f,s.chamber_wall,pw,ph))
        if s.screw_style=='boss':
            for seat in seats:
                for witness in chamber_witnesses:A.free(seat,witness,'colonnina e passaggio interno')
            for x,yy in screw_points:
                cyl(fs,'cut',x,yy,h-s.screw_pilot_depth,s.pilot_diameter,s.screw_pilot_depth+EPS,'Pilota vite')
        panel=None
        if stack:
            # Re-machine pilots at the actual seating plane, not the former top.
            fs=[v for v in fs if v.get('label')!='Pilota vite']
            stack.pocket(fs)
            depth=s.screw_pilot_depth if s.screw_style=='boss' else min(s.rim_thickness-.8,s.lid_support_thickness-.8)
            if depth<=0 or stack.z-depth<f+.8:raise ValueError('Pilota: fondo insufficiente sotto scasso')
            # Verify the pilot has full backing at the new seating plane.
            raw=TimelineKernel.build(dict(profile=R.profile(w,l,ro),height=h,features=fs))
            from .joints import JointKernel as J
            for x,yy in screw_points:
                J.require_material(raw,J.cylinder(x,yy,stack.z-depth-.6,s.pilot_diameter+1.6,depth+.6),'Appoggio pilota incassato')
                A.cyl(fs,'cut',x,yy,stack.z-depth,s.pilot_diameter,depth+EPS,'Pilota vite')
            panel=stack.panel([v for v in lf if v.get('label')=='Fessura porticina'])
            stack.frame(lf)
            if stack.framed:
                for slot in [v for v in lf if v.get('label')=='Fessura porticina']:
                    sw_s,sl_s=slot['width'],slot['length']
                    sx_s,sy_s=slot['x'],slot['y']
                    if abs(sx_s)>abs(sy_s):
                        slot_inner=w/2-(abs(sx_s)-sw_s/2)
                        s_idx=0 if sx_s<0 else 1
                        side_lbl='Sinistra (−X)' if sx_s<0 else 'Destra (+X)'
                    else:
                        slot_inner=l/2-(abs(sy_s)-sl_s/2)
                        s_idx=2 if sy_s<0 else 3
                        side_lbl='Basso (−Y)' if sy_s<0 else 'Alto (+Y)'
                    win_in=stack.open_inset_s[s_idx]
                    if slot_inner+0.8>win_in:
                        min_fw=slot_inner+0.8-stack.lid_inset_s[s_idx]
                        raise ValueError(f'Cornice superiore: la fessura della porticina {side_lbl} esce nella finestra aperta (slot fino a {slot_inner:.1f} mm, finestra a {win_in:.1f} mm). Aumenta Larghezza cornice su {side_lbl} a ≥ {min_fw:.1f} mm oppure riduci Profondità innesto.')
        if s.floor_levels:
            from .nest_levels import append_floor_levels
            append_floor_levels(s,fs,ro,ri,stack,guide_boxes+port_footprints+seats+chamber_witnesses+witnesses)
        accessory_reserved=guide_boxes+port_footprints+seats+chamber_witnesses+witnesses
        if s.side_rails or s.stack_posts:
            from .nest_accessories import append_connectors
            screw_reserved=[cls.block(x,y,f,s.screw_diameter+2,s.screw_diameter+2,h-f) for x,y in screw_points]
            level_reserved=[]
            for level in s.floor_levels or []:
                x,y=level.center;lw,ll=level.width,level.length;run=level.ramp_length
                if level.ramp_side in ('left','right'):
                    x+=(-1 if level.ramp_side=='left' else 1)*run/2;lw+=run
                elif level.ramp_side in ('top','bottom'):
                    y+=(1 if level.ramp_side=='top' else -1)*run/2;ll+=run
                level_reserved.append(cls.block(x,y,f,lw,ll,level.rise))
            accessory_reserved=append_connectors(s,fs,ro,accessory_reserved+screw_reserved+level_reserved,stack,lf)
        magnet_warnings=[]
        if s.magnet_enabled and s.magnet_items is not None:
            md=s.magnet_diameter+2*s.magnet_clearance
            mz_d=s.magnet_depth+s.magnet_clearance
            mr=md/2
            side_meta={
                'left':('left','x',-w/2-EPS,'−X',l),
                'right':('right','x',w/2-mz_d,'+X',l),
                'bottom_side':('bottom','y',-l/2-EPS,'−Y',w),
                'top_side':('top','y',l/2-mz_d,'+Y',w),
            }
            def sym_uv(u,v,mx,my):
                us=[float(u)]+([-float(u)] if mx and abs(float(u))>1e-4 else [])
                vs=[float(v)]+([-float(v)] if my and abs(float(v))>1e-4 else [])
                return [(pu,pv) for pu in us for pv in vs]
            z_body_top=stack.z if stack else h
            for item in s.magnet_items:
                pts=sym_uv(item.u,item.v,item.mirror_x,item.mirror_y)
                if item.face=='top':
                    if mz_d>=d-0.3:raise ValueError(f'Magneti coperchio: profondità totale ({mz_d:.2f} mm) troppo grande per lo spessore coperchio ({d:.2f} mm). Riduci Profondità sede o aumenta Spessore coperchio.')
                    placed=0;skipped=0
                    for mx,my in pts:
                        if abs(mx)+mr>w/2-0.5 or abs(my)+mr>l/2-0.5:
                            skipped+=1;continue
                        if any(hypot(mx-sx,my-sy)<mr+s.screw_diameter/2+0.6 for sx,sy in screw_points):
                            skipped+=1;continue
                        A.cyl(fs,'cut',mx,my,z_body_top-mz_d,md,mz_d+EPS,'Sede magnete corpo')
                        A.cyl(lf,'cut',mx,my,-EPS,md,mz_d+EPS,'Sede magnete coperchio')
                        placed+=1
                    if skipped:
                        magnet_warnings.append(f'{skipped} magnete/i su Sopra (+Z) saltato/i (fuori bordo o vicino a vite).')
                    if placed==0 and pts:
                        magnet_warnings.append('Nessun magnete inserito su questa posizione Sopra (+Z): spostalo sul bordo lontano dalle viti.')
                else:
                    pname_key,axis,origin_a,flabel,span_t=side_meta[item.face]
                    if mz_d>=t-0.3:raise ValueError(f'Magneti lato {flabel}: profondità totale ({mz_d:.2f} mm) troppo grande per lo spessore parete ({t:.2f} mm). Riduci Profondità sede o aumenta Parete.')
                    skipped=0
                    for pu,pv in pts:
                        pz=h/2+pv
                        if abs(pu)+mr>span_t/2-0.5 or pz-mr<0.6 or pz+mr>h-0.6:
                            skipped+=1;continue
                        hit_port=any(ap_name==pname_key and abs(pu-pyy)<mr+phalf+0.5 and pz+mr>pz0-0.5 and pz-mr<pz1+0.5 for ap_name,pyy,pz0,pz1,phalf in active_ports)
                        if hit_port:
                            skipped+=1;continue
                        fx,fy=(origin_a,pu) if axis=='x' else (pu,origin_a)
                        fs.append(dict(kind='cylinder_cut',axis=axis,x=fx,y=fy,z=pz,diameter=md,height=mz_d+EPS,label='Sede magnete laterale'))
                    if skipped:
                        magnet_warnings.append(f'{skipped} magnete/i sul lato {flabel} saltato/i (fuori parete o sovrapposto a uscita {flabel}).')
        elif s.magnet_enabled and s.magnet_faces:
            md=s.magnet_diameter+2*s.magnet_clearance
            mz_d=s.magnet_depth+s.magnet_clearance
            mr=md/2
            faces=set(s.magnet_faces)
            def spread(span,cnt,edge):
                if cnt==1:return [0.0]
                margin=min(max(edge,mr+1.2),span/2-mr-0.5)
                if margin*2>=span-1:return [0.0]
                return [-span/2+margin+i*(span-2*margin)/(cnt-1) for i in range(cnt)]
            if 'top' in faces:
                if mz_d>=d-0.3:raise ValueError(f'Magneti coperchio: profondità totale ({mz_d:.2f} mm) troppo grande per lo spessore coperchio ({d:.2f} mm). Riduci Profondità sede o aumenta Spessore coperchio.')
                z_body_top=stack.z if stack else h
                y_mag=(l/2-stack.lid_inset-mr-1.0) if stack else (l/2-t-s.rim_width/2+EPS/2)
                if s.magnet_count==1:
                    mpts=[(0.0,y_mag)]
                else:
                    per_side=max(1,(s.magnet_count+1)//2)
                    xs=spread(w,per_side,s.magnet_edge)
                    mpts=[(x,sy*y_mag) for sy in (-1,1) for x in xs][:s.magnet_count]
                placed_top=0
                for mx,my in mpts:
                    if any(hypot(mx-sx,my-sy)<mr+s.screw_diameter/2+0.6 for sx,sy in screw_points):
                        magnet_warnings.append(f'Magnete superiore ({mx:.1f}, {my:.1f} mm) saltato perché troppo vicino a una vite.')
                        continue
                    A.cyl(fs,'cut',mx,my,z_body_top-mz_d,md,mz_d+EPS,'Sede magnete corpo')
                    A.cyl(lf,'cut',mx,my,-EPS,md,mz_d+EPS,'Sede magnete coperchio')
                    placed_top+=1
                if placed_top==0 and mpts:
                    magnet_warnings.append('Nessun magnete superiore inserito: tutti sovrapposti alle viti (regola Distanza bordo magneti o viti).')
            side_map=[('left','left','x',-w/2-EPS,'−X',l),('right','right','x',w/2-mz_d,'+X',l),('bottom_side','bottom','y',-l/2-EPS,'−Y',w),('top_side','top','y',l/2-mz_d,'+Y',w)]
            z_side=s.magnet_z if s.magnet_z>0 else h/2
            for fname,pname_key,axis,origin_a,flabel,span_t in side_map:
                if fname not in faces:continue
                if mz_d>=t-0.3:raise ValueError(f'Magneti lato {flabel}: profondità totale ({mz_d:.2f} mm) troppo grande per lo spessore parete ({t:.2f} mm). Riduci Profondità sede o aumenta Parete.')
                if z_side-mr<0.6 or z_side+mr>h-0.6:raise ValueError(f'Magneti lato {flabel}: quota Z ({z_side:.1f} mm) fuori dalla parete. Impostala tra {mr+0.6:.1f} e {h-mr-0.6:.1f} mm.')
                skipped_port=0
                for pos in spread(span_t,s.magnet_count,s.magnet_edge):
                    hit_port=any(ap_name==pname_key and abs(pos-pyy)<mr+phalf+0.5 and z_side+mr>pz0-0.5 and z_side-mr<pz1+0.5 for ap_name,pyy,pz0,pz1,phalf in active_ports)
                    if hit_port:
                        skipped_port+=1
                        continue
                    fx,fy=(origin_a,pos) if axis=='x' else (pos,origin_a)
                    fs.append(dict(kind='cylinder_cut',axis=axis,x=fx,y=fy,z=z_side,diameter=md,height=mz_d+EPS,label='Sede magnete laterale'))
                if skipped_port:
                    magnet_warnings.append(f'{skipped_port} magnete/i sul lato {flabel} saltato/i perché sovrapposto/i all’uscita {flabel}.')
        if len(fs)>120 or len(lf)>120:raise ValueError('Configurazione oltre il limite di 120 lavorazioni: riduci celle, pareti o magneti')
        body=M.body('Modulo · corpo',R.profile(w,l,ro),h,fs)
        lid=M.body('Modulo · cornice' if stack and stack.framed else 'Modulo · coperchio',stack.lid_profile if stack else R.profile(w,l,ro),d,lf)
        body.update(mechanical_role='body',color='#456780',assembly_pose={'position':[0,0,0],'rotation':[0,0,0]})
        lid.update(mechanical_role='lid',color='#d5e0e5',assembly_pose={'position':[0,0,stack.z if stack else h],'rotation':[0,0,0]})
        opaque=None
        if s.opaque_cover:
            oc_h=s.opaque_cover_thickness
            oc_features=[{**feat,'height':oc_h+2*EPS} for feat in lf if feat.get('label') in ('Foro coperchio','Fessura porticina')]
            oc_z=(stack.z+d) if stack else (h+d)
            opaque=M.body('Coperchio opaco superiore',R.profile(w,l,ro),oc_h,oc_features)
            opaque.update(mechanical_role='opaque_cover',color='#334152',assembly_pose={'position':[0,0,oc_z],'rotation':[0,0,0]})
        parts=[body,lid]+[v[0] for v in gates]+([panel] if panel else [])+([opaque] if opaque else [])
        bs,ls=A.shape(body),A.shape(lid)
        A.free(bs,ls,'coperchio')
        ps=A.shape(panel) if panel else None
        if ps is not None:
            A.free(bs,ps,'pannello e guida');A.free(ls,ps,'pannello e cornice')
        if ro:
            # Material within the original box XY must remain within its rounded envelope.
            envelope=TimelineKernel.build(dict(profile=R.profile(w,l,ro),height=h))
            corner_waste=cls.block(0,0,0,w,l,h).cut(envelope)
            A.free(bs,corner_waste,'angoli arrotondati e componenti interni')
        for witness in chamber_witnesses:A.free(bs,witness,'passaggio interno')
        for witness,(gate,travel,z0) in zip(witnesses,gates):
            A.free(bs,witness,'passaggio fisso')
            closed=A.shape({**gate,'assembly_pose':{'position':[gate['assembly_pose']['position'][0],gate['assembly_pose']['position'][1],z0],'rotation':[0,0,0]}})
            for i in range(5):
                moving=closed.translate((0,0,travel*i/4))
                A.free(bs,moving,'corsa porticina');A.free(ls,moving,'fessura coperchio')
                if ps is not None:A.free(ps,moving,'fessura pannello')
            if closed.intersect(witness).Volume()<gt*p*q-1e-5:raise ValueError('Porticina non copre il passaggio nominale')
            A.free(closed.translate((0,0,travel)),witness,'passaggio aperto')
        if s.hydration_enabled:
            from .nest_accessories import hydration_parts
            parts.extend(hydration_parts(s,body,lid,panel,[v[0] for v in gates],accessory_reserved,ri,stack))
        for a,b in combinations(parts[2:],2):A.free(A.shape(a),A.shape(b),'porticine')
        for i,o in enumerate(parts):
            o.update(o['assembly_pose'])
            if s.layout=='exploded':o['position']=[*o['position'][:2],o['position'][2]+i*16]
        if s.layout=='print':A.print_layout(parts)
        if s.vertical_ports:
            from .xyz_ports import append_ports
            append_ports(s,parts)
        if s.lid_countersink_diameter:
            from .integrated_seals import countersink_existing
            countersink_existing(lid,s.lid_countersink_diameter,s.lid_countersink_depth,('Foro coperchio',))
        if s.seal_width:
            from .integrated_seals import append_seal
            append_seal(s,parts,ro)
        if s.side_cartridges:
            from .recipe_cartridge import append_cartridges
            append_cartridges(s,parts)
        return parts,magnet_warnings+(['Guarnizione nominale a filo, tenuta non validata.'] if s.seal_width else [])+(['Svasature coniche coordinate.'] if s.lid_countersink_diameter else [])+(['Pavimenti rialzati rettangolari e rampe integrali opzionali; quote locali, nessuna verifica di accessibilità biologica.'] if s.floor_levels else [])+(['Scasso e battuta parametrica; pannello separato e cornice aperta se selezionati. Montaggio dall’alto, non guida a inserimento laterale.'] if stack else [])+['Innesti rettangolari opzionali su quattro lati, maschio +X/+Y, femmina -X/-Y; viti di arresto opzionali.', 'Porticine estraibili: 5 pose campionate; nessuna verifica di tenuta o fuga delle formiche.', 'Coperchio con piloti, ferramenta non inclusa. Camere rettilinee, labirinto sfalsato o griglia XY con pareti e aperture configurabili. Pareti libere rettilinee, archi esatti e Bézier discretizzate; cartuccia idratazione e guide meccaniche opzionali; nessuna prova fisica o anti-fuga.']

    @classmethod
    def grid(cls,s,fs,guides,witnesses):
        """Orthogonal cell grid: custom fractional axes and editable individual wall segments."""
        if any(v is not None for v in (s.chamber_widths,s.chamber_splits,s.chamber_passages)):
            raise ValueError('Griglia: non combinare con liste delle camere in serie')
        w,l,t,f,h,c=s.width,s.length,s.wall,s.floor,s.height,s.chamber_wall
        nx,ny=s.grid_columns,s.grid_rows
        def axis(span,n,custom):
            cuts=custom if custom is not None else [i/n for i in range(1,n)]
            if len(cuts)!=n-1 or sorted(set(cuts))!=cuts or any(not isfinite(x) or not 0<x<1 for x in cuts):raise ValueError('Suddivisioni griglia non valide')
            a=-span/2+t;b=span/2-t
            values=[a]+[a+(b-a)*v for v in cuts]+[b]
            if any(y-x-c<3 for x,y in zip(values,values[1:])):raise ValueError('Celle griglia troppo strette')
            return values
        xs=axis(w,nx,s.grid_x_splits);ys=axis(l,ny,s.grid_y_splits)
        # x = wall at X[i+1] within Y row j; y = wall at Y[j+1] within X col i.
        keys=[('x',i,j) for j in range(ny) for i in range(nx-1)]+[('y',i,j) for j in range(ny-1) for i in range(nx)]
        # Default snake: every row horizontally connected, alternate row ends vertically connected.
        openings={k:(0,s.passage_width,s.passage_height) if k[0]=='x' or k[1]==(nx-1 if k[2]%2==0 else 0) else (0,0,0) for k in keys}
        if s.grid_edges is not None:
            seen=set()
            for a,i,j,offset,width,height in s.grid_edges:
                key=(a,i,j)
                if key not in openings or key in seen:raise ValueError('Parete griglia inesistente o duplicata')
                if not all(isfinite(v) for v in (offset,width,height)):raise ValueError('Quote griglia non finite')
                openings[key]=(offset,width,height);seen.add(key)
        cuts=[]
        for (a,i,j),(off,pw,ph) in openings.items():
            if pw==-1:continue
            if pw<0:raise ValueError('Larghezza passaggio griglia non valida')
            along_x=a=='y';bounds=xs if along_x else ys;k=i if along_x else j
            low,high=bounds[k:k+2];mid=(low+high)/2;fixed=ys[j+1] if along_x else xs[i+1]
            def pos(v):return (v,fixed) if along_x else (fixed,v)
            def size(span):return (span,c) if along_x else (c,span)
            # Extend at ends to join outer walls and adjacent grid segments.
            x,y=pos(mid);du,dv=size(high-low+2*EPS)
            wall=cls.block(x,y,f,du,dv,h-f)
            for guide in guides:A.free(wall,guide,'paratia griglia e guida porticina')
            A.box(fs,'add',x,y,f-EPS,du,dv,h-f+EPS,'Paratia griglia '+a)
            if pw:
                if not (pw>=3 and ph>=2 and ph<h-f-s.rim_thickness and abs(off)+pw/2+c/2+1<=(high-low)/2):raise ValueError('Passaggio griglia incompatibile con cella')
                x,y=pos(mid+off);du,dv=size(pw)
                witnesses.append(cls.block(x,y,f,du,dv,ph))
                cuts.append((x,y,pw,ph,along_x))
        # All cuts after all wall additions to avoid accidentally refilling passages.
        for x,y,pw,ph,along_x in cuts:
            du,dv=(pw,c+2*EPS) if along_x else (c+2*EPS,pw)
            A.box(fs,'cut',x,y,f-EPS,du,dv,ph+EPS,'Passaggio griglia')

    @classmethod
    def free_walls(cls,s,fs,guides,witnesses,ro):
        """Independent straight wall segments, including diagonal walls, with one optional portal each."""
        from math import hypot
        if any(v is not None for v in (s.chamber_widths,s.chamber_splits,s.chamber_passages,s.grid_edges,s.grid_x_splits,s.grid_y_splits)):
            raise ValueError('Pareti libere: non combinare con griglia o camere in serie')
        w,l,t,f,h=s.width,s.length,s.wall,s.floor,s.height
        walls=[];cuts=[]
        for i,record in enumerate(s.free_walls or []):
            x,y,bx,by,th,pos,pw,ph=record
            if not all(isfinite(v) for v in record):raise ValueError('Quote parete libera non finite')
            span=hypot(bx-x,by-y)
            if not (1<=th<=8 and span>=3 and pw>=0):raise ValueError('Quote parete libera non valide')
            ux,uy=(bx-x)/span,(by-y)/span
            def points(start,end,half):
                return [(x+ux*a-uy*b,y+uy*a+ux*b) for a,b in [(start,-half),(end,-half),(end,half),(start,half)]]
            pts=points(-EPS,span+EPS,th/2)
            if any(not R.contains(w,l,ro,a,b,.2) for a,b in pts):raise ValueError('Parete libera fuori dal contorno del box')
            profile=dict(kind='polygon',points=pts)
            wall=cq.Workplane('XY').polyline(pts).close().extrude(h-f).translate((0,0,f)).val()
            for guide in guides:A.free(wall,guide,'parete libera e guida porticina')
            walls.append(wall)
            fs.append(dict(kind='oriented_extrude_add',section=dict(plane=dict(origin=(0,0,f-EPS)),profile=profile),height=h-f+EPS,label=f'Parete libera {i+1}'))
            if pw:
                if not (pw>=3 and ph>=2 and ph<h-f-s.rim_thickness and pos-pw/2>=1 and pos+pw/2<=span-1):raise ValueError('Ingresso fuori dalla parete libera')
                witness=cq.Workplane('XY').polyline(points(pos-pw/2,pos+pw/2,th/2)).close().extrude(ph).translate((0,0,f)).val()
                witnesses.append(witness)
                cuts.append((i,witness,dict(kind='oriented_extrude_cut',section=dict(plane=dict(origin=(0,0,f-EPS)),profile=dict(kind='polygon',points=points(pos-pw/2,pos+pw/2,th/2+EPS))),height=ph+EPS,label=f'Ingresso parete libera {i+1}')))
        for i,witness,feature in cuts:
            for j,wall in enumerate(walls):
                if i!=j:A.free(wall,witness,'ingresso e altra parete libera')
            fs.append(feature)

    @classmethod
    def mating_offset(cls,a,b,axis="x"):
        """Mate right A to left B, same declared interface; check full kit and insertion samples."""
        from ..domain.nest import nominal_mating_offset
        offset=nominal_mating_offset(a,b,axis)
        aa=cls.generate(a.model_copy(update={'layout':'assembly'}))[0]
        bb=cls.generate(b.model_copy(update={'layout':'assembly'}))[0]
        sa=list(map(A.shape,aa));sb=list(map(A.shape,bb))
        for i in range(5):
            for u in sa:
                for v in sb:A.free(u,v.translate((offset[0]+(a.overlap_depth*i/4 if axis=='x' else 0),offset[1]+(a.overlap_depth*i/4 if axis=='y' else 0),0)),'innesto moduli')
        return offset
