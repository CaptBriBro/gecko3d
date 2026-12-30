from math import hypot, sin, cos, radians
from ..domain.models import Project
from .erc import ERCService

class CircuitService:
    @staticmethod
    def pin_position(i,p):
        a=radians(i.rotation);return [i.x+p.x*cos(a)-p.y*sin(a),i.y+p.x*sin(a)+p.y*cos(a)]
    def analyze(self,p: Project):
        cs={c.id:c for c in p.components}; ins={i.id:i for i in p.instances}; warnings=[]; wires=[]
        warnings=[{k:i[k] for k in ('severity','message')} for i in ERCService().check(p)['issues']]
        for n in p.nets:
            pins=[];coords=[]
            for e in n.endpoints:
                i=ins[e.instance_id];pin=next(x for x in cs[i.component_id].pins if x.number==e.pin);pins.append(pin);coords.append(self.pin_position(i,pin))
            if p.method=='perfboard' and any(abs(v/2.54-round(v/2.54))>.12 for xy in coords for v in xy):warnings.append({'severity':'warning','message':f'{n.name}: pin non allineati alla griglia 2,54 mm.'})
            # Star-shaped conceptual connection, not autorouting.
            for dest in coords[1:]:
                a=coords[0];b=dest;length=hypot(a[0]-b[0],a[1]-b[1]);wires.append({'net':n.name,'color':n.color,'points':[a,[b[0],a[1]],b] if p.method=='pcb' else [a,b],'estimated_length_mm':round((abs(a[0]-b[0])+abs(a[1]-b[1])) if p.method=='pcb' else length*1.25,2)})
        return {'warnings':warnings,'wires':wires,'method':p.method,'note':'Connessioni concettuali, non routing PCB; ERC nominale. Lunghezze jumper indicative.'}
