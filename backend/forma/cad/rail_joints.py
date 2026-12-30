"""Reusable rail sections in local (outward normal, tangent) mm coordinates.

The legacy clearance envelope is preserved to keep saved recipes compatible.
"""
def flare_value(style, flare):
    if style not in ('rectangular','dovetail'):
        raise ValueError('Profilo guida non supportato')
    return flare if style == 'dovetail' else 0


def male_section(width, depth, flare, overlap=.02):
    half=width/2; tip=half+flare
    return [(-overlap,-half),(depth,-tip),(depth,tip),(-overlap,half)]


def female_section(width, depth, flare, clearance, overlap=.02):
    half=width/2; tip=half+flare
    extra=clearance+flare*clearance/depth
    return [(overlap,-half-extra),(-depth-clearance,-tip-extra),(-depth-clearance,tip+extra),(overlap,half+extra)]


def double_key_section(width, depth, flare, clearance):
    half=width/2; g=clearance/2; end=g+depth; tip=half+flare
    if flare:
        return [(-end,-tip),(-g,-half),(g,-half),(end,-tip),(end,tip),(g,half),(-g,half),(-end,tip)]
    return [(-end,-half),(end,-half),(end,half),(-end,half)]


def retainer_geometry(s, clearance):
    """Symmetric screw locations in the cap, two per host. Zero disables.

    Return (inward distance, absolute tangent coordinate, required pad half-width).
    Screws are hardware, not modelled. Pilot depth is below the seating plane.
    """
    d=s.retainer_diameter
    if not d:
        if s.retainer_mode=='bayonet':raise ValueError('Baionetta strutturale: diametro passante richiesto')
        return None
    if not (s.retainer_pilot<d and s.grip_height>=1):
        raise ValueError('Fermo: diametro pilota minore del passante e presa >= 1 mm')
    f=flare_value(s.style,s.flare)
    tip=s.width/2+f;extra=clearance+f*clearance/s.depth
    y=tip+extra+d/2+.6
    wide=y+d/2+.8
    if s.grip_overhang<wide-tip or s.depth/2<d/2+.6:
        raise ValueError('Fermo: presa o profondità insufficiente per i fori')
    if s.retainer_mode=='bayonet':
        from .bayonet_lock import BayonetProfile
        q=BayonetProfile(s.retainer_pilot,s.retainer_lug,clearance,s.retainer_depth).check()
        if q.chamber_diameter>d:raise ValueError('Baionetta strutturale: foro passante troppo piccolo per il traversino')
    return s.depth/2,y,wide


def side_connection_plan(first, second, axis='x'):
    """Explicit sampled mechanical pose for complementary bottom-entry rails."""
    from .xyz_ports import _module
    from .recipe_cartridge import assembly_shapes
    from .access import AccessKernel as A
    a,aa=_module(first); b,bb=_module(second)
    if axis not in ('x','y') or not all(hasattr(s,'side_rails') for s in (a,b)):
        raise ValueError('Richiesti box con guide laterali lungo X o Y')
    if abs(a.clearance-b.clearance)>1e-8:raise ValueError('Giochi differenti')
    left,right=('right','left') if axis=='x' else ('top','bottom')
    ar=sorted((r for r in a.side_rails or [] if r.side==left),key=lambda r:r.offset)
    br=sorted((r for r in b.side_rails or [] if r.side==right),key=lambda r:r.offset)
    if not ar or len(ar)!=len(br) or len({r.role for r in ar})!=1:raise ValueError('Guide complementari mancanti o direzioni miste')
    delta=ar[0].offset-br[0].offset
    for u,v in zip(ar,br):
        if ({u.role,v.role}!={'male','female'} or u.insertion!='bottom' or v.insertion!='bottom' or u.style!=v.style or u.retainer_diameter or v.retainer_diameter or any(abs(getattr(u,k)-getattr(v,k))>1e-8 for k in ('width','depth','height','z')) or (u.style=='dovetail' and abs(u.flare-v.flare)>1e-8) or abs(u.offset-v.offset-delta)>1e-8):
            raise ValueError('Guide laterali non compatibili')
    off=((a.width+b.width)/2+a.clearance,delta,0) if axis=='x' else (delta,(a.length+b.length)/2+a.clearance,0)
    sa=assembly_shapes(aa);sb=assembly_shapes(bb)
    direction=1 if ar[0].role=='male' else -1
    travel=max(1, max(s.BoundingBox().zmax for s in sa)-min(s.BoundingBox().zmin for s in sb) if direction>0 else max(s.BoundingBox().zmax for s in sb)-min(s.BoundingBox().zmin for s in sa))+1
    distances=sorted({0.,.25,.5,1.,*[travel*i/8 for i in range(9)]})
    for dist in distances:
        for fixed in sa:
            for moving in sb:A.free(fixed,moving.translate((off[0],off[1],direction*dist)),'accoppiamento guide laterali')
    return {'offset':list(off),'axis':axis,'samples':len(distances),'mechanical_only':True,'insertion_direction_z':direction}
