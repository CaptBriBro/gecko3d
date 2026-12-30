import pytest
from fastapi.testclient import TestClient
from forma.main import create_app
from forma.domain.models import Project
from forma.services.catalog import ComponentCatalog
from forma.services.electronics import CircuitService
from forma.services.enclosure import EnclosureService
from forma.services.cad import CadService


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app('sqlite://', tmp_path / 'no-frontend')) as c:
        c.headers['X-Forma-Token'] = c.get('/api/session').json()['token']
        yield c


def test_project_crud_and_revision(client):
    p = client.post('/api/demo').json()
    assert client.get('/api/projects/' + p['id']).json() == p
    p['name'] = 'Test'
    r = client.put('/api/projects/' + p['id'], json=p)
    assert r.status_code == 200 and r.json()['revision'] == 1
    assert client.put('/api/projects/' + p['id'], json=p).status_code == 409
    assert client.post('/api/projects', json=p).status_code == 409
    assert client.get('/api/projects/missing').status_code == 404


def test_security(client):
    assert client.post('/api/demo', headers={'X-Forma-Token': 'wrong'}).status_code == 403
    assert client.post('/api/demo', headers={'Sec-Fetch-Site': 'cross-site'}).status_code == 403


def test_electronics_and_enclosure(client):
    p = client.post('/api/demo').json()
    for method in ('pcb', 'perfboard', 'jumper'):
        p['method'] = method
        r = client.post('/api/circuit/check', json=p)
        assert r.status_code == 200 and len(r.json()['wires']) == 4
    r = client.post('/api/enclosure/generate', json=p)
    assert r.status_code == 200
    scene = r.json()
    r = client.post('/api/cad/mesh', json={'objects': scene['objects']})
    assert r.status_code == 200 and not r.json()['errors']
    for fmt in ('stl', 'step'):
        r = client.post('/api/cad/export', json={'objects':scene['objects'], 'ids':scene['printable_ids'], 'format':fmt})
        assert r.status_code == 200 and len(r.content) > 500


def test_datasheet(client):
    import pymupdf
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50,50), '18 x 22.52 mm\nGPIO4 SDA\nGND')
    data = doc.tobytes(); doc.close()
    r = client.post('/api/datasheets/analyze', files={'file':('sample.pdf', data, 'application/pdf')})
    assert r.status_code == 200
    assert r.json()['dimension_candidates'][0]['values_mm'] == [18,22.52]
    assert r.json()['pin_candidates'][0]['page'] == 1
    assert client.post('/api/datasheets/analyze', files={'file':('fake.pdf', b'not PDF', 'application/pdf')}).status_code == 400


def test_physical_layout_endpoint(client):
    p=client.post('/api/demo').json()
    for method in ('pcb','perfboard','jumper'):
        p['method']=method
        r=client.post('/api/layout/plan',json=p)
        assert r.status_code==200
        report=r.json()
        assert report['method']==method and not report['production_ready']
        assert len(report['connections'])==4
        assert (report['board'] is None)==(method=='jumper')


def test_library_persistence_and_import(client):
    from forma.domain.models import Component
    from test_library import FOOTPRINT
    p=client.post('/api/demo').json()
    r=client.post('/api/library/footprint',files={'file':('example.kicad_mod',FOOTPRINT)})
    assert r.status_code==200
    c=Component(name='Library test',width=10,length=6,height=3).model_dump(mode='json')
    r=client.post('/api/library/apply-footprint',json={'component':c,'footprint':r.json()})
    assert r.status_code==200 and len(r.json()['pins'])==2
    c=r.json()
    assert client.post('/api/library/components',json={'component':c}).status_code==200
    assert client.post('/api/library/components',json={'component':c}).status_code==409
    assert client.get('/api/library/components').json()[0]==c
    r=client.post('/api/library/project',json={'component':c,'project':p})
    assert r.status_code==200 and len(r.json()['components'])==3


