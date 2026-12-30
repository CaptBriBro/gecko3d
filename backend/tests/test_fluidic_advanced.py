import json
from io import BytesIO
from zipfile import ZipFile
from math import pi
import numpy as np
import pytest
from pydantic import ValidationError
from forma.services.fluidic_advanced import (BendRecipe,OpenChannelRecipe,ProtectedBox,ReducerRecipe,build_bent_tube,build_reducer,export_bent_tube,export_reducer,open_channel_glb)
from forma.services.mesh_editing import load,analyze_glb
from forma.services.mesh_cavity import cavity_glb,CavityOptions,CavitySpec,_winding
from forma.services.mesh_segmentation import unpack
from test_mesh_editing import cube,F

def bend(**kw):return BendRecipe(**({'points_mm':[(0,0,0),(30,0,0),(30,30,0)]}|kw))
def channel(**kw):return OpenChannelRecipe(**({'points_mm':[(-8,10,20),(48,10,20)],'inner_diameter_mm':4,'wall_mm':2,'separation_mm':2,'voxel_mm':.5}|kw))

def test_exact_bend_length_volume():
    s,l,r=build_bent_tube(bend());length=40+5*pi
    assert s.isValid() and l.isValid() and r['bends']==1 and r['port_probe_verified']
    assert r['centerline_mm']==pytest.approx(length);assert l.Volume()==pytest.approx(pi*4*length);assert s.Volume()==pytest.approx(pi*12*length)

def test_bend_in_3d():
    s,l,r=build_bent_tube(bend(points_mm=[(0,0,0),(40,0,0),(40,40,0),(40,40,40)]));assert s.isValid() and r['bends']==2
    assert r['centerline_mm']==pytest.approx(80+10*pi)

def test_straight_bend_recipe():
    s,l,r=build_bent_tube(bend(points_mm=[(0,0,0),(20,0,0),(50,0,0)]));assert r['bends']==0 and l.Volume()==pytest.approx(pi*4*50)

@pytest.mark.parametrize('points',[[ (0,0,0),(0,0,0)],[(0,0,0),(30,0,0),(0,0,0)],[(0,0,0),(5,0,0),(5,5,0)],[(0,0,0),(50,0,0),(50,50,0),(0,50,0),(0,1,0)]])
def test_reject_bad_paths(points):
    with pytest.raises(ValueError):build_bent_tube(bend(points_mm=points))

def test_reject_small_radius():
    with pytest.raises(ValidationError):bend(bend_radius_mm=4)

@pytest.mark.parametrize('a,b',[(8,4),(4,8),(4,4)])
def test_reducer_volume_and_ports(a,b):
    s,l,r=build_reducer(ReducerRecipe(first_diameter_mm=a,second_diameter_mm=b));a/=2;b/=2
    assert r['port_probe_verified'] and s.isValid() and l.isValid();assert l.Volume()==pytest.approx(pi*(6*a*a+4*(a*a+a*b+b*b)+6*b*b));assert r['ports'][0]['area_mm2']==pytest.approx(pi*a*a)

def test_reject_steep_reducer():
    with pytest.raises(ValidationError):ReducerRecipe(first_diameter_mm=20,second_diameter_mm=2,transition_mm=2)

@pytest.mark.parametrize('export,recipe',[(export_bent_tube,bend()),(export_reducer,ReducerRecipe())])
def test_roundtrip_kit(export,recipe):
    with ZipFile(BytesIO(export(recipe))) as z:
        assert z.testzip() is None and {'part.step','lumen.step','part.stl','lumen.stl','report.json'}<=set(z.namelist());assert json.loads(z.read('report.json'))['open_ports']

def test_open_channel_two_ports():
    src=cube();out,r=open_channel_glb(src,20,channel());assert r['open_ports'] and r['voxel_connectivity_verified'] and len(r['ports'])==2 and not r['texture_preserved']
    assert r['removed_voxel_mm3']==pytest.approx(pi*4*40,rel=.08);assert analyze_glb(out)['closed_edge_manifold']
    d,b=unpack(src);dd,bb=unpack(out);assert bb[:len(b)]==b and dd['images']==d['images'];assert 'TEXCOORD_0' not in load(out)[3][0][0]
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(out)[3]])*20
    assert _winding(tri,(20,10,20))==pytest.approx(0,abs=1e-4);assert _winding(tri,(20,20,20))==pytest.approx(1,abs=1e-4)

def test_open_bent_channel():
    out,r=open_channel_glb(cube(),20,channel(points_mm=[(-8,10,20),(20,10,20),(20,48,20)],bend_radius_mm=8));assert r['bends']==1 and len(r['ports'])==2 and analyze_glb(out)['closed_edge_manifold']

def test_preserve_closed_electronic_void():
    src,_=cavity_glb(cube(),20,CavityOptions(cavities=[CavitySpec(id='pcb',center_mm=(20,28,20),size_mm=(12,8,8))]));out,r=open_channel_glb(src,20,channel());assert r['enclosed_void_voxels_preserved']>0
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(out)[3]])*20
    assert _winding(tri,(20,28,20))==pytest.approx(0,abs=1e-4);assert _winding(tri,(20,19,20))==pytest.approx(1,abs=1e-4)
    with pytest.raises(ValueError):open_channel_glb(src,20,channel(points_mm=[(-8,28,20),(48,28,20)]))
    with pytest.raises(ValueError):open_channel_glb(src,20,channel(points_mm=[(-8,21,20),(48,21,20)]))

def test_protected_box():
    good=ProtectedBox(min_mm=(12,20,15),max_mm=(28,30,25));bad=ProtectedBox(min_mm=(12,11,15),max_mm=(28,14,25));src=cube()
    _,r=open_channel_glb(src,20,channel(protected_boxes=[good]));assert r['protected_boxes_checked']==1
    with pytest.raises(ValueError):open_channel_glb(src,20,channel(protected_boxes=[bad]))

@pytest.mark.parametrize('points',[[(-8,10,20),(20,10,20)],[(-8,1,20),(48,1,20)],[(-8,10,50),(48,10,50)],[(-1,10,20),(48,10,20)],[(-8,4,20),(48,4,20)]])
def test_reject_bad_open_path(points):
    with pytest.raises(ValueError):open_channel_glb(cube(),20,channel(points_mm=points))

def test_reject_bad_source_and_resolution():
    with pytest.raises(ValidationError):channel(inner_diameter_mm=2)
    with pytest.raises(ValueError):open_channel_glb(cube(F[:-1]),20,channel())
    with pytest.raises(ValueError):open_channel_glb(cube(),0,channel())

def test_advanced_routes(tmp_path):
    from types import SimpleNamespace
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);src=cube();a=store.add('p',src,name='cube',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base={'project_id':'p','asset_id':a.id,'options_json':channel().model_dump_json()}
    res=c.post('/organic/open-channel',data=base);assert res.status_code==200 and len(store.list('p'))==1
    res=c.post('/organic/open-channel',data={**base,'save':'true'});assert res.status_code==200 and res.json()['asset']['parent_id']==a.id and store.read('p',a.id)[1]==src
    for k,opt in [('bend',bend()),('reducer',ReducerRecipe())]:
        res=c.post('/organic/advanced-fluid-kit',data={'project_id':'p','options_json':opt.model_dump_json(),'kind':k});assert res.status_code==200 and ZipFile(BytesIO(res.content)).testzip() is None
