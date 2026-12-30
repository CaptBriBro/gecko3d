from math import pi
import pytest
from forma.cad.geometry import solid, build
from forma.cad.model import create
from forma.cad.parametric import TimelineKernel
from forma.services.cad import CadService


def data(features=(), height=4):
    return dict(profile=dict(kind='rectangle',width=30,length=20),height=height,features=list(features))

def test_exact_circle():
    s=TimelineKernel.build(dict(profile=dict(kind='circle',radius=3),height=5))
    assert s.Volume()==pytest.approx(pi*9*5)

def test_rebuild_hole_and_suppression():
    hole=dict(id='h',kind='hole',diameter=4,through=True)
    assert TimelineKernel.build(data([hole])).Volume()==pytest.approx(2400-16*pi)
    assert TimelineKernel.build(data([hole],8)).Volume()==pytest.approx(4800-32*pi)
    assert TimelineKernel.build(data([{**hole,'enabled':False}])).Volume()==pytest.approx(2400)

def test_pocket_boss_and_hole_order():
    pocket=dict(id='p',kind='pocket',x=-6,width=5,length=4,depth=1)
    boss=dict(id='b',kind='boss',x=6,diameter=6,height=3)
    hole=dict(id='h',kind='hole',x=6,diameter=2,through=True)
    assert TimelineKernel.build(data([pocket,boss,hole])).Volume()==pytest.approx(2400-20+27*pi-7*pi)

@pytest.mark.parametrize('feature',[dict(kind='fillet',radius=1,edges='vertical'),dict(kind='chamfer',distance=.5,edges='top')])
def test_edge_features(feature):
    assert 0<TimelineKernel.build(data([feature])).Volume()<2400

def test_invalid_features_fail_loudly():
    with pytest.raises(ValueError,match='Lavorazione 1'):
        TimelineKernel.build(data([dict(kind='hole',x=100)]))
    with pytest.raises(ValueError,match='Lavorazione 1'):
        TimelineKernel.build(data([dict(kind='boss',x=100)]))
    with pytest.raises(ValueError,match='auto-intersecante'):
        TimelineKernel.build(dict(profile=dict(kind='polygon',points=[[0,0],[2,2],[0,2],[2,0]]),height=1))

def test_mesh_export_and_transform():
    o=create('parametric',location=(1,2,3));o['timeline']=data([dict(kind='hole')]);r=build([o]);assert not r['errors'] and len(r['meshes'])==1
    assert solid(o,{o['id']:o},{}).BoundingBox().zmin==pytest.approx(3)
    assert len(CadService().export([o],[o['id']],'step'))>500

def test_order_changes_geometry():
    boss=dict(id='boss',kind='boss',diameter=8,height=4)
    hole=dict(id='hole',kind='hole',diameter=2,through=False,depth=1)
    a=TimelineKernel.build(data([boss,hole]));b=TimelineKernel.build(data([hole,boss]))
    # Boss after hole bridges the opening at the original top; geometry differs at the top.
    assert a.isValid() and b.isValid()
    assert a.BoundingBox().zmax==pytest.approx(8)
    assert b.BoundingBox().zmax==pytest.approx(8)
    assert abs(a.Volume()-b.Volume())>0.0001

def test_python_example_and_project_roundtrip():
    from pathlib import Path
    from forma.cad.bpy_bridge import Bridge
    from forma.domain.models import Project
    bridge=Bridge([], '')
    scope=bridge.install()
    source=Path(__file__).resolve().parents[1]/'forma/cad/examples/parametric_support.py'
    exec(compile(source.read_text(), str(source), 'exec'), scope, scope)
    objects=bridge.export()['objects']
    assert len(objects)==1 and len(objects[0]['timeline']['features'])==5
    p=Project(name='test',cad_objects=objects)
    loaded=Project.model_validate_json(p.model_dump_json())
    assert loaded.cad_objects==p.cad_objects
    r=build(loaded.cad_objects)
    assert len(r['meshes'])==1 and not r['errors']

