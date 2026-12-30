"""Component-component checks: exact for valid STEP pairs, conservative otherwise."""
from ..domain.assets import Collision
from ..domain.models import Project

class CollisionService:
    EPS=.00001
    @staticmethod
    def envelope(i,c,z):
        w,l=(c.width,c.length) if i.rotation in (0,180) else (c.length,c.width)
        return (i.x-w/2,i.y-l/2,z,i.x+w/2,i.y+l/2,z+c.height)
    @staticmethod
    def overlaps(a,b):return all(min(a[k+3],b[k+3])-max(a[k],b[k])>1e-6 for k in range(3))
    def check(self,project:Project,z,shapes,mounts=None):
        cs={c.id:c for c in project.components};out=[];instances=project.instances;budget=40;mounts=mounts or {}
        for idx,a in enumerate(instances):
            for b in instances[idx+1:]:
                ca,cb=cs[a.component_id],cs[b.component_id]
                if not self.overlaps(self.envelope(a,ca,mounts.get(a.id,z)),self.envelope(b,cb,mounts.get(b.id,z))):continue
                title=f'{a.label} / {b.label}'
                if a.id in shapes and b.id in shapes and budget>0:
                    work=len(shapes[a.id].Solids())*len(shapes[b.id].Solids())
                    if work>budget:
                        out.append(Collision(first=a.id,second=b.id,status='possible',method='envelope',message=title+': controllo B-rep troppo complesso.'));continue
                    budget-=work
                    try:
                        # Shapes may be compounds; intersect pairwise solids to avoid boolean ambiguity.
                        volume=sum(x.intersect(y).Volume() for x in shapes[a.id].Solids() for y in shapes[b.id].Solids())
                        status='intersection' if volume>self.EPS else 'clear'
                        out.append(Collision(first=a.id,second=b.id,status=status,method='BRep',volume_mm3=volume,message=title+(': interferenza volumetrica' if status=='intersection' else ': ingombri sovrapposti ma solidi senza compenetrazione')));continue
                    except Exception:pass
                out.append(Collision(first=a.id,second=b.id,status='possible',method='envelope',message=title+': possibile interferenza; controllo B-rep non disponibile o limite raggiunto.'))
        return out
