import json
from types import SimpleNamespace
import numpy as np
import pytest
from forma.services.mesh_segmentation import pack,unpack,segment_glb,SegmentOptions,accessor
from forma.services.organic_assets import OrganicArchive

def fixture(positions=None,faces=None,*,texture=True,duplicate_node=False):
    p=np.asarray(positions if positions is not None else [[0,0,0],[1,0,0],[0,1,0],[1,1,0],[1,1,1],[4,0,0],[5,0,0],[4,1,0]],dtype='<f4')
    f=np.asarray(faces if faces is not None else [[0,1,2],[1,3,2],[1,4,3],[5,6,7]],dtype='<u4')
    raw=bytearray();views=[];accessors=[]
    def add(a,component,kind):
        raw.extend(b'\0'*(-len(raw)%4));offset=len(raw);raw.extend(a.tobytes());views.append(dict(buffer=0,byteOffset=offset,byteLength=a.nbytes));accessors.append(dict(bufferView=len(views)-1,componentType=component,count=len(a),type=kind));return len(accessors)-1
    pos=add(p,5126,'VEC3');accessors[pos].update(min=p.min(axis=0).tolist(),max=p.max(axis=0).tolist());idx=add(f.reshape(-1),5125,'SCALAR');attrs={'POSITION':pos};prim=dict(attributes=attrs,indices=idx);doc=dict(asset={'version':'2.0'},scene=0,scenes=[{'nodes':[0]}],nodes=[{'mesh':0,'translation':[2,3,4]}],meshes=[{'primitives':[prim]}],buffers=[{'byteLength':0}],bufferViews=views,accessors=accessors)
    if texture:
        from PIL import Image
        from io import BytesIO
        uv=np.arange(len(p)*2,dtype='<f4').reshape(-1,2)/(len(p)*2);attrs['TEXCOORD_0']=add(uv,5126,'VEC2');b=BytesIO();Image.new('RGB',(2,2),(220,80,40)).save(b,format='PNG');raw.extend(b'\0'*(-len(raw)%4));off=len(raw);raw.extend(b.getvalue());views.append(dict(buffer=0,byteOffset=off,byteLength=len(b.getvalue())));doc.update(images=[dict(bufferView=len(views)-1,mimeType='image/png')],textures=[dict(source=0)],materials=[dict(pbrMetallicRoughness={'baseColorTexture':{'index':0},'roughnessFactor':.7})]);prim['material']=0
    if duplicate_node:doc['nodes'].append({'mesh':0,'translation':[0,0,9]});doc['scenes'][0]['nodes'].append(1)
    return pack(doc,raw)

def indices(doc,raw,prim):return accessor(doc,raw,prim['indices'],'SCALAR',{5125},600000).ravel().tolist()
@pytest.mark.parametrize('method,expected',[('connected',2),('crease',3),('geodesic',4)])
def test_methods_texture_and_faces(method,expected):
    src=fixture();out,r=segment_glb(src,SegmentOptions(method=method,regions=4,angle=30));d,b=unpack(src);dd,bb=unpack(out)
    assert len(r['parts'])==expected and r['faces']==4 and sum(p['faces'] for p in r['parts'])==4
    assert bb[:len(b)]==b and dd['materials']==d['materials'] and dd['images']==d['images'] and dd['textures']==d['textures']
    assert dd['accessors'][:len(d['accessors'])]==d['accessors'] and dd['nodes'][0]['translation']==[2,3,4]
    actual=[]
    for m in dd['meshes']:
        p=m['primitives'][0];assert p['attributes']==d['meshes'][0]['primitives'][0]['attributes'] and p['material']==0;actual.extend(np.array(indices(dd,bb,p)).reshape(-1,3).tolist())
    assert sorted(actual)==sorted(np.array(indices(d,b,d['meshes'][0]['primitives'][0])).reshape(-1,3).tolist())
    assert segment_glb(src,SegmentOptions(method=method,regions=4,angle=30))[0]==out

def test_uv_seam_weld_for_adjacency_only():
    src=fixture([[0,0,0],[1,0,0],[0,1,0],[1,0,0],[1,1,0],[0,1,0]],[[0,1,2],[3,4,5]])
    data,r=segment_glb(src);assert len(r['parts'])==1 and r['boundary_edges']==4
    d,b=unpack(data);assert indices(d,b,d['meshes'][0]['primitives'][0])==list(range(6))