def test_oversized_fillet_and_chamfer_clear_message():
    small=lambda feats: dict(profile=dict(kind='rectangle',width=2,length=3.5),height=3,features=list(feats))
    with pytest.raises(ValueError,match='Raccordo troppo grande') as exc_info:
        TimelineKernel.build(small([dict(kind='fillet',radius=1,edges='vertical')]))
    assert 'BRep_API' not in str(exc_info.value)
    ok_fillet=TimelineKernel.build(small([dict(kind='fillet',radius=0.4,edges='vertical')]))
    assert ok_fillet.isValid() and 0<ok_fillet.Volume()<2*3.5*3

    with pytest.raises(ValueError,match='Smusso troppo grande') as exc_info2:
        TimelineKernel.build(small([dict(kind='chamfer',distance=1.5,edges='top')]))
    assert 'BRep_API' not in str(exc_info2.value)
    ok_chamfer=TimelineKernel.build(small([dict(kind='chamfer',distance=0.3,edges='top')]))
    assert ok_chamfer.isValid() and 0<ok_chamfer.Volume()<2*3.5*3

def test_shaft_bore_through_shelled_box():
    tl=dict(
        profile=dict(kind='rectangle',x=0,y=0,width=50,length=50),
        height=20,
        features=[
            dict(kind='shell',thickness=4,opening='+Z'),
            dict(kind='chamfer',distance=0.5,edges='top'),
            dict(kind='shaft_bore',shape='hex',x=0,y=0,diameter=5,clearance=0,angle=0),
        ]
    )
    solid=TimelineKernel.build(tl)
    assert solid.isValid() and solid.Volume()>0

@pytest.mark.parametrize('face', ['+Z', '-Z', '+X', '-X', '+Y', '-Y'])
def test_pocket_and_hole_all_faces_on_solid_box(face):
    base_vol = TimelineKernel.build(data([], height=16)).Volume()
    pocket_solid = TimelineKernel.build(data([dict(kind='pocket', face=face, x=0, y=0, width=8, length=6, depth=2, through=False)], height=16))
    assert pocket_solid.isValid()
    assert pocket_solid.Volume() == pytest.approx(base_vol - 8 * 6 * 2, rel=1e-4)

    hole_solid = TimelineKernel.build(data([dict(kind='hole', face=face, x=0, y=0, diameter=4, through=False, depth=2)], height=16))
    assert hole_solid.isValid()
    assert hole_solid.Volume() == pytest.approx(base_vol - pi * 4 * 2, rel=1e-4)

@pytest.mark.parametrize('face', ['+X', '-X', '+Y', '-Y', '-Z'])
def test_pocket_hole_shaft_on_shelled_box_walls(face):
    shelled = lambda extra: dict(
        profile=dict(kind='rectangle', x=0, y=0, width=51.5, length=50),
        height=20,
        features=[dict(kind='shell', thickness=4, opening='+Z'), *extra],
    )
    base_vol = TimelineKernel.build(shelled([])).Volume()
    p = TimelineKernel.build(shelled([dict(kind='pocket', face=face, x=0, y=0, width=8, length=10, depth=2, through=False)]))
    assert p.isValid() and p.Volume() == pytest.approx(base_vol - 8 * 10 * 2, rel=1e-4)

    h = TimelineKernel.build(shelled([dict(kind='hole', face=face, x=0, y=0, diameter=5, through=True)]))
    assert h.isValid() and h.Volume() < base_vol - 50

    s = TimelineKernel.build(shelled([dict(kind='shaft_bore', face=face, shape='d', x=0, y=0, diameter=6, flat_depth=1, blind_depth=3)]))
    assert s.isValid() and s.Volume() < base_vol - 20

