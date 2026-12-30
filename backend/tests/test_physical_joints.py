import json
from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import numpy as np
import pytest
import cadquery as cq
from forma.cad.physical_joints import HingeSpec,SliderSpec,hinge,slider,check_motion
from forma.services.physical_joints import HingeRequest,study_hinge,export_hinge
from forma.services.mesh_rigging import suggest_rig
from test_mesh_rigging import sample

@pytest.mark.parametrize('d,g',[(3,.15),(5,.25),(8,.4)])
def test_hinge_geometry(d,g):
    p=hinge(HingeSpec(pin_diameter=d,radial_clearance=g));assert all(v.isValid() and len(v.Solids())==1 and v.Volume()>0 for v in p.values());assert check_motion(p,'hinge',-90,90,30)['clear_at_samples']

def test_hinge_collision():assert not check_motion(hinge(),'hinge',0,180,90)['clear_at_samples']

def test_slider():
    p=slider();assert all(v.isValid() and len(v.Solids())==1 for v in p.values());assert check_motion(p,'slider',-15,15,5)['clear_at_samples']
    with pytest.raises(ValueError):check_motion(p,'slider',-16,15,5)

@pytest.mark.parametrize('f,args',[(HingeSpec,{'pin_diameter':0}),(HingeSpec,{'leaf_thickness':20}),(HingeSpec,{'mounting_diameter':12}),(SliderSpec,{'neck_width':12}),(SliderSpec,{'carriage_length':70}),(HingeSpec,{'radial_clearance':float('nan')})])
def test_dimensions(f,args):
    with pytest.raises(ValueError):f(**args)

def request(src):
    r=suggest_rig(src)['recipe'];return {'recipe':r,'node':r['joints'][1]['node'],'sample_step':30}

def test_bind_frame_scale():
    src=sample();r=request(src);j=r['recipe']['joints'][1];j.update(axis=[1,2,3],pivot=[1,2,3],angle=10);k,w,rep=study_hinge(src,20,r)
    assert np.allclose(rep['origin_mm'],[20,40,60]) and np.allclose(rep['z_axis'],np.array([1,2,3])/np.sqrt(14));assert np.allclose(np.cross(rep['x_axis'],rep['y_axis']),rep['z_axis']);assert rep['pose']=='rest' and not rep['attachment_verified'];assert w['pin'].Volume()==pytest.approx(k['pin'].Volume())

@pytest.mark.parametrize('mode',['hash','root','node','scale','limits'])
def test_invalid_binding(mode):
    src=sample();r=request(src);scale=30
    if mode=='hash':r['recipe']['source_sha256']='0'*64
    elif mode=='root':r['node']=r['recipe']['joints'][0]['node']
    elif mode=='node':r['node']=999
    elif mode=='scale':scale=0
    else:r['recipe']['joints'][1]['minimum']=-360;r['recipe']['joints'][1]['maximum']=360;r['sample_step']=5
    with pytest.raises(ValueError):study_hinge(src,scale,r)

def test_zip_reimport(tmp_path):
    src=sample();r=request(src);out=export_hinge(src,30,r)
    with ZipFile(BytesIO(out)) as z:
        assert z.testzip() is None and len(z.namelist())==10
        for name in ('fixed','moving','pin'):
            p=tmp_path/(name+'.step');p.write_bytes(z.read(p.name));shape=cq.importers.importStep(str(p)).val();assert shape.isValid() and shape.Volume()>0
        assert json.loads(z.read('report.json'))['attachment_verified'] is False
    r['recipe']['joints'][1]['maximum']=180
    with pytest.raises(ValueError):export_hinge(src,30,r)

def test_api(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    src=sample();store=OrganicArchive(tmp_path);ref=store.add('p',src,name='fixture',mm_per_unit=30);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app);body={'project_id':'p','asset_id':ref.id,'recipe_json':json.dumps(request(src))}
    s=c.post('/organic/hinge-study',data=body);assert s.status_code==200,s.text;assert s.json()['motion']['clear_at_samples']
    e=c.post('/organic/hinge-export',data=body);assert e.status_code==200 and e.content[:2]==b'PK';assert store.read('p',ref.id)[1]==src and len(store.list('p'))==1

def test_preview_keeps_original_texture_and_nodes():
    from forma.services.physical_joints import preview_hinge
    from forma.services.mesh_segmentation import unpack
    src=sample();r=request(src);p=preview_hinge(src,30,r);doc,raw=unpack(src);out,b=unpack(p)
    assert b[:len(raw)]==raw and out['nodes'][:len(doc['nodes'])]==doc['nodes'] and out['meshes'][:len(doc['meshes'])]==doc['meshes'] and out['images']==doc['images'] and out['materials'][:len(doc['materials'])]==doc['materials']
    assert len(out['meshes'])==len(doc['meshes'])+3 and len(out['nodes'])==len(doc['nodes'])+3
