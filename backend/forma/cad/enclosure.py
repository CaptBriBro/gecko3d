"""Reusable manufacturing recipes, all coordinates in millimetres, Z up."""
from uuid import NAMESPACE_URL, uuid5
from ..domain.parametric import BodyTimeline
from .model import create
from .rounded_box import RoundedBox as R

class EnclosureRecipe:
    def __init__(self, project_id, role, name, width, length, height, position, color, corner_radius=0):
        self.key=f'{project_id}/enclosure/{role}'
        self.object=create('parametric',{},position,name)
        self.object.update(id=str(uuid5(NAMESPACE_URL,self.key)),color=color,generated_group='enclosure',generated_role=role)
        self.timeline={'profile':R.profile(width,length,corner_radius),'height':height,'features':[]}

    def feature(self, key, kind, **kwargs):
        self.timeline['features'].append(dict(id='auto-'+str(uuid5(NAMESPACE_URL,self.key+'/'+key)),kind=kind,enabled=True,label=kwargs.pop('label',None),**kwargs))

    def box(self,key,operation,x,y,z,w,l,h,label=None):
        self.feature(key,'box_'+operation,x=x,y=y,z=z,width=w,length=l,height=h,label=label)

    def rounded_box(self,key,operation,z,w,l,h,radius,label=None):
        if radius:
            self.feature(key,'oriented_extrude_'+operation,section=dict(plane=dict(origin=(0,0,z)),profile=R.profile(w,l,radius)),height=h,label=label)
        else:
            self.box(key,operation,0,0,z,w,l,h,label=label)

    def cylinder(self,key,operation,x,y,z,d,h,label=None):
        self.feature(key,'cylinder_'+operation,x=x,y=y,z=z,diameter=d,height=h,label=label)

    def finish(self, previous=None):
        if previous:
            # Keep separately authored steps; generated dimensions are recalculated.
            self.timeline['features'].extend(f for f in previous.get('timeline',{}).get('features',[]) if not f['id'].startswith('auto-'))
            self.object['cuts']=list(previous.get('cuts',[]))
        self.object['timeline']=BodyTimeline.model_validate(self.timeline).model_dump(mode='json')
        return self.object
