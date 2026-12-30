from pathlib import Path
import json
from copy import deepcopy
import pytest
from pydantic import ValidationError
from forma.services.guided_case_access import GuidedCaseRequest,generate_accesses
from forma.services.enclosure import EnclosureService
from forma.cad.geometry import solid
ROOT=Path(__file__).resolve().parents[2]/'examples'

def test_restored_case_same_geometry():
    p=GuidedCaseRequest.model_validate_json((ROOT/'guided-draft-demo/restored-request.json').read_text());q=GuidedCaseRequest.model_validate_json((ROOT/'guided-case-access-demo/request.json').read_text());assert p==q
    a=generate_accesses(p,EnclosureService());b=generate_accesses(q,EnclosureService());assert a['dimensions_mm']==b['dimensions_mm'] and a['accesses']==b['accesses']
    for first,second in zip(a['objects'],b['objects']):
        x=solid(first,{},{});y=solid(second,{},{});assert x.isValid() and y.isValid();assert x.Volume()==pytest.approx(y.Volume(),abs=1e-6);assert x.intersect(y).Volume()==pytest.approx(x.Volume(),abs=1e-5)

def test_incomplete_draft_does_not_authorize_geometry():
    record=json.loads((ROOT/'guided-draft-demo/incomplete-draft.json').read_text());p=json.loads((ROOT/'guided-draft-demo/restored-request.json').read_text());p['accesses']=record['data']['accesses'];assert 'width_mm' not in p['accesses'][-1]
    with pytest.raises(ValidationError):GuidedCaseRequest.model_validate(p)

def test_changed_project_revalidates_saved_accesses():
    p=json.loads((ROOT/'guided-draft-demo/restored-request.json').read_text());p['project']['enclosure']['headroom']=0.2
    with pytest.raises(ValueError):generate_accesses(GuidedCaseRequest.model_validate(p),EnclosureService())
