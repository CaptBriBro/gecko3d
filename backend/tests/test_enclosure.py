import pytest
from forma.cad.geometry import solid, build
from forma.cad.model import create
from forma.services.catalog import ComponentCatalog
from forma.services.enclosure import EnclosureService
from forma.services.cad import CadService
from forma.domain.models import CableOpening

@pytest.mark.parametrize('style',['flat','lip','screws'])
def test_two_valid_printable_bodies(style):
    p=ComponentCatalog().demo();p.enclosure.lid_style=style
    r=EnclosureService().generate(p)
    objects=r['objects'];assert len(objects)==2
    for o in objects:
        shape=solid(o,{x['id']:x for x in objects},{})
        assert shape.isValid() and len(shape.Solids())==1 and shape.Volume()>0
    assert not build(objects)['errors']
    assert len(CadService().export(objects,r['printable_ids'],'step'))>500
    if style=='lip':assert objects[1]['timeline']['features'][0]['kind']=='box_add'
    if style=='screws':assert sum(f['kind']=='cylinder_cut' for f in objects[1]['timeline']['features'])==4

def test_regenerate_stable_ids_and_preserve_manual_features():
    p=ComponentCatalog().demo();svc=EnclosureService();r=svc.generate(p)
    manual=create('box',location=(80,0,1));r['objects'][0]['timeline']['features'].append(dict(id='manual-chamfer',kind='chamfer',distance=.1,edges='bottom',enabled=False))
    p.cad_objects=[manual,*r['objects']];p.enclosure.wall+=.4
    q=svc.generate(p)
    assert q['printable_ids']==r['printable_ids']
    assert q['dimensions_mm'][0]==pytest.approx(r['dimensions_mm'][0]+.8)
    assert q['objects'][0]['timeline']['features'][-1]['id']=='manual-chamfer'
    assert p.cad_objects[0]==manual

def test_cable_opening_and_floor_protection():
    p=ComponentCatalog().demo();p.enclosure.cable_opening=CableOpening(side='back',bottom=3,width=5,height=3)
    r=EnclosureService().generate(p);assert r['objects'][0]['timeline']['features'][-1]['kind']=='box_cut'
    p.enclosure.cable_opening.bottom=0
    with pytest.raises(ValueError,match='fuori dalla fascia'):EnclosureService().generate(p)
