"""Conservative planar geometric descriptors, with legacy compatibility."""
import json
from copy import deepcopy
import cadquery as cq
import pytest
from forma.cad.faces import FaceKernel
from forma.domain.face import FacePick, FaceReference
from forma.cad.bpy_bridge import Bridge

POSE={'position':[0,0,0],'rotation':[0,0,0]}

def box(x,y,z,dx,dy,dz):
    return cq.Solid.makeBox(dx,dy,dz,cq.Vector(x,y,z))

def base(width=20):
    return box(-10,-5,0,width,10,2)

def boss_shape(width=20):
    return base(width).fuse(box(-7,-2,2,4,4,2)).clean()

def capture(shape,point=(-5,0,4),normal=(0,0,1),x_dir=(1,0,0)):
    return FaceKernel.make_reference(shape,POSE,FacePick(point=point,normal=normal,x_dir=x_dir))

def test_local_anchor_survives_remote_extension():
    original=boss_shape();ref=capture(original)
    assert ref.anchor.uv==pytest.approx((.5,.5))
    changed=boss_shape(30)
    assert FaceKernel.resolve(changed,ref).origin.toTuple()==pytest.approx((-5,0,4))
    legacy=FaceReference.model_validate(ref.model_dump(exclude={'anchor'}))
    with pytest.raises(ValueError):FaceKernel.resolve(changed,legacy)

def test_local_anchor_tracks_resized_face():
    ref=capture(boss_shape(),(-6,1,4))
    changed=base().fuse(box(-7,-2,2,6,6,2)).clean()
    assert FaceKernel.resolve(changed,ref).origin.toTuple()==pytest.approx((-5.5,2.5,4))

def test_topological_split_rejected():
    ref=capture(boss_shape())
    changed=base().fuse(box(-7,-2,2,1.8,4,2),box(-4.8,-2,2,1.8,4,2)).clean()
    with pytest.raises(ValueError,match='ambiguo'):FaceKernel.resolve(changed,ref)

def test_missing_face_rejected():
    with pytest.raises(ValueError,match='mancante'):FaceKernel.resolve(base(),capture(boss_shape()))

def test_changed_boundary_rejected():
    ref=capture(boss_shape())
    changed=boss_shape().cut(cq.Solid.makeCylinder(.4,2,cq.Vector(-6,0,2))).clean()
    with pytest.raises(ValueError,match='modificata'):FaceKernel.resolve(changed,ref)

def test_anchor_inside_hole_rejected():
    def holed(x):return base().cut(cq.Solid.makeCylinder(.5,2,cq.Vector(x,0,0))).clean()
    ref=capture(holed(3),(0,0,2))
    assert ref.anchor.inner_edges==(('CIRCLE',),)
    with pytest.raises(ValueError,match='fuori dalla faccia'):FaceKernel.resolve(holed(0),ref)

def test_round_trip_json():
    ref=capture(boss_shape());parsed=FaceReference.model_validate_json(ref.model_dump_json())
    assert parsed==ref
    assert FaceKernel.resolve(boss_shape(),parsed).origin.toTuple()==pytest.approx((-5,0,4))

@pytest.mark.parametrize('bad',[{'version':2},{'uv':[-.1,.5]},{'footprint':[.5,.4,0,1]},{'inner_edges':[[]]}])
def test_invalid_descriptor_rejected(bad):
    data=capture(boss_shape()).model_dump(mode='json');data['anchor'].update(bad)
    with pytest.raises(ValueError):FaceReference.model_validate(data)

def test_legacy_reference_remains_legacy():
    ref=FaceReference(fractions=(.5,.5,1),normal=(0,0,1),x_dir=(1,0,0))
    assert ref.anchor is None
    assert FaceKernel.resolve(base(),ref).origin.toTuple()==pytest.approx((0,0,2))

def test_no_match_for_disjoint_replacement():
    ref=capture(boss_shape())
    other=base().fuse(box(3,-2,2,4,4,2)).clean()
    with pytest.raises(ValueError,match='mancante'):FaceKernel.resolve(other,ref)

def test_non_axis_frame():
    shape=base().rotate((0,0,0),(0,1,0),30)
    import math
    n=(.5,0,math.sqrt(3)/2);x=(math.sqrt(3)/2,0,-.5)
    p=tuple(2*v for v in n)
    ref=capture(shape,p,n,x)
    assert FaceKernel.resolve(shape,ref).origin.toTuple()==pytest.approx(p)

def test_shared_python_timeline_serializes_anchor():
    bridge=Bridge([], '');cad=bridge.install()['cad']
    body=cad.parametric(dict(kind='rectangle',width=20,length=10),height=2)
    cad.advanced_cad(body,dict(kind='oriented_extrude_cut',section=dict(profile=dict(kind='circle',radius=1)),height=2),face=dict(point=(0,0,2),normal=(0,0,1)))
    f=bridge.export()['objects'][0]['timeline']['features'][0]
    assert f['face_reference']['anchor']['version']==1
    from forma.cad.parametric import TimelineKernel
    shape=TimelineKernel.build(json.loads(json.dumps(bridge.export()['objects'][0]['timeline'])))
    assert shape.isValid()
    import math
    assert shape.Volume()==pytest.approx(400-2*math.pi)
