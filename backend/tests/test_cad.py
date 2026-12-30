from pathlib import Path
from forma.cad.geometry import build, solid
from forma.cad.model import sample
from forma.services.cad import CadService


def test_parametric_boolean():
    objects = sample()
    byid = {o['id']: o for o in objects}
    result = build(objects)
    assert not result['errors'] and len(result['meshes']) == 3
    plate = solid(objects[0], byid, {})
    assert 0 < plate.Volume() < 5*3.5*.8


def test_python_and_export():
    service = CadService()
    result = service.script([], '', 'import bpy\nbpy.ops.mesh.primitive_cube_add(size=4)\nprint("ok")')
    assert result['log'].strip() == 'ok'
    assert len(result['objects']) == 1
    assert len(service.export(result['objects'], [result['selected']], 'step')) > 500
