"""Nominal assembled gasket and port closures; no elasticity or sealing claim."""
from .rounded_box import RoundedBox as R
from .parametric import TimelineKernel as T
from .mechanisms import MechanismKernel as M
from .joints import JointKernel as J
from .access import AccessKernel as A
from ..domain.parametric import BodyTimeline

WEB=.8
EPS=.02

def ring_profile(w,l,r,outer,inner):
    def loop(inset,prefix):
        W,L=w-2*inset,l-2*inset
        if min(W,L)<2*WEB:raise ValueError('Guarnizione: contorno interno troppo piccolo')
        p=R.profile(W,L,max(0,r-inset))
        if p['kind']=='mixed':return [{**e,'id':prefix+e['id']} for e in p['entities']]
        pts=[(-W/2,-L/2),(W/2,-L/2),(W/2,L/2),(-W/2,L/2)]
        return [dict(kind='segment',id=prefix+str(i),start=a,end=pts[(i+1)%4]) for i,a in enumerate(pts)]
    if outer<0 or inner<=outer:raise ValueError('Guarnizione: offset incompatibili')
    return dict(kind='mixed',entities=loop(outer,'o'),holes=[loop(inner,'i')])

def cut_groove(s,body,cover,w,l,r,z):
    """Body and cover timelines in local axes. z is seating plane on body.
    Gasket is modeled at assembled height, flush, not free/compressed physics.
    """
    width,depth,g=s.seal_width,s.seal_depth,s.seal_clearance
    a=s.seal_inset-width/2;b=s.seal_inset+width/2
    if width-2*g<WEB or a<WEB:raise ValueError('Guarnizione: bordo o sezione insufficiente')
    guard=ring_profile(w,l,r,a-WEB,b+WEB)
    prof=ring_profile(w,l,r,a,b)
    def shape(p,h):return T.build(dict(profile=p,height=h))
    raw=T.build(body['timeline']);lid=T.build(cover['timeline'])
    try:J.require_material(raw,shape(guard,depth+WEB).translate((0,0,z-depth-WEB)),'Battuta guarnizione')
    except ValueError as exc:raise ValueError(f'Guarnizione: nessuna battuta piena a Distanza bordo={s.seal_inset:g} mm (larghezza {width:g}, prof. {depth:g} mm). Sposta la gola sulla battuta sotto il coperchio/lastra o riduci Larghezza/Profondità gola.') from exc
    try:J.require_material(lid,shape(guard,min(WEB,cover['timeline']['height'])),'Contatto coperchio guarnizione')
    except ValueError as exc:raise ValueError(f'Guarnizione: il coperchio/lastra non copre la gola a Distanza bordo={s.seal_inset:g} mm. Aumenta Distanza bordo o riduci Larghezza gola.') from exc
    fs=body['timeline']['features'];fs.append(dict(kind='oriented_extrude_cut',section=dict(plane=dict(origin=(0,0,z-depth)),profile=prof),height=depth+EPS,label='Gola guarnizione integrata'))
    body['timeline']=BodyTimeline.model_validate(body['timeline']).model_dump(mode='json');T.build(body['timeline'])
    p=ring_profile(w,l,r,a+g,b-g)
    seal=M.body('Guarnizione in posa nominale',p,depth,position=(0,0,z-depth))
    seal.update(mechanical_role='gasket',color='#29966b',assembly_pose={'position':[0,0,z-depth],'rotation':[0,0,0]})
    return seal

def append_seal(s,rows,ro):
    if not s.seal_width:return
    if s.layout!='assembly':raise ValueError('Guarnizione integrata: scegliere posa assembly')
    if getattr(s,'style',None) not in (None,'flange','recess_adjustable','panel_frame'):
        raise ValueError('Guarnizione: usare flangia, incasso regolabile o cornice')
    roles={o['mechanical_role']:o for o in rows};body=roles['body'];cover=roles.get('panel',roles['lid']);z=cover['assembly_pose']['position'][2]
    seal=cut_groove(s,body,cover,s.width,s.length,ro,z)
    for o in rows:A.free(A.shape(o),A.shape(seal),'guarnizione e componente')
    rows.append(seal)

def countersink_existing(cover,diameter,depth,labels,stable_id=None):
    """Enlarge only identified existing through-holes, preserving their IDs."""
    if not diameter:return
    fs=cover['timeline']['features'];holes=[f for f in fs if f['kind']=='cylinder_cut' and (f.get('label') or '').startswith(labels)]
    if not holes:raise ValueError('Svasatura: nessun foro vite del coperchio disponibile')
    top=cover['timeline']['height']
    if top-depth<WEB:raise ValueError('Svasatura: spessore residuo insufficiente')
    for i,f in enumerate(holes):
        x,y,bore=f['x'],f['y'],f['diameter']
        if diameter<=bore:raise ValueError('Svasatura: diametro testa deve superare il foro vite')
        raw=T.build(cover['timeline']);z=top-depth-WEB;h=depth+WEB
        outer=J.cylinder(x,y,z,diameter+2*WEB,h);inner=J.cylinder(x,y,z,bore,h)
        J.require_material(raw,outer.cut(inner),'Materiale intorno alla svasatura')
        slope=(diameter-bore)/(2*depth)
        feature=dict(kind='loft_cut',ruled=True,sections=[dict(plane=dict(origin=(x,y,top-depth)),profile=M.circle(bore/2)),dict(plane=dict(origin=(x,y,top+EPS)),profile=M.circle(diameter/2+slope*EPS))],label='Svasatura vite coperchio')
        if stable_id:feature['id']=stable_id(i)
        fs.append(feature)
    cover['timeline']=BodyTimeline.model_validate(cover['timeline']).model_dump(mode='json');T.build(cover['timeline'])
