"""Shared Python API creates a feature anchored to a raised planar face."""
def build(cad):
    body=cad.parametric(dict(kind='rectangle',width=20,length=10),height=2,
        features=[dict(kind='box_add',x=-5,y=0,z=2,width=4,length=4,height=2)])
    cad.advanced_cad(body,dict(kind='oriented_extrude_cut',
        section=dict(profile=dict(kind='circle',radius=.5)),height=2),
        face=dict(point=(-5,0,4),normal=(0,0,1),x_dir=(1,0,0)))
    return body
