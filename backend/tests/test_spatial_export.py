from copy import deepcopy
from pathlib import Path
import pytest
from forma.cad.geometry import export_step
from forma.cad.model import sample
from forma.domain.models import Project
from forma.domain.spatial_dependencies import is_stale
from forma.services.cad import CadService
from test_spatial_dependencies import PLAN, planar, service

@pytest.fixture(scope='module')
def managed():
    return service().regenerate(planar(),dict(plan=PLAN))['project']

@pytest.mark.parametrize('fmt',['stl','step'])
def test_fresh_export_and_stale_refusal(managed,fmt):
    q=managed.model_copy(deep=True);ids=list(q.spatial_dependencies.case_hashes)
    q.name='Renamed';q.revision+=1
    assert not is_stale(q)
    assert len(CadService().export(q.cad_objects,ids,fmt,q))>500
    q.instances[1].x+=8
    before=q.model_dump_json()
    assert is_stale(q)
    with pytest.raises(ValueError,match='OBSOLETE'):
        CadService().export(q.cad_objects,ids,fmt,q)
    assert q.model_dump_json()==before


def test_regeneration_unlocks_export(managed):
    q=managed.model_copy(deep=True);q.instances[1].x+=8
    r=service().regenerate(q,{})['project']
    assert not is_stale(r)
    assert r.spatial_dependencies.case_hashes.keys()==q.spatial_dependencies.case_hashes.keys()
    assert len(CadService().export(r.cad_objects,list(r.spatial_dependencies.case_hashes),'stl',r))>500


def test_missing_or_mismatched_context(managed):
    q=managed.model_copy(deep=True);ids=list(q.spatial_dependencies.case_hashes)
    assert all(o['spatial_managed_case'] for o in q.cad_objects)
    with pytest.raises(ValueError,match='progetto completo'):
        CadService().export(q.cad_objects,ids,'stl')
    rows=deepcopy(q.cad_objects);rows[0]['name']='other'
    with pytest.raises(ValueError,match='non coincidono'):
        CadService().export(rows,ids,'stl',q)
    q.spatial_dependencies=None
    with pytest.raises(ValueError,match='senza piano'):
        CadService().export(q.cad_objects,ids,'stl',q)


def test_manual_case_edit_and_file_export(managed,tmp_path):
    q=managed.model_copy(deep=True);path=tmp_path/'case.step'
    export_step(q.cad_objects,str(path),q);assert path.stat().st_size>500
    path.unlink();q.cad_objects[0]['name']='Manual edit'
    with pytest.raises(ValueError,match='OBSOLETE'):export_step(q.cad_objects,str(path),q)
    assert not path.exists()


def test_legacy_managed_project_and_object_only_compatibility():
    path=Path(__file__).resolve().parents[2]/'examples/dependency-demo/initial-project.json'
    q=Project.model_validate_json(path.read_text());ids=list(q.spatial_dependencies.case_hashes)
    assert not is_stale(q)
    assert len(CadService().export(q.cad_objects,ids,'stl',q))>500
    q.instances[1].x+=8
    with pytest.raises(ValueError,match='OBSOLETE'):CadService().export(q.cad_objects,ids,'stl',q)
    rows=sample();assert len(CadService().export(rows,[rows[0]['id']],'step'))>500


def test_corrupt_case_hash(managed):
    q=managed.model_copy(deep=True);ids=list(q.spatial_dependencies.case_hashes)
    q.spatial_dependencies.case_hashes[ids[0]]='0'*64
    assert is_stale(q)
    with pytest.raises(ValueError,match='OBSOLETE'):CadService().export(q.cad_objects,ids,'stl',q)
