"""Viewport mesh payload: compact base64 encoding and display tessellation density."""
import base64

import numpy as np

from forma.cad import mesh_cache
from forma.cad.geometry import build
from forma.cad.model import sample


def _decode(m):
    v = np.frombuffer(base64.b64decode(m['vertices_b64']), '<f4').reshape(-1, 3)
    t = np.frombuffer(base64.b64decode(m['triangles_b64']), '<u4').reshape(-1, 3)
    return v, t


def test_b64_encoding_matches_json_arrays():
    objects = sample()
    js = build(objects)
    b64 = build(objects, encoding='b64')
    assert not js['errors'] and not b64['errors']
    for a, b in zip(js['meshes'], b64['meshes']):
        assert a['id'] == b['id'] and a['color'] == b['color']
        if 'line' in a:
            assert b['line'] == a['line']
            continue
        assert 'vertices' not in b and 'triangles' not in b
        v, t = _decode(b)
        assert np.allclose(v, np.array(a['vertices']), atol=1e-4)
        assert (t == np.array(a['triangles'])).all()


def test_track_preview_is_light_but_the_accurate_mesh_is_not():
    from forma.cad.track import generate
    from forma.cad.track.store import shape_for
    from forma.domain.track import TrackSettings
    parts, _ = generate(TrackSettings(family='train', piece='curve_r1_90', supports=False))
    p = parts[0]
    mesh_cache.clear()
    rep = build([p], encoding='b64')
    assert not rep['errors']
    v, t = _decode(rep['meshes'][0])
    assert 0 < len(t) < 30_000, f'display mesh too dense: {len(t)} triangles'
    accurate = mesh_cache.local_mesh(shape_for(p['track_recipe']), tolerance=.05, relative=False)
    assert len(accurate[1]) > len(t), 'clearance mesh (sim) keeps its fine absolute deflection'
