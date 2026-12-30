from ..domain.joints import JointResult
from ..cad.joints import JointKernel
from ..cad.parametric import TimelineKernel
from math import hypot
from uuid import uuid4

class JointService:
    def generate(self,request,tag=None):
        p,s=request.project,request.settings
        objs={o['id']:o for o in p.cad_objects}
        if s.lower_id not in objs or s.upper_id not in objs:raise ValueError('Corpo non trovato.')
        if s.lower_id==s.upper_id:raise ValueError('Seleziona due pezzi diversi.')
        a,b=map(JointKernel.prepare,(objs[s.lower_id],objs[s.upper_id]))
        root=s.replace_joint_id or 'joint-'+(tag or str(uuid4()))
        if s.replace_joint_id:
            prefix=root+'-'
            owners={o['id'] for o in p.cad_objects if any(f['id'].startswith(prefix) for f in o.get('timeline',{}).get('features',[]))}
            if owners!={a['id'],b['id']}:raise ValueError('La giunzione appartiene a un’altra coppia o è incompleta.')
            def indices(o,roles):
                fs=[f for f in o['timeline']['features'] if f['id'].startswith(prefix)]
                result={f['id'].removeprefix(prefix).rsplit('-',1)[0] for f in fs if f['id'].rsplit('-',1)[-1] in roles}
                if len(result)!=len(fs):raise ValueError('Lavorazioni della giunzione incoerenti.')
                return result
            if indices(a,{'male','pilot'})!=indices(b,{'female','hole'}):raise ValueError('La giunzione è incompleta.')
            for o in (a,b):o['timeline']['features']=[f for f in o['timeline']['features'] if not f['id'].startswith(prefix)]
        if s.automatic:
            if not a.get('timeline') or not b.get('timeline'):raise ValueError('Usa due corpi parametrici.')
            ba,bb=[TimelineKernel.build(o['timeline']).BoundingBox() for o in (a,b)]
            x0,x1=max(ba.xmin,bb.xmin),min(ba.xmax,bb.xmax);y0,y1=max(ba.ymin,bb.ymin),min(ba.ymax,bb.ymax)
            if x1<=x0 or y1<=y0:raise ValueError('Nessuna superficie locale comune.')
            found=[];z=0
            spacing=(hypot(s.width,s.length) if s.kind in ('tongue','trapezoid') else s.diameter)+2*s.clearance+1
            candidates=[(u,v) for u in (.25,.75,.5,.125,.875) for v in (.25,.75,.5,.125,.875)]
            if s.count==1:
                candidates=[(.5,.5)]+[c for c in candidates if c!=(.5,.5)]
            for u,v in candidates:
                x,y=x0+u*(x1-x0),y0+v*(y1-y0)
                if any(hypot(x-p,y-q)<spacing for p,q in found):continue
                try:aa,bbb,z=JointKernel.build(a,b,s.model_copy(update={'x':x,'y':y}),root+'-'+str(len(found)))
                except ValueError:continue
                a,b=aa,bbb;found.append((x,y))
                if len(found)==s.count:break
            if len(found)<s.count:raise ValueError('Materiale insufficiente per tutte le giunzioni richieste.')
        else:a,b,z=JointKernel.build(a,b,s,root+'-0')
        a.setdefault('joint_recipes',{})[root]=s.model_dump(mode='json',exclude={'replace_joint_id'})
        changed={a['id']:a,b['id']:b}
        notes=['Pezzi indipendenti, coordinate locali XY allineate e Z del superiore = altezza nominale del corpo inferiore.', 'Verificare il gioco e la resistenza con la stampante reale. Le posizioni di stampa non vengono alterate.']
        if s.automatic:notes.append(f'{s.count} giunzioni posizionate automaticamente sulle superfici comuni.')
        if s.kind=='screw':notes.append('Foro pilota indicativo per vite autofilettante, senza filettatura modellata: verificare la vite reale.')
        else:notes.append('Incastro di centraggio lungo Z, senza ritenzione assiale o elasticità: serve un fissaggio supplementare se richiesto.')
        return JointResult(objects=[changed.get(o['id'],o) for o in p.cad_objects],joint_id=root,assembly_offset_z=z,warnings=notes)