def test_pocket_on_shelled_box_rim_and_cavity_error():
    shelled = lambda extra: dict(
        profile=dict(kind='rectangle', x=0, y=0, width=51.5, length=50),
        height=20,
        features=[dict(kind='shell', thickness=4, opening='+Z'), *extra],
    )
    base_vol = TimelineKernel.build(shelled([])).Volume()
    # Rim extends from x=21.75 to x=25.75: pocket centered at x=23.75 with width=4 fits completely on the rim.
    rim = TimelineKernel.build(shelled([dict(kind='pocket', face='+Z', x=23.75, y=0, width=4, length=10, depth=2, through=False)]))
    assert rim.isValid() and rim.Volume() == pytest.approx(base_vol - 4 * 10 * 2, rel=1e-4)
    # Pocket overlapping half rim and half cavity also works cleanly.
    partial = TimelineKernel.build(shelled([dict(kind='pocket', face='+Z', x=21.75, y=0, width=8, length=10, depth=2, through=False)]))
    assert partial.isValid() and partial.Volume() == pytest.approx(base_vol - 4 * 10 * 2, rel=1e-4)
    # Pocket completely inside the hollow cavity with depth=2 fails with a helpful message.
    with pytest.raises(ValueError, match='Passante'):
        TimelineKernel.build(shelled([dict(kind='pocket', face='+Z', x=10, y=0, width=8, length=10, depth=2, through=False)]))

def test_symmetric_holes_pockets_and_shaft_bores():
    base_vol = TimelineKernel.build(data([], height=10)).Volume()
    # 4 symmetric through holes at (±10, ±6)
    h4 = TimelineKernel.build(data([dict(kind='hole', x=10, y=6, diameter=4, through=True, mirror_x=True, mirror_y=True)], height=10))
    assert h4.isValid() and h4.Volume() == pytest.approx(base_vol - 4 * pi * 4 * 10, rel=1e-4)
    # 2 symmetric blind pockets on +X wall at (±10, 0)
    p2 = TimelineKernel.build(data([dict(kind='pocket', face='+X', x=5, y=0, width=4, length=4, depth=2, through=False, mirror_x=True, mirror_y=True)], height=10))
    # y=0 deduplicates, so exactly 2 pockets cut!
    assert p2.isValid() and p2.Volume() == pytest.approx(base_vol - 2 * 4 * 4 * 2, rel=1e-4)
    # Center (0,0) with mirror_x & mirror_y deduplicates to 1 cut
    h1 = TimelineKernel.build(data([dict(kind='hole', x=0, y=0, diameter=4, through=True, mirror_x=True, mirror_y=True)], height=10))
    assert h1.isValid() and h1.Volume() == pytest.approx(base_vol - pi * 4 * 10, rel=1e-4)
    # 4 symmetric face fasteners (magnets) on a solid block
    from forma.cad.faces import FaceKernel
    from forma.domain.face import FacePick
    from forma.domain.parametric import FaceFastenerFeature
    block = TimelineKernel.build(dict(profile=dict(kind='rectangle', x=0, y=0, width=40, length=40), height=10, features=[]))
    obj = dict(id='b1', name='B', type='parametric', params={}, position=[0,0,0], rotation=[0,0,0], scale=[1,1,1], color='#888', visible=True, cuts=[])
    ref = FaceKernel.make_reference(block, obj, FacePick(point=(0, 0, 10), normal=(0, 0, 1), x_dir=(1, 0, 0)))
    ff = FaceFastenerFeature(id='m1', reference=ref, style='magnet_round', x=12, y=12, diameter=6, depth=2, clearance=0, backing=0.8, mirror_x=True, mirror_y=True)
    m4 = FaceKernel.apply(block, ff)
    assert m4.isValid() and m4.Volume() == pytest.approx(block.Volume() - 4 * pi * 9 * 2, rel=1e-4)

def test_nested_double_and_triple_pocket():
    # Outer 25x45x1 + middle 8x6x1 + inner 4x3x1 stacked cleanly on +Z
    tl = dict(
        profile=dict(kind='rectangle', x=0, y=0, width=61.5, length=55),
        height=20,
        features=[
            dict(kind='pocket', face='+Z', x=0, y=0, width=25, length=45, depth=1, through=False),
            dict(kind='pocket', face='+Z', x=0, y=0, width=8, length=6, depth=1, through=False),
            dict(kind='pocket', face='+Z', x=0, y=0, width=4, length=3, depth=1, through=False),
        ],
    )
    solid = TimelineKernel.build(tl)
    expected = 61.5 * 55 * 20 - (25 * 45 * 1 + 8 * 6 * 1 + 4 * 3 * 1)
    assert solid.isValid() and solid.Volume() == pytest.approx(expected, rel=1e-4)
    # Also works on side wall +X
    tl_x = dict(
        profile=dict(kind='rectangle', x=0, y=0, width=30, length=40),
        height=20,
        features=[
            dict(kind='pocket', face='+X', x=0, y=0, width=20, length=12, depth=1, through=False),
            dict(kind='pocket', face='+X', x=0, y=0, width=8, length=6, depth=1, through=False),
        ],
    )
    sx = TimelineKernel.build(tl_x)
    assert sx.isValid() and sx.Volume() == pytest.approx(30 * 40 * 20 - (20 * 12 + 8 * 6), rel=1e-4)