def test_distinct_instances_kept():
    data,r=segment_glb(fixture(duplicate_node=True));d,b=unpack(data);assert len(r['parts'])==4 and r['faces']==8 and d['nodes'][1]['translation']==[0,0,9]

def test_geodesic_not_merge_islands():
    _,r=segment_glb(fixture(),SegmentOptions(method='geodesic',regions=1));assert len(r['parts'])==2

def test_invalid_degenerate():
    with pytest.raises(ValueError):segment_glb(fixture(faces=[[0,0,1]]))

def test_invalid_index():
    with pytest.raises(ValueError):segment_glb(fixture(faces=[[0,1,99]]))

@pytest.mark.parametrize('edit',[lambda d:d.update(extensionsUsed=['KHR_draco_mesh_compression']),lambda d:d.update(animations=[{}]),lambda d:d['nodes'][0].update(children=[0]),lambda d:d['accessors'][0].update(count=999999),lambda d:d['meshes'][0]['primitives'][0].update(mode=1)])
def test_unsupported(edit):
    d,b=unpack(fixture());edit(d)
    with pytest.raises(ValueError):segment_glb(pack(d,b))

def test_api_archive_derivative(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    store=OrganicArchive(tmp_path);src=fixture();a=store.add('p',src,name='textured',mm_per_unit=10,source='tripo');app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    r=c.post('/organic/segment',data={'project_id':'p','asset_id':a.id,'method':'crease','angle':30});assert r.status_code==200,r.text
    result=r.json();assert result['asset']['parent_id']==a.id and result['asset']['mm_per_unit']==10 and result['asset']['images']==1 and len(result['report']['parts'])==3
    assert store.read('p',a.id)[1]==src and len(store.list('p'))==2

def test_isolate_preserves_texture_and_transform():
    from forma.services.mesh_segmentation import isolate_part
    src=fixture();out,r=segment_glb(src);part=r['parts'][1];single,name=isolate_part(out,part['node']);d,b=unpack(single);dd,bb=unpack(out)
    assert name==part['name'] and len(d['meshes'])==1 and d['nodes'][0]['translation']==[2,3,4]
    assert sum('mesh' in n for n in d['nodes'])==1 and b==bb and d['images']==dd['images']
    assert len(indices(d,b,d['meshes'][0]['primitives'][0]))==part['faces']*3
    with pytest.raises(ValueError):isolate_part(out,0)


def test_nonindexed_and_nonmanifold():
    src=fixture([[0,0,0],[1,0,0],[0,1,0],[1,0,0],[0,0,0],[0,0,1],[0,0,0],[1,0,0],[0,-1,0]],[[0,1,2],[3,4,5],[6,7,8]])
    d,b=unpack(src);del d['meshes'][0]['primitives'][0]['indices'];_,r=segment_glb(pack(d,b));assert len(r['parts'])==3 and r['nonmanifold_edges']==1


def test_saved_parts_and_pbr_metadata():
    from forma.services.mesh_segmentation import describe_parts
    d,b=unpack(fixture());d['materials'][0].update(normalTexture={'index':0},occlusionTexture={'index':0},emissiveTexture={'index':0},emissiveFactor=[.1,.2,.3]);d['materials'][0]['pbrMetallicRoughness']['metallicRoughnessTexture']={'index':0};d['meshes'][0]['primitives'].append(dict(d['meshes'][0]['primitives'][0]));out,r=segment_glb(pack(d,b));dd,bb=unpack(out);assert dd['materials']==d['materials'] and r['faces']==8
    assert describe_parts(out)==[{k:p[k] for k in ('name','node','faces','material','uv')} for p in r['parts']]


def test_api_saved_parts_and_isolation(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    store=OrganicArchive(tmp_path);src=fixture();parent=store.add('p',src,name='original',mm_per_unit=100);out,r=segment_glb(src);ref=store.add('p',out,name='segmented',mm_per_unit=100,stage='segment',parent_id=parent.id);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    res=c.post('/organic/parts',data={'project_id':'p','asset_id':ref.id});assert len(res.json())==2;node=res.json()[0]['node'];res=c.post('/organic/isolate',data={'project_id':'p','asset_id':ref.id,'node':node});assert res.status_code==200 and res.json()['parent_id']==ref.id and res.json()['images']==1 and res.json()['mm_per_unit']==100;assert len(store.list('p'))==3
