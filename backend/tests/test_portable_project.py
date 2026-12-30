from pathlib import Path
from hashlib import sha256
import json
from copy import deepcopy
import pytest
from pydantic import ValidationError
from forma.domain.models import Project
from forma.services.portable_project import CopyProjectRequest, NewProjectRequest, copy_blockers, make_copy, clean_name
from forma.services.projects import ProjectService
from forma.services.catalog import ComponentCatalog
from forma.core.errors import InvalidInput, Conflict
from forma.services.guided_case_access import GuidedCaseRequest,generate_accesses
from forma.services.enclosure import EnclosureService
from forma.cad.geometry import solid
ROOT=Path(__file__).resolve().parents[2]/'examples'

def source():return Project.model_validate(json.loads((ROOT/'guided-draft-demo/restored-request.json').read_text())['project'])

def test_backup_cross_language_hash_and_model():
    e=json.loads((ROOT/'portable-backup-demo/example.forma.json').read_text());assert sha256(e['payload'].encode()).hexdigest()==e['sha256'];p=json.loads(e['payload']);assert len(p['drafts'])==2 and Project.model_validate(p['project']).id==source().id

def test_copy_unique_id_revision_and_internal_references():
    p=source();old=p.model_dump_json();q=make_copy(CopyProjectRequest(project=p,name=' C - copy ',confirmed=True));r=make_copy(CopyProjectRequest(project=p,name='C - copy',confirmed=True));assert q.id!=p.id and q.id!=r.id and q.revision==0 and q.name=='C - copy';assert q.instances==p.instances and q.components==p.components and q.nets==p.nets and q.cad_objects==p.cad_objects;assert p.model_dump_json()==old

def test_copy_requires_explicit_confirmation_and_valid_name():
    p=source()
    with pytest.raises(InvalidInput):make_copy(CopyProjectRequest(project=p,name='copy'))
    for n in (' ','a\nb','x'*121):
        with pytest.raises(InvalidInput):clean_name(n)
    with pytest.raises(ValidationError):NewProjectRequest(name='x',unexpected=True)

def test_external_references_rejected_without_erasing_metadata():
    p=source();d=p.model_dump(mode='json');d['components'][0]['datasheet_ids']=['a'*64];q=Project.model_validate(d);assert copy_blockers(q)
    with pytest.raises(InvalidInput):make_copy(CopyProjectRequest(project=q,name='copy',confirmed=True))
    assert q.components[0].datasheet_ids==['a'*64]

def test_external_step_and_document_evidence_rejected():
    p=source();d=p.model_dump(mode='json');c=d['components'][0];c['step_model']={'asset_id':'b'*64,'filename':'sample.step','width':1,'length':1,'height':1,'solids':1};q=Project.model_validate(d);assert copy_blockers(q)
    d=p.model_dump(mode='json');d['components'][0]['evidence']=[{'page':1,'excerpt':'example','document':'external.pdf'}];q=Project.model_validate(d);assert copy_blockers(q)

def test_new_project_and_copy_use_create_not_save():
    class Repo:
        def __init__(self):self.rows={}
        def create(self,p):
            if p.id in self.rows:raise Conflict('duplicate')
            self.rows[p.id]=p;return p
        def get(self,i):return self.rows[i]
        def all(self):return list(self.rows.values())
        def save(self,p):raise AssertionError('No overwrite')
    s=ProjectService(Repo(),ComponentCatalog());p=s.create(source().model_copy(update={'revision':0}));q=s.create(make_copy(CopyProjectRequest(project=p,name='copy',confirmed=True)));blank=s.create(Project(name=clean_name('New')));assert len(s.list())==3 and s.get(p.id)==p and q.id!=p.id and not blank.components and blank.revision==0

def test_copy_regenerates_same_exact_case_geometry():
    c=GuidedCaseRequest.model_validate_json((ROOT/'portable-backup-demo/restored-request.json').read_text());q=make_copy(CopyProjectRequest(project=c.project,name='copy',confirmed=True));a=generate_accesses(c,EnclosureService());b=generate_accesses(GuidedCaseRequest(project=q,accesses=c.accesses),EnclosureService());assert a['dimensions_mm']==b['dimensions_mm'] and a['accesses']==b['accesses'];
    for x,y in zip(a['objects'],b['objects']):
        sx,sy=solid(x,{},{}),solid(y,{},{});assert sx.isValid() and sy.isValid();assert sx.Volume()==pytest.approx(sy.Volume(),abs=1e-6);assert sx.intersect(sy).Volume()==pytest.approx(sx.Volume(),abs=1e-5)