def test_boss_inside_pocket_fuses_cleanly():
    tl = dict(
        profile=dict(kind='rectangle', x=0, y=0, width=57.5, length=55),
        height=17,
        features=[
            dict(kind='hole', face='+Z', x=0, y=0, diameter=2.2, through=False, depth=2),
            dict(kind='pocket', face='+Z', x=0, y=0, width=25, length=45, depth=1, through=False),
            dict(kind='boss', x=0, y=0, diameter=7, height=4),
        ],
    )
    solid = TimelineKernel.build(tl)
    assert solid.isValid() and len(solid.Solids()) == 1
    assert solid.BoundingBox().zmax == pytest.approx(20.0, rel=1e-3)

def test_boss_symmetric_and_side_face():
    tl = dict(
        profile=dict(kind='rectangle', x=0, y=0, width=40, length=40),
        height=10,
        features=[
            dict(kind='boss', face='+Z', x=12, y=12, diameter=6, height=5, mirror_x=True, mirror_y=True),
            dict(kind='boss', face='+X', x=0, y=0, diameter=6, height=4),
        ],
    )
    solid = TimelineKernel.build(tl)
    expected = 40 * 40 * 10 + 4 * pi * 9 * 5 + pi * 9 * 4
    assert solid.isValid() and len(solid.Solids()) == 1
    assert solid.Volume() == pytest.approx(expected, rel=1e-4)

def test_blind_shaft_bore_inside_pocket():
    tl = dict(
        profile=dict(kind='rectangle', x=0, y=0, width=40, length=40),
        height=12,
        features=[
            dict(kind='pocket', face='+Z', x=0, y=0, width=20, length=20, depth=2, through=False),
            dict(kind='shaft_bore', face='+Z', shape='hex', x=0, y=0, diameter=6, blind_depth=3),
        ],
    )
    solid = TimelineKernel.build(tl)
    assert solid.isValid() and len(solid.Solids()) == 1
    assert solid.Volume() < 40 * 40 * 12 - 20 * 20 * 2 - 20

def test_single_piece_face_joint():
    from forma.cad.faces import FaceKernel
    from forma.domain.face import FacePick
    from forma.domain.parametric import FaceJointFeature
    block = TimelineKernel.build(dict(profile=dict(kind='rectangle', x=0, y=0, width=40, length=40), height=14, features=[]))
    obj = dict(id='b1', name='B', type='parametric', params={}, position=[0,0,0], rotation=[0,0,0], scale=[1,1,1], color='#888', visible=True, cuts=[])
    ref = FaceKernel.make_reference(block, obj, FacePick(point=(20, 0, 7), normal=(1, 0, 0), x_dir=(0, 1, 0)))
    # Single peg (male) on +X face
    peg = FaceJointFeature(id='j1', reference=ref, role='a', style='peg', diameter=6, depth=4, backing=1)
    s_peg = TimelineKernel.apply(block, peg)
    assert s_peg.isValid() and s_peg.Volume() == pytest.approx(block.Volume() + pi * 9 * 4, rel=1e-4)
    # Single dovetail guide (male) on +X face
    dt_m = FaceJointFeature(id='j2', reference=ref, role='a', style='dovetail', width=12, length=8, depth=4, taper=0.65, backing=1)
    s_dt_m = TimelineKernel.apply(block, dt_m)
    assert s_dt_m.isValid() and s_dt_m.Volume() > block.Volume() + 50
    # Single dovetail slot (female) on +X face
    dt_f = FaceJointFeature(id='j3', reference=ref, role='b', style='dovetail', width=12, length=8, depth=4, taper=0.65, backing=1)
    s_dt_f = TimelineKernel.apply(block, dt_f)
    assert s_dt_f.isValid() and s_dt_f.Volume() < block.Volume() - 50

