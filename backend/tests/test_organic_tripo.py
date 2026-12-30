import asyncio, json, struct
from pathlib import Path
from types import SimpleNamespace
import pytest
from forma.services.organic_assets import OrganicArchive, inspect_glb, MAX_BYTES


def glb(*,modify=None):
    # Minimal indexed triangle in GLB, valid positions and index buffer.
    raw=struct.pack('<9f3H',0,0,0,1,0,0,0,1,0,0,1,2)
    doc={'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0}],
         'meshes':[{'primitives':[{'attributes':{'POSITION':0},'indices':1}]}],
         'buffers':[{'byteLength':len(raw)}],'bufferViews':[{'buffer':0,'byteLength':36},{'buffer':0,'byteOffset':36,'byteLength':6}],
         'accessors':[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC3','min':[0,0,0],'max':[1,1,0]}, {'bufferView':1,'componentType':5123,'count':3,'type':'SCALAR'}]}
    if modify:modify(doc)
    j=json.dumps(doc).encode();j+=b' '*(-len(j)%4);raw+=b'\0'*(-len(raw)%4)
    return struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(raw))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(raw),b'BIN\0')+raw


def test_original_archive_and_lineage(tmp_path):
    a=OrganicArchive(tmp_path);data=glb();r=a.add('project',data,name='original',mm_per_unit=1000,source='tripo')
    child=a.add('project',data,name='segment',mm_per_unit=1000,stage='segment',parent_id=r.id)
    assert child.sha256==r.sha256 and child.id!=r.id and child.parent_id==r.id
    assert len(list(tmp_path.rglob('*.glb')))==1
    assert OrganicArchive(tmp_path).read('project',r.id)==(r,data)
    assert len(a.list('project'))==2 and a.list('other')==[]
    with pytest.raises(ValueError):a.get('other',r.id)
    with pytest.raises(ValueError):a.add('other',data,name='bad',mm_per_unit=1,stage='rig',parent_id=r.id)


def test_scale_name_and_parent_validation(tmp_path):
    a=OrganicArchive(tmp_path); data=glb()
    for kw in [{'mm_per_unit':0},{'mm_per_unit':float('nan')},{'name':'bad\nname'},{'stage':'rig'},{'stage':'bad'}]:
        with pytest.raises(ValueError):a.add('p',data,**({'name':'test','mm_per_unit':1}|kw))
    assert not a.list('p')


def test_project_id_traversal_and_blob_corruption(tmp_path):
    a=OrganicArchive(tmp_path/'archive');r=a.add('../../escape',glb(),name='part',mm_per_unit=1)
    assert all(p.is_relative_to(tmp_path/'archive') for p in (tmp_path/'archive').rglob('*'))
    with pytest.raises(ValueError):a.get('../../escape','../../a')
    file=next(tmp_path.rglob('*.glb'));data=file.read_bytes();file.write_bytes(data[:-1]+b'!')
    with pytest.raises(ValueError,match='Hash'):a.read('../../escape',r.id)


@pytest.mark.parametrize('bad',[b'bad',b'glTF'+b'\0'*40,glb()[:-1],glb(modify=lambda d:d['buffers'][0].update(uri='https://example.org/a')),glb(modify=lambda d:d['images'].append({}) if 'images' in d else d.update(images=[{'uri':'data:bad'}])),glb(modify=lambda d:d['bufferViews'][0].update(byteLength=9999)),glb(modify=lambda d:d['meshes'][0]['primitives'][0]['attributes'].update(POSITION=9)),glb(modify=lambda d:d.update(skins=[{'joints':[99]}]))])
def test_malformed_or_external_glb(bad):
    with pytest.raises(ValueError):inspect_glb(bad)


def test_metadata_counts():
    assert inspect_glb(glb())==dict(meshes=1,primitives=1,nodes=1,skins=0,animations=0,materials=0,images=0)


def test_router_http_roundtrip(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None))
    client=TestClient(app);r=client.post('/organic/import',data={'project_id':'p','name':'triangle','mm_per_unit':'1'},files={'file':('x.glb',glb(),'model/gltf-binary')});assert r.status_code==200,r.text
    ref=r.json();assert client.post('/organic/list',data={'project_id':'p'}).json()==[ref]
    result=client.post('/organic/download',data={'project_id':'p','asset_id':ref['id']});assert result.content==glb() and result.headers['cache-control']=='no-store'




def test_tripo_reference_kept(tmp_path):
    a=OrganicArchive(tmp_path);r=a.add('p',glb(),name='da foto',mm_per_unit=60,source='tripo',tripo_ref='task-1')
    assert a.get('p',r.id).tripo_ref=='task-1'
    with pytest.raises(ValueError):a.add('p',glb(),name='x',mm_per_unit=1,tripo_ref='../bad')
