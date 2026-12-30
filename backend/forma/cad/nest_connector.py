"""Symmetric detachable keys for existing female side rails.

Keys insert from below or above after the hosts are aligned. Optional screw retention geometry; no strength,
or continuous swept-volume / physical verification is implied.
"""
from math import pi, isclose
from .mechanisms import MechanismKernel as M
from .access import AccessKernel as A
from ..domain.nest_connector import NestConnectorSettings


def generate(s):
    from .rail_joints import flare_value,double_key_section,retainer_geometry
    flare=flare_value(s.style,s.flare)
    pts=double_key_section(s.width,s.depth,flare,s.clearance)
    features=[]
    if s.grip_height:
        A.box(features,'add',0,0,s.height,2*s.depth+s.clearance+2*s.grip_overhang,s.width+2*flare+2*s.grip_overhang,s.grip_height,'Presa superiore')
    lock=retainer_geometry(s,s.clearance)
    if lock:
        x,y,_=lock
        for sx in (-1,1):
            for sy in (-1,1):
                A.cyl(features,'cut',sx*(x+s.clearance/2),sy*y,s.height-.02,s.retainer_diameter,s.grip_height+.04,'Foro passante fermo')
    o=M.body('Chiave doppia removibile',M.poly(pts),s.height,features)
    o.update(mechanical_role='connector_key',color='#d6a044',assembly_pose={'position':[0,0,0],'rotation':[0,0,0]})
    sh=A.shape(o)
    if not sh.isValid() or len(sh.Solids())!=1:raise ValueError('Chiave non valida')
    parts=[o]
    if lock and s.retainer_mode=='bayonet':
        from .bayonet_lock import BayonetProfile
        q=BayonetProfile(s.retainer_pilot,s.retainer_lug,s.clearance,s.retainer_depth).check()
        stem=s.retainer_depth+s.retainer_cover+s.grip_height+s.clearance
        x,y,_=lock
        for sx in (-1,1):
            for sy in (-1,1):
                ff=[];q.crossbar(ff)
                A.cyl(ff,'add',0,0,stem-.02,s.retainer_diameter+2,2.5+.02,'Testa fermo rapido')
                A.box(ff,'cut',0,0,stem+2.1,.6,(s.retainer_diameter+2)*.65,.42,'Indicatore baionetta')
                pos=(sx*(x+s.clearance/2),sy*y,s.height-s.retainer_cover-s.retainer_depth)
                pin=M.body('Fermo strutturale a baionetta',M.circle(q.shaft/2),stem,ff,pos)
                pin.update(mechanical_role=f'connector_retainer_{sx}_{sy}',color='#29966b',assembly_pose={'position':list(pos),'rotation':[0,0,0]})
                pin_shape=A.shape(pin)
                for other in parts:A.free(A.shape(other),pin_shape,'fermi strutturali')
                for moved in retainer_motion(pin_shape,pos,s.retainer_depth+s.retainer_cover+s.grip_height+1):A.free(sh,moved,'corsa fermo nella chiave')
                parts.append(pin)
        return parts,['Chiave doppia con quattro perni a baionetta removibili senza viti; richiede sedi corrispondenti e spessore coperchio retainer_cover. Posizione bloccata: traversino Y locale. Nessuna prova fisica.']
    return parts,['Chiave meccanica separata; due guide femmina nominalmente corrispondenti. Direzione di inserimento secondo le sedi; presa opzionale; fori di arresto opzionali, richiedono viti reali. Il profilo rettangolare non trattiene la separazione trasversale.']


def retainer_motion(pin,point,travel):
    x,y=point[:2]
    for i in range(13):yield pin.rotate((x,y,0),(x,y,1),90*i/12)
    q=pin.rotate((x,y,0),(x,y,1),90)
    for i in range(9):yield q.translate((0,0,travel*i/8))


