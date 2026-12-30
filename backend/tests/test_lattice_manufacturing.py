import json
from io import BytesIO
from zipfile import ZipFile
from pathlib import Path
import numpy as np
import pytest
import trimesh
from pydantic import ValidationError
from forma.services.mesh_lattice import LatticeOptions,Drain,lattice_glb,export_lattice,SolidZone
from forma.services.lattice_manufacturing import export_3mf,manufacturing_report
from forma.services.mesh_editing import analyze_glb
from forma.services.mesh_segmentation import unpack
from test_mesh_editing import cube

SRC=Path(__file__).resolve().parents[2]/'examples/lattice-demo/source.glb'
DRAINS=[dict(start_mm=(-25.756675720214844,-3.683,-4.729),end_mm=(-10.827,-3.683,-4.729),diameter_mm=6),dict(start_mm=(28.647804260253906,.317,-3.729),end_mm=(14.173,.317,-3.729),diameter_mm=6),dict(start_mm=(4.173,27.88518524169922,-4.729),end_mm=(4.173,13.317,-4.729),diameter_mm=6)]

def drain_options(**kwargs):return LatticeOptions(**(dict(period_mm=16,voxel_mm=1,skin_mm=3,drains=DRAINS)|kwargs))

@pytest.mark.parametrize('pattern,target',[('gyroid',.18),('schwarz_p',.12)])
def test_calibrated_target(pattern,target):
    out,r=lattice_glb(cube(),20,LatticeOptions(pattern=pattern,target_removed_fraction=target,target_tolerance=.005))
    assert abs(r['removed_fraction']-target)<=.005 and r['target']['error_fraction']<=.005
    assert r['texture_preserved'] and analyze_glb(out)['closed_edge_manifold']
    assert .15<=r['target']['solved_threshold']<=.9 and len(r['manufacturing']['orientations'])==6

def test_unreachable_target():
    with pytest.raises(ValueError,match='fuori intervallo'):lattice_glb(cube(),20,LatticeOptions(target_removed_fraction=.8))

@pytest.mark.parametrize('kw',[dict(target_removed_fraction=.2,threshold_high=.5),dict(target_removed_fraction=.2,drains=DRAINS),dict(drains=[dict(start_mm=(1,1,1),end_mm=(2,2,2),diameter_mm=1)])])
def test_invalid_options(kw):
    with pytest.raises(ValidationError):LatticeOptions(**kw)

@pytest.fixture(scope='module')
def drained():return lattice_glb(SRC.read_bytes(),20,drain_options())

def test_drained_organic(drained):
    out,r=drained;assert r['drainage']['all_new_voids_exterior'] and r['drainage']['trapped_void_voxels']==0 and len(r['drainage']['ports'])==3
    assert r['closed_void_components']==0 and not r['texture_preserved'] and r['conditional_clearance_lower_mm'] is None
    assert analyze_glb(out)['closed_edge_manifold'];d,b=unpack(SRC.read_bytes());dd,bb=unpack(out);assert bb[:len(b)]==b and 'TEXCOORD_0' not in dd['meshes'][0]['primitives'][0]['attributes']

def test_partial_drain_explicit_opt_in():
    # One opening in the organic example leaves at least one separate new void.
    data=SRC.read_bytes();o=drain_options(drains=DRAINS[2:]);
    with pytest.raises(ValueError,match='Restano vuoti'):lattice_glb(data,20,o)
    _,r=lattice_glb(data,20,drain_options(drains=DRAINS[2:],require_all_drained=False));assert r['closed_void_components']>0 and r['drainage']['connected_void_fraction']<1

@pytest.mark.parametrize('drains',[ [dict(start_mm=(0,0,0),end_mm=DRAINS[0]['end_mm'],diameter_mm=6)], [dict(start_mm=DRAINS[0]['start_mm'],end_mm=(100,100,100),diameter_mm=6)], [DRAINS[0],DRAINS[0]] ])
def test_reject_bad_drains(drains):
    with pytest.raises(ValueError):lattice_glb(SRC.read_bytes(),20,drain_options(drains=drains))

def test_protected_zone_rejects_drain():
    with pytest.raises(ValueError):lattice_glb(SRC.read_bytes(),20,drain_options(keepouts=[SolidZone(center_mm=(-16,-3.683,-4.729),size_mm=(3,3,3))]))

def test_3mf_core_roundtrip():
    mesh=trimesh.creation.box(extents=(20,30,40));data=export_3mf(mesh)
    with ZipFile(BytesIO(data)) as z:
        assert z.testzip() is None and set(z.namelist())=={'[Content_Types].xml','_rels/.rels','3D/3dmodel.model'};assert b'unit="millimeter"' in z.read('3D/3dmodel.model')
    m=trimesh.load(BytesIO(data),file_type='3mf',force='mesh');assert m.is_volume and m.volume==pytest.approx(mesh.volume)
    r=manufacturing_report(mesh);assert all(x['downward_area_mm2']==0 for x in r['orientations']);assert len(r['orientations'])==6

def test_3mf_lattice_kit():
    with ZipFile(BytesIO(export_lattice(SRC.read_bytes(),20,drain_options()))) as z:
        r=json.loads(z.read('report.json'));m=trimesh.load(BytesIO(z.read('lattice.3mf')),file_type='3mf',force='mesh');assert m.is_volume and m.volume==pytest.approx(r['material_volume_mm3'],rel=1e-5);assert r['drainage']['all_new_voids_exterior']
