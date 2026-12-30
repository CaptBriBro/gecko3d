import copy,json
from types import SimpleNamespace
import numpy as np
import pytest
from forma.services.mesh_rigging import suggest_rig,pose_rig,inspect_rig,scene_world,RigRecipe
from forma.services.mesh_segmentation import pack,unpack,segment_glb,SegmentOptions
from forma.services.organic_assets import OrganicArchive
from test_mesh_segmentation import fixture


def sample():return segment_glb(fixture(),SegmentOptions(method='crease',angle=30))[0]

def matrices(data):
    d,b=unpack(data);world,_=scene_world(d)
    return d,b,world

def test_zero_pose_texture_and_hierarchy():
    src=sample();s=suggest_rig(src);out,r=pose_rig(src,s['recipe']);d,b,w=matrices(src);dd,bb,ww=matrices(out)
    assert len(s['parts'])==3 and r['parts']==3
    assert b==bb and d['materials']==dd['materials'] and d['textures']==dd['textures'] and d['images']==dd['images'] and d['accessors']==dd['accessors'] and d['meshes']==dd['meshes']
    for i,n in enumerate(dd['nodes']):
        if 'mesh' in n:assert np.allclose(ww[i],w[dd['nodes'][i-1]['extras']['source_node']])
    assert suggest_rig(src)==s and pose_rig(src,s['recipe'])[0]==out
    assert inspect_rig(out)['recipe']==s['recipe'] and len(inspect_rig(out)['bones'])==3

def test_parent_rotation_moves_child_and_grandchild():
    src=sample();s=suggest_rig(src);js=s['recipe']['joints'];a,b,c=[j['node'] for j in js];js[0].update(parent=None,pivot=[0,0,0],angle=90);js[1].update(parent=a,pivot=[1,0,0],angle=90);js[2].update(parent=b,pivot=[2,0,0],angle=0)
    out,r=pose_rig(src,s['recipe']);positions={j['node']:j['position'] for j in r['joints']}
    assert np.allclose(positions[b],[0,1,0]) and np.allclose(positions[c],[-1,1,0]);assert inspect_rig(out)['bones'][2]['parent']==2

def test_custom_root_and_axis():
    src=sample();s=suggest_rig(src);n=s['parts'][-1]['node'];s=suggest_rig(src,n);assert s['recipe']['joints'][0]['node']==n
    s['recipe']['joints'][0].update(axis=[0,4,0],angle=45);out,r=pose_rig(src,s['recipe']);assert len(r['joints'])==3

@pytest.mark.parametrize('bad',[lambda r:r.update(source_sha256='0'*64),lambda r:r['joints'].pop(),lambda r:r['joints'][1].update(node=r['joints'][0]['node']),lambda r:r['joints'][1].update(parent=999),lambda r:r['joints'][1].update(parent=None),lambda r:r['joints'][1].update(axis=[0,0,0]),lambda r:r['joints'][1].update(angle=91),lambda r:r['joints'][1].update(minimum=20),lambda r:r['joints'][1].update(pivot=[float('nan'),0,0]),lambda r:(r['joints'][1].update(parent=r['joints'][2]['node']),r['joints'][2].update(parent=r['joints'][1]['node']))])
def test_bad_recipe(bad):
    src=sample();r=suggest_rig(src)['recipe'];bad(r)
    with pytest.raises(ValueError):pose_rig(src,r)


def test_only_referenced_vertices_for_bounds():
    src=segment_glb(fixture())[0];s=suggest_rig(src);assert s['parts'][0]['bounds'][1][0]<5 and s['parts'][1]['bounds'][0][0]>=6

def test_transformed_source_and_nonuniform_scale():
    d,b=unpack(sample());d['nodes'][0].update(scale=[2,3,4],rotation=[0,0,np.sqrt(.5),np.sqrt(.5)]);src=pack(d,b);s=suggest_rig(src);out,_=pose_rig(src,s['recipe']);d,b,w=matrices(src);dd,bb,ww=matrices(out)
    for i,n in enumerate(dd['nodes']):
        if 'mesh' in n:assert np.allclose(ww[i],w[dd['nodes'][i-1]['extras']['source_node']])

@pytest.mark.parametrize('edit',[lambda d:d.update(animations=[{}]),lambda d:d['nodes'][0].update(children=[0]),lambda d:d.update(extensionsUsed=['KHR_draco_mesh_compression']),lambda d:d['nodes'][0].update(scale=[0,1,1])])
def test_unsupported_source(edit):
    d,b=unpack(sample());edit(d)
    with pytest.raises(ValueError):suggest_rig(pack(d,b))

def test_imported_skin_inspection():
    d,b=unpack(fixture());d['nodes'] += [{'name':'BoneA','children':[2]},{'name':'BoneB','translation':[0,2,0]}];d['scenes'][0]['nodes'].append(1);d['skins']=[{'joints':[1,2]}];d['nodes'][0]['skin']=0;src=pack(d,b);r=inspect_rig(src);assert r['skins']==1 and r['bones'][1]['parent']==1 and r['bones'][1]['position']==[0,2,0];assert r['recipe'] is None
    with pytest.raises(ValueError):suggest_rig(src)

def test_api_preview_save_and_inspect(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    store=OrganicArchive(tmp_path);src=sample();a=store.add('p',src,name='textured',mm_per_unit=30);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app);base={'project_id':'p','asset_id':a.id}
    r=c.post('/organic/rig-suggest',data=base);assert r.status_code==200,r.text;recipe=r.json()['recipe'];recipe['joints'][1]['angle']=20
    body={**base,'recipe_json':json.dumps(recipe)};preview=c.post('/organic/rig-pose',data=body);assert preview.status_code==200 and len(store.list('p'))==1
    saved=c.post('/organic/rig-pose',data={**body,'save':'true'});assert saved.status_code==200,saved.text;ref=saved.json()['asset'];assert ref['stage']=='rig' and ref['parent_id']==a.id and ref['mm_per_unit']==30 and ref['images']==1
    assert store.read('p',a.id)[1]==src and store.read('p',ref['id'])[1]==preview.content
    assert c.post('/organic/rig-inspect',data={**base,'asset_id':ref['id']}).json()['recipe']==recipe