def plan(a,b,axis='x'):
    """Return checked local poses and key settings, without mutating a project."""
    from .nest import NestKernel
    from ..domain.nest import nominal_mating_offset
    if axis not in ('x','y'):raise ValueError('Asse chiave: x oppure y')
    eq=lambda x,y:isclose(x,y,abs_tol=1e-8,rel_tol=0)
    if not eq(a.clearance,b.clearance):raise ValueError('Giochi differenti')
    sides=('right','left') if axis=='x' else ('top','bottom')
    aa=sorted([r for r in a.side_rails or [] if r.side==sides[0]],key=lambda r:r.offset)
    bb=sorted([r for r in b.side_rails or [] if r.side==sides[1]],key=lambda r:r.offset)
    if not aa or len(aa)!=len(bb):raise ValueError('Richieste guide femmina corrispondenti')
    delta=aa[0].offset-bb[0].offset; g=a.clearance
    keys=[]
    for r,t in zip(aa,bb):
        if r.role!='female' or t.role!='female' or r.style!=t.style or r.insertion!=t.insertion or not all(eq(getattr(r,k),getattr(t,k)) for k in ('width','depth','height','z')) or (r.style=='dovetail' and not eq(r.flare,t.flare)) or not eq(r.offset-t.offset,delta):
            raise ValueError('Interfacce femmina incompatibili')
        if r.insertion=='top' and not eq(a.height+(a.lid if a.lid_mode=='surface' else 0),b.height+(b.lid if b.lid_mode=='surface' else 0)):
            raise ValueError('Chiavi dall’alto: sommità dei coperchi alla stessa quota')
        if r.insertion=='top' and not all(eq(getattr(r,k),getattr(t,k)) for k in ('grip_height','grip_overhang','retainer_diameter','retainer_pilot','retainer_depth','retainer_lug')):
            raise ValueError('Prese superiori incompatibili')
        if r.retainer_mode!=t.retainer_mode or (r.retainer_mode=='bayonet' and not eq(a.lid,b.lid)):
            raise ValueError('Fermi strutturali incompatibili')
        settings=NestConnectorSettings(retainer_mode=r.retainer_mode,retainer_lug=r.retainer_lug,retainer_cover=a.lid,retainer_diameter=r.retainer_diameter if r.insertion=='top' else 0,retainer_pilot=r.retainer_pilot,retainer_depth=r.retainer_depth,grip_height=r.grip_height if r.insertion=='top' else 0,grip_overhang=r.grip_overhang if r.insertion=='top' else 1,style=r.style,width=r.width,depth=r.depth,flare=r.flare,height=r.height,clearance=g)
        center=(a.width/2+g/2,r.offset,r.z) if axis=='x' else (r.offset,a.length/2+g/2,r.z)
        keys.append(dict(settings=settings.model_dump(mode='json',exclude={'kind'}),position=list(center),rotation=[0,0,0 if axis=='x' else pi/2],insertion=r.insertion))
    off=((a.width+b.width)/2+g,delta,0) if axis=='x' else (delta,(a.length+b.length)/2+g,0)
    pa,pb=[getattr(s,side+'_enabled') for s,side in zip((a,b),sides)]
    if pa!=pb:raise ValueError('Passaggio presente su un solo modulo')
    if pa:
        tunnel=nominal_mating_offset(a,b,axis)
        if not all(eq(x,y) for x,y in zip(tunnel,off)):raise ValueError('Passaggio e guide disallineati')
    from .recipe_cartridge import assembly_shapes
    sa=assembly_shapes(NestKernel.generate(a.model_copy(update={'layout':'assembly'}))[0])
    sb=[q.translate(off) for q in assembly_shapes(NestKernel.generate(b.model_copy(update={'layout':'assembly'}))[0])]
    # Horizontal docking, before inserting keys. Includes gates, lids and accessories.
    travel=max(a.overlap_depth if pa else 0,1)
    for i in range(5):
        shift=(travel*i/4,0,0) if axis=='x' else (0,travel*i/4,0)
        for u in sa:
            for v in sb:A.free(u,v.translate(shift),'accostamento moduli con chiave')
    fixed=sa+sb; inserted=[]
    for k in keys:
        spec=NestConnectorSettings(**k['settings']);parts=generate(spec)[0]
        from .geometry import transform
        pose={'position':k['position'],'rotation':k['rotation'],'scale':[1,1,1]}
        sh=transform(A.shape(parts[0]),pose); top=k['insertion']=='top'
        travel=(max(q.BoundingBox().zmax for q in fixed)-sh.BoundingBox().zmin if top else sh.BoundingBox().zmax-min(q.BoundingBox().zmin for q in fixed))+1
        for i in range(9):
            moving=sh.translate((0,0,(1 if top else -1)*travel*i/8))
            for u in fixed+inserted:A.free(u,moving,'inserimento campionato chiave')
        inserted.append(sh)
        for p in parts[1:]:
            local=A.shape(p);world=transform(local,pose)
            for u in fixed+inserted:A.free(u,world,'fermo strutturale montato')
            for moved in retainer_motion(local,p['position'],spec.retainer_depth+spec.retainer_cover+spec.grip_height+1):
                moving=transform(moved,pose)
                for u in fixed+inserted:A.free(u,moving,'corsa fermo strutturale')
            if sum(u.intersect(world.translate((0,0,spec.clearance+.2))).Volume() for u in fixed)<1e-5:
                raise ValueError('Baionetta strutturale: arresto assiale inefficace')
            if sh.translate((0,0,spec.clearance+.2)).intersect(world).Volume()<1e-5:
                raise ValueError('Baionetta strutturale: chiave non trattenuta')
            inserted.append(world)
    return dict(offset=list(off),keys=keys,insertion_samples=9,structural_only=not pa)
