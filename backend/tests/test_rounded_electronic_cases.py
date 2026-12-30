import pytest
from forma.services.catalog import ComponentCatalog
from forma.services.enclosure import EnclosureService
from forma.cad.geometry import solid
from forma.domain.models import Project
from forma.domain.spatial_dependencies import is_stale
from test_package_optimizer import fixture,svc
from test_spatial_dependencies import planar,service,PLAN

@pytest.mark.parametrize('style',['flat','lip','screws','snap','hinge','recess','slide'])
def test_rounded_planar_case(style):
 p=ComponentCatalog().demo();p.enclosure.lid_style=style;p.enclosure.wall=2.4;p.enclosure.headroom=12;p.enclosure.snap_beam_length=8;p.enclosure.corner_radius=5
 r=EnclosureService().generate(p)
 assert all(o['timeline']['profile']['kind']=='mixed' for o in r['objects'][:2])
 assert all(solid(o,{},{}).isValid() for o in r['objects'])

def test_rounded_spatial_case():
 p=fixture();r=svc().case(p,dict(corner_radius=6,wall=2));q=r['project'];assert svc().ready(svc().spatial.preview(q))
 assert all(o['timeline']['profile']['kind']=='mixed' for o in q.cad_objects)

def test_default_radii_preserve_previous_fingerprint_format():
 from forma.domain.spatial_dependencies import SpatialDependencyPlan,fingerprint,digest
 p=planar();plan=SpatialDependencyPlan.model_validate(PLAN)
 data=p.model_dump(mode='json',exclude={'revision','name','assistant_history','spatial_dependencies'});old=plan.model_dump(mode='json')
 for settings in (data['enclosure'],old['case']):
  settings.pop('corner_radius');settings.pop('inner_corner_radius')
 assert fingerprint(p,plan)==digest(dict(project=data,plan=old))

def test_new_spatial_radius_fingerprint():
 r=service().regenerate(planar(),dict(plan={**PLAN,'case':dict(clearance=3,corner_radius=4)}));q=r['project'];assert not is_stale(q)
 q.spatial_dependencies.plan.case.corner_radius=5;assert is_stale(q)