def test_shell_with_explicit_depth_and_after_bosses():
    # Shell with explicit depth=10 on 17 mm tall box leaves a 7 mm floor.
    s_depth = TimelineKernel.build(dict(
        profile=dict(kind='rectangle', x=0, y=0, width=57.5, length=55),
        height=17,
        features=[dict(kind='shell', thickness=2, opening='+Z', depth=10)],
    ))
    assert s_depth.isValid()
    expected = 57.5 * 55 * 17 - (53.5 * 51 * 10)
    assert s_depth.Volume() == pytest.approx(expected, rel=1e-4)

    # Shell after holes and 4 lateral bosses (previously failed with BRep_API: command not done).
    s_after = TimelineKernel.build(dict(
        profile=dict(kind='rectangle', x=0, y=0, width=57.5, length=55),
        height=17,
        features=[
            dict(kind='hole', face='+Z', x=10, y=10, diameter=2.2, through=False, depth=2, mirror_x=True, mirror_y=True),
            dict(kind='boss', face='+Y', x=-18, y=4, diameter=7, height=4, mirror_x=True, mirror_y=True),
            dict(kind='shell', thickness=1, opening='+Z'),
        ],
    ))
    assert s_after.isValid() and len(s_after.Solids()) == 1

def test_symmetric_single_piece_face_joint():
    from forma.cad.faces import FaceKernel
    from forma.domain.face import FacePick
    from forma.domain.parametric import FaceJointFeature
    block = TimelineKernel.build(dict(profile=dict(kind='rectangle', x=0, y=0, width=40, length=50), height=16, features=[]))
    obj = dict(id='b1', name='B', type='parametric', params={}, position=[0,0,0], rotation=[0,0,0], scale=[1,1,1], color='#888', visible=True, cuts=[])
    ref = FaceKernel.make_reference(block, obj, FacePick(point=(20, 12, 8), normal=(1, 0, 0), x_dir=(0, 1, 0)))
    # 2 symmetric pegs along U (Y) on +X face
    peg2 = FaceJointFeature(id='js1', reference=ref, role='a', style='peg', diameter=5, depth=3, backing=1, mirror_x=True, mirror_y=False)
    s2 = TimelineKernel.apply(block, peg2)
    assert s2.isValid() and s2.Volume() == pytest.approx(block.Volume() + 2 * pi * 6.25 * 3, rel=1e-4)
    # 4 symmetric pegs on +X face (offset from center in both Y and Z)
    ref4 = FaceKernel.make_reference(block, obj, FacePick(point=(20, 12, 12), normal=(1, 0, 0), x_dir=(0, 1, 0)))
    peg4 = FaceJointFeature(id='js2', reference=ref4, role='a', style='peg', diameter=4, depth=3, backing=1, mirror_x=True, mirror_y=True)
    s4 = TimelineKernel.apply(block, peg4)
    assert s4.isValid() and s4.Volume() == pytest.approx(block.Volume() + 4 * pi * 4 * 3, rel=1e-4)

def test_hole_and_boss_auto_align_after_explicit_depth_shell():
    # Putting shell(depth=5) FIRST automatically seats downstream blind holes and bosses onto the floor (z=12).
    tl = dict(
        profile=dict(kind='rectangle', x=0, y=0, width=57.5, length=55),
        height=17,
        features=[
            dict(kind='shell', thickness=1, opening='+Z', depth=5),
            dict(kind='hole', face='+Z', x=10, y=10, diameter=2.2, through=False, depth=2, mirror_x=True, mirror_y=True),
            dict(kind='boss', face='+Z', x=0, y=0, diameter=7, height=4),
        ],
    )
    solid = TimelineKernel.build(tl)
    assert solid.isValid() and len(solid.Solids()) == 1
    expected = (57.5 * 55 * 17) - (55.5 * 53 * 5) - (4 * pi * 1.1**2 * 2) + (pi * 3.5**2 * 4)
    assert solid.Volume() == pytest.approx(expected, rel=1e-4)
