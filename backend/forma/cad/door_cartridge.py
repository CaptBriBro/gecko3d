"""Reusable rail cartridge with a rigid hand-removable stop pin (not a snap-fit).
Local XY mounting plane; aperture normal Z; insertion along +Y. No host modification.
"""
from itertools import combinations
import cadquery as cq
from .mechanisms import MechanismKernel as M
from .access import AccessKernel as A
from .bayonet_lock import BayonetProfile

EPS=.02

def captive_travel(s):
    stroke=s.pin_unlock_stroke if s.pin_lock=='bayonet_guarded' else 0
    return s.pin_embed-stroke+s.panel_thickness+s.grip_height+.5

def pin_motion(pin, s, py):
    """Locked pose is +Y lug; turn 90 degrees to align with the X entry slot."""
    if s.pin_lock=='bayonet_guarded':
        for i in range(9):
            yield pin.translate((0,0,-s.pin_unlock_stroke*i/8))
        pin=pin.translate((0,0,-s.pin_unlock_stroke))
    if s.pin_lock in ('bayonet','bayonet_guarded'):
        for i in range(13):
            yield pin.rotate((0,py,0),(0,py,1),90*i/12)
        pin=pin.rotate((0,py,0),(0,py,1),90)
    travel=(captive_travel(s)+(s.pin_unlock_stroke if s.pin_lock=='bayonet_guarded' else 0)) if s.pin_captive else s.pin_embed+1
    for i in range(9):
        yield pin.translate((0,0,travel*i/8))

