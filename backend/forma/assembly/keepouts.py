"""Conservative component-to-keepout checks, not an RF simulation."""
from math import cos,sin,radians
from ..services.collisions import CollisionService

class KeepoutChecker:
    def warnings(self,project,z,mounts=None):
        cs={c.id:c for c in project.components};out=[];mounts=mounts or {}
        for i in project.instances:
            a=radians(i.rotation);co,si=cos(a),sin(a)
            for k in cs[i.component_id].keepouts:
                x=i.x+k.x*co-k.y*si;y=i.y+k.x*si+k.y*co
                w,l=(k.width,k.length) if i.rotation in (0,180) else (k.length,k.width)
                b=(x-w/2,y-l/2,mounts.get(i.id,z)+k.bottom,x+w/2,y+l/2,mounts.get(i.id,z)+k.bottom+k.height)
                for j in project.instances:
                    if j.id!=i.id and CollisionService.overlaps(b,CollisionService.envelope(j,cs[j.component_id],mounts.get(j.id,z))):
                        out.append(f'{i.label} · {k.name}: zona {k.kind} potenzialmente occupata da {j.label}.')
        return out
