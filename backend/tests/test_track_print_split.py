"""Print splitting of oversized track pieces for a chosen bed (command field ``bed``)."""
import numpy as np
import pytest

from forma.cad.track import run_command
from forma.cad.track.print_split import parse_bed, fit_on_bed, edge_points, frame_matrix
from forma.domain.track import TrackPath
from forma.cad.track.path import frames as path_frames


def _rot(angles):
    roll, pitch, yaw = np.radians(angles)
    cx, sx, cy, sy, cz, sz = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def _cut_faces(shape, origin, normal):
    out = []
    for f in shape.Faces():
        if f.geomType() != 'PLANE':
            continue
        n = np.array(f.normalAt().toTuple())
        c = np.array(f.Center().toTuple())
        if abs(abs(n @ normal) - 1) < 1e-6 and abs((c - origin) @ normal) < 1e-4:
            out.append(f)
    return out


def _outer_area(faces):
    import cadquery as cq
    return sum(cq.Face.makeFromWires(f.outerWire()).Area() for f in faces)


@pytest.fixture(scope='module')
def ramp():
    whole, _ = run_command(dict(kind='modular_track', family='train', piece='ramp_up_3', supports=False))
    parts, notes = run_command(dict(kind='modular_track', family='train', piece='ramp_up_3', supports=False,
                                    bed='256x256x256'))
    return whole, parts, notes


def test_bed_format_is_validated_in_italian():
    assert parse_bed(None) is None and parse_bed('') is None
    assert parse_bed(256) == (256., 256., 256.)
    assert parse_bed('180×180×180') == (180., 180., 180.)
    assert parse_bed('350x320x325') == (350., 320., 325.)
    with pytest.raises(ValueError, match='Piano di stampa «abc» non valido'):
        run_command(dict(kind='modular_track', family='train', piece='straight_160', supports=False, bed='abc'))


def test_oversized_ramp_is_split_into_printable_segments(ramp):
    whole, parts, notes = ramp
    segs = [p for p in parts if p.get('print_segment')]
    pins = [p for p in parts if p['mechanical_role'] == 'pin']
    assert len(segs) == 2 and len(pins) >= 2
    assert all(p['_shape'].isValid() and len(p['_shape'].Solids()) == 1 for p in segs + pins)
    for p in segs:                       # each segment fits the bed in its print orientation
        P = edge_points(p['_shape']) @ _rot(p['print_frame']).T
        assert fit_on_bed(P, (256., 256., 256.))[0]
    # only the pin holes are missing from the original volume
    v0 = whole[0]['_shape'].Volume()
    vs = sum(p['_shape'].Volume() for p in segs)
    holes = sum(p['_shape'].Volume() for p in pins)
    assert v0 - 1.6 * holes - 1 < vs < v0 - holes + 1
    assert any('diviso in 2 tratti' in n and 'spine' in n for n in notes)
    assert not any('superano un piatto' in n for n in notes)


def test_split_keeps_the_running_surface_continuous(ramp):
    """The two cut faces of a joint are the same plane section (no step at all, < 0.1 mm)."""
    _, parts, _ = ramp
    a, b = [p['_shape'] for p in parts if p.get('print_segment')]
    from forma.cad.track import family
    from forma.cad.track.print_split import _segment_frames
    fr, S = _segment_frames(TrackPath.model_validate(family('train').piece('ramp_up_3').path))
    f = fr[int(np.argmin(np.abs(S - S[-1] / 2)))]          # n = 2: the joint is mid piece
    n, o = np.array(f.t), np.array(f.p)
    A, B = _cut_faces(a, o, n), _cut_faces(b, o, n)
    assert A and B
    assert abs(_outer_area(A) - _outer_area(B)) < 1e-3
    ba = [f.BoundingBox() for f in A]
    bb = [f.BoundingBox() for f in B]
    top_a, top_b = max(x.zmax for x in ba), max(x.zmax for x in bb)
    side_a = (min(x.ymin for x in ba), max(x.ymax for x in ba))
    side_b = (min(x.ymin for x in bb), max(x.ymax for x in bb))
    assert abs(top_a - top_b) < .1 and abs(side_a[0] - side_b[0]) < .1 and abs(side_a[1] - side_b[1]) < .1


def test_alignment_pins_sit_in_their_holes(ramp):
    _, parts, _ = ramp
    segs = [p['_shape'] for p in parts if p.get('print_segment')]
    for pin in (p['_shape'] for p in parts if p['mechanical_role'] == 'pin'):
        for s in segs:
            assert s.intersect(pin).Volume() < 1e-3            # press-fit clearance, no overlap
        assert sum(1 for s in segs if s.distance(pin) < .3) == 2   # bridges the two segments


def test_print_layout_lays_segments_on_the_bed():
    parts, _ = run_command(dict(kind='modular_track', family='train', piece='ramp_up_3', supports=False,
                                bed='256x256x256', layout='print'))
    from forma.cad.track.builder import _print_oriented
    for p in parts:
        bb, _ = _print_oriented(p)
        assert bb.zmin == pytest.approx(0, abs=1e-6) or p['position'][2] == pytest.approx(-bb.zmin, abs=1e-6)
        if p.get('print_segment'):
            assert bb.xlen <= 600 and bb.zlen < 120


def test_pieces_that_fit_are_left_whole():
    parts, notes = run_command(dict(kind='modular_track', family='train', piece='straight_160', supports=False,
                                    bed='256x256x256'))
    assert len(parts) == 1 and not parts[0].get('print_segment')


def test_layout_bed_reaches_every_piece():
    items = [{'piece': 'straight_160'}, {'piece': 'ramp_up_3'}]
    parts, notes = run_command(dict(kind='track_layout', family='train', items=items, supports=False, bed='256'))
    assert sum(1 for p in parts if p.get('print_segment')) == 2
    assert any('diviso in 2 tratti' in n for n in notes)


def test_aquatic_reads_the_print_volume_format():
    from forma.cad.track.families.aquatic import _bed
    assert _bed({'bed': '256x256x256'}) == 256 and _bed({'bed': '200x200x200'}) == 180
    assert _bed({'bed': 350}) == 350
    with pytest.raises(ValueError):
        _bed({'bed': '150x150x150'})


def test_frames_are_proper_rotations():
    for f in path_frames(TrackPath(turn=90, radius=150, rise=40, bank=20), 24):
        assert np.linalg.det(frame_matrix(f)) == pytest.approx(1, abs=1e-6)


@pytest.mark.parametrize('fam,piece,elev,n', [('train', 'curve_r2_90', 0, 2), ('car', 'parabolica', 0, 3),
                                              ('coaster', 'loop', 0, 2), ('coaster', 'helix', 300, 3)])
def test_large_curves_loops_and_helices_split(fam, piece, elev, n):
    parts, notes = run_command(dict(kind='modular_track', family=fam, piece=piece, supports=False, elevation=elev,
                                    bed='256x256x256'))
    segs = [p for p in parts if p.get('print_segment')]
    assert len(segs) == n
    for p in segs:
        assert p['_shape'].isValid() and len(p['_shape'].Solids()) == 1
        P = edge_points(p['_shape']) @ _rot(p['print_frame']).T
        assert fit_on_bed(P, (256., 256., 256.))[0]
    pins = [p for p in parts if p['mechanical_role'] in ('pin', 'reference') and 'spin' in p['name'] or 'filamento' in p['name']]
    assert len(pins) >= n - 1                                  # at least one pin per joint
    assert any(f'diviso in {n} tratti' in x for x in notes)