def generate(s):
    w,l,o,f,p,r,g=(s.opening_width,s.opening_length,s.overlap,s.frame_thickness,s.panel_thickness,s.rail_wall,s.clearance)
    d,e=s.pin_diameter,s.pin_embed
    if e>f-1:raise ValueError('Perno: lasciare almeno 1 mm di fondo nella sede')
    pw,pl=w+2*o,l+2*o
    lip_overlap=min(o-0.8,1.5)
    if lip_overlap<1:raise ValueError('Sovrapposizione inserto insufficiente')
    lip=r+g+lip_overlap
    head=d+3
    if head/2+g>pw/2-lip_overlap:raise ValueError('Testa perno troppo larga per le guide')
    py=-pl/2-g-head/2
    low=py-head/2-1.5; high=pl/2+g+r
    margin=max(2,s.mount_diameter+2)
    fw=pw+2*(g+r+margin); fl=high-low; cy=(high+low)/2
    # Base local origin stays at opening center; asymmetric flange made as an exact polygon.
    a=[];b=[];c=[]
    A.box(a,'cut',0,0,-EPS,w,l,f+2*EPS,'Apertura telaio')
    for sign in (-1,1):
        x=sign*(pw/2+g+r/2)
        A.box(a,'add',x,cy,f-EPS,r,fl,p+g+r+EPS,'Spalla guida')
        A.box(a,'add',sign*(pw/2+g+r-lip/2),cy,f+p+g-EPS,lip,fl,r+EPS,'Labbro guida')
    A.box(a,'add',0,high-r/2,f-EPS,pw+2*(g+r),r,p+g+EPS,'Battuta fondo corsa')
    A.cyl(a,'cut',0,py,f-e,d+2*g,e+EPS,'Sede cieca perno')
    stroke=s.pin_unlock_stroke if s.pin_lock=='bayonet_guarded' else 0
    if s.pin_lock in ('bayonet','bayonet_guarded'):
        profile_lock=BayonetProfile(d,s.pin_lug,g,e,stroke).check()
        bar_w,bar_l=profile_lock.bar_width,profile_lock.bar_length
        chamber_h,chamber_d=profile_lock.chamber_height,profile_lock.chamber_diameter
        if chamber_d/2>min(head/2+1.5,pw/2-lip_overlap)-.5:
            raise ValueError('Baionetta: sede, labbro o materiale residuo insufficienti')
        A.cyl(a,'cut',0,py,f-e,chamber_d,chamber_h,'Camera rotazione baionetta')
        A.box(a,'cut',0,py,f-e,bar_l+2*g,bar_w+2*g,e+EPS,'Asola ingresso baionetta')
        if stroke:
            A.box(a,'cut',0,py,f-e,bar_w+2*g,bar_l+2*g,chamber_h+stroke,'Tasca bloccata Y: premere prima di ruotare')
        profile_lock.crossbar(c)
    if s.pin_captive and s.mount_diameter<2.4:raise ValueError('Perno imperdibile: servono fori montaggio >= 2,4 mm per fissare il ponte')
    if s.mount_diameter:
        mx=pw/2+g+r+margin/2
        for x in (-mx,mx):
            for y in (-pl/4,pl/4):
                A.cyl(a,'cut',x,y,-EPS,s.mount_diameter,f+2*EPS,'Foro montaggio')
    profile=M.poly([(-fw/2,low),(fw/2,low),(fw/2,high),(-fw/2,high)])
    frame=M.body('Telaio universale con guide',profile,f,a)
    if s.variant=='open':A.box(b,'cut',0,0,-EPS,w,l,p+2*EPS,'Passaggio inserto aperto')
    # Grip sits on the insertion-side solid margin, between the lips.
    A.box(b,'add',0,-pl/2+o/2,p-EPS,min(pw-2*lip_overlap-1,12),o-1,s.grip_height+EPS,'Presa manuale')
    panel=M.body('Cartuccia '+('passante' if s.variant=='open' else 'cieca'),M.rect(pw,pl),p,b,(0,0,f))
    stem=e+p+g-stroke
    A.cyl(c,'add',0,0,stem-EPS,head,s.grip_height+EPS,'Testa perno estraibile')
    keepers=[]
    marker_z=stem+s.grip_height
    if s.pin_captive:
        lift=captive_travel(s); roof= p+g+s.grip_height+lift+g # relative to frame upper surface
        roof_t=2.; post_r=(s.mount_diameter+1.6)/2
        extension=lift+g+roof_t+stroke+g
        A.cyl(c,'add',0,0,marker_z-EPS,d,extension+EPS,'Stelo guidato imperdibile')
        A.cyl(c,'add',0,0,marker_z+extension-EPS,head,s.grip_height+EPS,'Manopola superiore')
        marker_z+=extension+s.grip_height
        # Two removable keeper halves around the stem, clamped by the existing two lower mounting screws.
        for sign in (-1,1):
            x,y=sign*mx,-pl/4
            half=mx+post_r; ylo=py-head/2-1; yhi=y+post_r
            k=[]
            A.box(k,'add',sign*half/2-x,(ylo+yhi)/2-y,roof-EPS,half,yhi-ylo,roof_t+EPS,'Mezzo ponte di ritenzione')
            A.cyl(k,'cut',-x,py-y,roof-EPS,d+2*g,roof_t+2*EPS,'Semisede stelo')
            A.cyl(k,'cut',0,0,-EPS,s.mount_diameter,roof+roof_t+2*EPS,'Passante vite lunga montaggio')
            keepers.append(M.body('Mezzo ponte imperdibile '+('sinistro' if sign<0 else 'destro'),M.circle(post_r),roof+roof_t,k,(x,y,f)))
    if stroke:
        A.box(c,'cut',0,0,marker_z-.4, .8, head*.7,.42,'Indicatore orientamento Y')
    pin=M.body('Perno di arresto manuale',M.circle(d/2),stem,c,(0,py,f-e+stroke))
    parts=[frame,panel,pin]+keepers
    for obj,role,color in zip(parts,['cartridge_frame','cartridge_insert','cartridge_pin','cartridge_keeper_left','cartridge_keeper_right'],['#548db8','#e2aa43','#29966b','#7993a6','#7993a6']):
        obj.update(mechanical_role=role,color=color,assembly_pose={'position':list(obj['position']),'rotation':[0,0,0]})
    shapes=list(map(A.shape,parts))
    for sh in shapes:
        if not sh.isValid() or len(sh.Solids())!=1:raise ValueError('Cartuccia: solido non valido')
    for u,v in combinations(shapes,2):A.free(u,v,'cartuccia assemblata')
    travel=pl/2-low+1
    for i in range(9):A.free(shapes[0],shapes[1].translate((0,-travel*i/8,0)),'inserimento cartuccia')
    for moving in pin_motion(shapes[2],s,py):
        for fixed in shapes[:2]+shapes[3:]:A.free(fixed,moving,'inserimento o rotazione perno')
    if s.pin_captive:
        raised=list(pin_motion(shapes[2],s,py))[-1]
        if sum(k.intersect(raised.translate((0,0,g+.2))).Volume() for k in shapes[3:])<1e-5:
            raise ValueError('Perno imperdibile: arresto superiore inefficace')
        for i in range(9):
            moving=shapes[1].translate((0,-travel*i/8,0))
            for fixed in [raised]+shapes[3:]:A.free(fixed,moving,'estrazione inserto con perno trattenuto')
    if s.pin_lock in ('bayonet','bayonet_guarded'):
        # Lift the locked pin past axial play but still inside the retaining lip.
        if shapes[0].intersect(shapes[2].translate((0,0,g+.2))).Volume()<1e-5:
            raise ValueError('Baionetta: arresto assiale inefficace')
    if stroke:
        if shapes[0].intersect(shapes[2].rotate((0,py,0),(0,py,1),30)).Volume()<1e-5:
            raise ValueError('Baionetta protetta: rotazione diretta non impedita')
    # Positive obstruction along the sliding path; pin can still lift freely.
    if shapes[1].translate((0,py+pl/2,0)).intersect(shapes[2]).Volume()<1e-5:
        raise ValueError('Perno non intercetta la corsa')
    probe=cq.Workplane('XY').rect(w-.02,l-.02).extrude(f+p+.1).translate((0,0,-.05)).val()
    A.free(shapes[0],probe,'luce telaio')
    if s.variant=='open':A.free(shapes[1],probe,'luce cartuccia')
    elif shapes[1].intersect(probe).Volume()<(w-.02)*(l-.02)*p-1e-5:raise ValueError('Cartuccia cieca non copre il passaggio')
    if s.layout=='print':A.print_layout(parts)
    elif s.layout=='exploded':
        parts[1]['position'][1]-=travel;parts[2]['position'][2]+=e+10
    return parts,(['Perno imperdibile con due mezzi ponti da fissare con due viti lunghe nei fori di montaggio; ferramenta non inclusa. Arresto superiore e corsa inserto verificati geometricamente.'] if s.pin_captive else [])+['Cartuccia autonoma, passante o cieca: stessa interfaccia. Inserzione +Y, apertura normale Z; 9 pose campionate per inserto e traslazione del perno; baionetta con 13 pose angolari.', ('Baionetta protetta: premere, ruotare 90 gradi, sollevare. Arresto assiale e impedimento geometrico alla rotazione diretta alla quota bloccata; senza molla non mantiene automaticamente tale quota. Ritenzione superiore opzionale.' if stroke else 'Baionetta rigida: rotazione 90 gradi per sbloccare, arresto assiale verificato geometricamente; non autobloccante contro rotazione accidentale; ritenzione superiore opzionale.' if s.pin_lock=='bayonet' else 'Il perno impedisce lo scorrimento ma è libero di sollevarsi: non è autobloccante.')+' Telaio da montare su una superficie già forata; non genera automaticamente il foro sul corpo ospite.', 'Nessuna prova fisica, di tenuta, anti-fuga o resistenza.']