def test_pcb_fabrication_endpoint(client):
    from io import BytesIO
    from zipfile import ZipFile
    from test_pcb import fixture_project
    p=fixture_project().model_dump(mode='json')
    response=client.post('/api/layout/fabrication',json=p)
    assert response.status_code==200
    with ZipFile(BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        assert 'board-PTH.drl' in archive.namelist()
    p['components'][0]['verified']=False
    assert client.post('/api/layout/fabrication',json=p).status_code==400


def test_assistant_http_and_persisted_history(client):
    from forma.services.history import ProjectFingerprint
    from forma.domain.models import Project
    import json
    p=client.post('/api/demo').json()
    context={'project':p,'instruction':'Rinomina il progetto','conversation':[],'vision':False,'profile_id':''}
    pack=client.post('/api/assistant/prepare',data={'context':json.dumps(context)})
    assert pack.status_code==200 and pack.json()['documents']==[]
    proposal={'draft':{'message':'Rinomino','operations':[{'kind':'rename_project','name':'AI test'}]},'base_hash':pack.json()['base_hash'],'instruction':context['instruction'],'model':'Manuale'}
    preview=client.post('/api/assistant/preview',json={'project':p,'proposal':proposal})
    assert preview.status_code==200 and not preview.json()['blockers']
    apply={'project':p,'proposal':proposal,'result_hash':preview.json()['result_hash'],'acknowledged':False}
    assert client.post('/api/assistant/apply',json=apply).status_code==400
    apply['acknowledged']=True
    result=client.post('/api/assistant/apply',json=apply)
    assert result.status_code==200 and result.json()['assistant_history']
    saved=client.put('/api/projects/'+p['id'],json=result.json())
    assert saved.status_code==200 and saved.json()['revision']==1
    loaded=client.get('/api/projects/'+p['id']).json()
    undo=client.post('/api/assistant/undo',json=loaded)
    assert undo.status_code==200 and undo.json()['name']==p['name']
    assert ProjectFingerprint.state(Project.model_validate(undo.json()))==ProjectFingerprint.state(Project.model_validate(p))


def test_pdf_page_preview_and_selection(client):
    from test_document_intelligence import sample,selection
    data=sample()
    r=client.post('/api/datasheets/page',data={'page':'1'},files={'file':('fixture.pdf',data,'application/pdf')})
    assert r.status_code==200 and r.json()['tables'][0]['rows'][1]==['1','GND']
    r=client.post('/api/design/prepare',data={'selections':selection(),'instructions':'Ground test','method':'jumper','vision':'true'},files={'files':('fixture.pdf',data,'application/pdf')})
    assert r.status_code==200 and len(r.json()['images'])==2


def test_builder_pdf_persistence_and_pad_generation(client):
    from test_document_intelligence import sample
    from forma.domain.models import Component
    data=sample()
    r=client.post('/api/documents',files={'file':('sample.pdf',data,'application/pdf')})
    assert r.status_code==200
    doc=r.json();id=doc['sha256']
    assert client.post('/api/documents',files={'file':('renamed.pdf',data,'application/pdf')}).json()==doc
    assert client.get('/api/documents').json()==[doc]
    assert client.get('/api/documents/'+id+'/file').content==data
    assert client.get('/api/documents/'+id+'/pages/1').json()['sha256']==id
    comp=Component(name='Generated',width=18,length=22,height=5,datasheet_ids=[id]).model_dump(mode='json')
    r=client.post('/api/builder/pads',json={'component':comp,'spec':{}})
    assert r.status_code==200 and r.json()['footprint']['provisional']
    assert client.post('/api/library/components',json={'component':r.json()}).status_code==200


def test_template_endpoint_roundtrip_and_persistence(client):
    from forma.cad.model import create
    from forma.domain.parametric import BodyTimeline
    o=create('parametric',name='Supporto');o['timeline']=BodyTimeline.model_validate({'profile':{'kind':'rectangle','width':40,'length':24},'height':3}).model_dump(mode='json')
    p=client.post('/api/demo').json();p['cad_objects']=[o]
    def command(p,**cmd):
        r=client.post('/api/cad/templates/execute',json={'project':p,'command':cmd});assert r.status_code==200,r.text;return r.json()
    r=command(p,kind='define',object_id=o['id'],name='SupportoPCB');p=r['project'];assert len(p['cad_templates'])==1
    r=command(p,kind='instantiate',template='SupportoPCB',values={'width':50},location=[60,0,0]);p=r['project'];assert len(p['cad_objects'])==2
    saved=client.put('/api/projects/'+p['id'],json=p);assert saved.status_code==200,saved.text
    p=client.get('/api/projects/'+p['id']).json();assert p==saved.json() and p['cad_templates'][0]['name']=='SupportoPCB'
    r=client.post('/api/cad/script',json={'objects':p['cad_objects'],'project':p,'selected':'','script':'Supporto = cad.template("SupportoPCB")\na = Supporto(width=65, location=(130,0,0))\nprint(a.parameters["width"])'});assert r.status_code==200,r.text
    assert len(r.json()['project']['cad_objects'])==3 and r.json()['log'].strip()=='65.0'


def test_assembly_class_persistence_and_python(client):
    from forma.cad.model import create
    p=client.post('/api/demo').json();p['cad_objects']=[create('box',name='Plate'),create('cylinder',location=(4,0,0),name='Pin')]
    def command(p,**cmd):
        r=client.post('/api/cad/templates/execute',json={'project':p,'command':cmd});assert r.status_code==200,r.text;return r.json()['project']
    p=command(p,kind='assembly_define',name='Pair',object_ids=[o['id'] for o in p['cad_objects']]);p=command(p,kind='assembly_instantiate',template='Pair',name='A',values={'m1_width':6})
    saved=client.put('/api/projects/'+p['id'],json=p);assert saved.status_code==200,saved.text
    p=client.get('/api/projects/'+p['id']).json();assert p==saved.json() and p['cad_assembly_instances'][0]['values']['m1_width']==6
    r=client.post('/api/cad/script',json={'objects':p['cad_objects'],'project':p,'selected':'','script':'a=cad.assembly_instance("A")\nb=a.copy(name="B",m1_width=8,location=(30,0,0))\nprint(len(b.parts))'});assert r.status_code==200,r.text
    assert len(r.json()['project']['cad_assembly_instances'])==2 and r.json()['log'].strip()=='2'


def test_template_formula_interference_and_motion(client):
    from forma.cad.model import create
    p=Project(cad_objects=[create('box',{'width':10,'depth':10,'height':10},(-100,0,0),'Master')]).model_dump(mode='json')
    def command(kind,**kwargs):
        nonlocal p
        r=client.post('/api/cad/templates/execute',json={'project':p,'command':{'kind':kind,**kwargs}})
        assert r.status_code==200,r.text
        result=r.json();p=result['project'];return result
    command('assembly_define',name='Block',object_ids=[p['cad_objects'][0]['id']],formulas={'m1_height':'m1_width'})
    command('assembly_instantiate',template='Block',name='Fixed',location=[0,0,0])
    command('assembly_instantiate',template='Block',name='Moving',location=[20,0,0])
    command('assembly_slider_define',instance='Moving',parent='Fixed',axis=[-1,0,0],minimum=0,maximum=20,travel=0)
    r=client.post('/api/cad/templates/sweep',json={'project':p,'instance':'Moving','steps':5})
    assert r.status_code==200 and len(r.json()['samples'])==5 and not r.json()['continuous']
    r=command('assembly_slider_set',instance='Moving',travel=15)
    assert r['interference']['issues'][0]['volume_mm3']==pytest.approx(500)
    m=client.post('/api/cad/mesh',json={'objects':p['cad_objects']});assert m.status_code==200 and m.json()['interference']['issues']


def test_rotational_coupling_clearance_persistence(client):
    from forma.cad.model import create
    p=client.post('/api/demo').json();p['cad_objects']=[create('box',dict(width=8,depth=4,height=4),(-100,0,0),'Master')]
    def command(kind,**kwargs):
        nonlocal p
        r=client.post('/api/cad/templates/execute',json={'project':p,'command':{'kind':kind,**kwargs}})
        assert r.status_code==200,r.text;p=r.json()['project'];return r.json()
    command('assembly_define',name='Part',object_ids=[p['cad_objects'][0]['id']])
    for name,x in [('Fixed',0),('Driver',20),('Follower',45)]:command('assembly_instantiate',template='Part',name=name,location=[x,0,0])
    for name in ['Driver','Follower']:command('assembly_revolute_define',instance=name,parent='Fixed',minimum=-90,maximum=90)
    command('assembly_gear_couple',instance='Follower',driver='Driver',driver_teeth=20,driven_teeth=40)
    command('assembly_revolute_set',instance='Driver',angle=60)
    r=client.post('/api/cad/templates/sweep',json={'project':p,'instance':'Driver','steps':3,'minimum_clearance':.25});assert r.status_code==200,r.text;assert r.json()['unit']=='deg' and r.json()['complete']
    r=client.post('/api/cad/templates/clearance',json={'project':p,'minimum_clearance':.25});assert r.status_code==200 and r.json()['minimum_clearance_mm']==.25
    saved=client.put('/api/projects/'+p['id'],json=p);assert saved.status_code==200,saved.text
    p=client.get('/api/projects/'+p['id']).json();assert p==saved.json()
    follower=next(i for i in p['cad_assembly_instances'] if i['name']=='Follower');assert follower['revolute']['angle']==-30 and follower['gear_coupling']['driver_teeth']==20


def test_parametric_anchor_and_xyz_joint_persistence(client):
    from forma.cad.model import create
    p=client.post('/api/demo').json();p['cad_objects']=[create('box',dict(width=8,depth=4,height=4),(-100,0,0),'Master')]
    def command(kind,**kwargs):
        nonlocal p
        r=client.post('/api/cad/templates/execute',json={'project':p,'command':{'kind':kind,**kwargs}})
        assert r.status_code==200,r.text;p=r.json()['project'];return r.json()
    command('assembly_define',name='Part',object_ids=[p['cad_objects'][0]['id']])
    command('assembly_anchor_define',template='Part',name='left',point=['-m1_width / 2',0,0])
    command('assembly_anchor_define',template='Part',name='right',point=['m1_width / 2',0,0])
    for name,x in [('Fixed',0),('Moving',20),('Arm',50)]:command('assembly_instantiate',template='Part',name=name,location=[x,0,0])
    command('assembly_anchor_mate',instance='Moving',parent='Fixed',own='left',target='right',offset=[2,0,0])
    command('assembly_update',instance='Fixed',values={'m1_width':12})
    command('assembly_revolute_define',instance='Arm',parent='Fixed',axis=[0,1,0],pivot=[0,0,0],minimum=-90,maximum=90)
    command('assembly_revolute_set',instance='Arm',angle=90)
    saved=client.put('/api/projects/'+p['id'],json=p);assert saved.status_code==200,saved.text
    p=client.get('/api/projects/'+p['id']).json();assert p==saved.json()
    assert next(i for i in p['cad_assembly_instances'] if i['name']=='Moving')['location']==pytest.approx([12,0,0])
    assert next(i for i in p['cad_assembly_instances'] if i['name']=='Arm')['location']==pytest.approx([0,0,-50])
    result=client.post('/api/cad/script',json={'objects':p['cad_objects'],'project':p,'selected':'','script':'a=cad.assembly_instance("Fixed")\na.update(m1_width=16)\nprint(cad.assembly_instance("Moving").location)'})
    assert result.status_code==200,result.text
    assert next(i for i in result.json()['project']['cad_assembly_instances'] if i['name']=='Moving')['location']==pytest.approx([14,0,0])


def test_cache_headers(tmp_path):
    frontend = tmp_path / 'frontend'
    assets = frontend / '_app' / 'immutable'
    assets.mkdir(parents=True)
    (frontend / 'index.html').write_text('<!doctype html><html><body>ok</body></html>', encoding='utf-8')
    (assets / 'app.js').write_text('console.log(1);', encoding='utf-8')
    with TestClient(create_app('sqlite://', frontend)) as c:
        home = c.get('/')
        assert home.status_code == 200
        assert 'no-store' in home.headers.get('cache-control', '')
        assert home.headers.get('pragma') == 'no-cache'
        asset = c.get('/_app/immutable/app.js')
        assert asset.status_code == 200
        assert 'immutable' in asset.headers.get('cache-control', '')
