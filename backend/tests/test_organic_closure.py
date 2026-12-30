from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import numpy as np
import pytest
import trimesh
from forma.services.organic_closure import ClosureRequest,ClosureSeat,prepare_closure,study_closure,apply_closure,preview_closure,export_closure
from forma.services.organic_mounting import MountingRequest
from forma.services.mesh_segmentation import unpack
from forma.services.mesh_editing import load
from forma.services.mesh_cavity import _winding
from forma.cad.panel_retention import PanelRetentionRecipe,build_retained_panel,export_retained_panel
from forma.cad.organic_mounting import CartridgeRecipe
from test_mesh_editing import cube

def recipe(**kw):return ClosureRequest(**({'mounting':MountingRequest(center_mm=(100,100,100),angle_deg=15),'seats':[ClosureSeat(xy_mm=(-60,0)),ClosureSeat(xy_mm=(60,0),kind='magnet')]}|kw))

def test_sockets_texture_and_blind_depth():
    src=cube();d,b,l,_,r,h,*_=prepare_closure(src,100,recipe());assert r['socket_geometry_verified'] and not r['retention_verified'];assert len(h)==3
    orig,raw=unpack(src);doc,bin=unpack(d);assert bin[:len(raw)]==raw and doc['meshes'][0]['primitives'][0]==orig['meshes'][0]['primitives'][0] and doc['textures']==orig['textures']
    for side,sign in [(b,-1),(l,1)]:
        tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(side)[3]])*100
        for seat in r['seats']:
            x,y=seat['center_xy_mm'];z=r['split_mm'];assert _winding(tri,(x,y,z+sign*2))==pytest.approx(0,abs=1e-4);assert _winding(tri,(x,y,z+sign*6))==pytest.approx(1,abs=1e-4)

def test_asymmetric_seats():
    r=study_closure(cube(),100,recipe(seats=[ClosureSeat(xy_mm=(-60,0),lower_depth_mm=3,upper_depth_mm=7),ClosureSeat(xy_mm=(60,0))]));assert r['seats'][0]['upper_depth_mm']==7

@pytest.mark.parametrize('points',[[(-60,0),(-60,1)],[(0,0),(60,0)],[(-110,0),(60,0)]])
def test_reject_invalid_seats(points):
    with pytest.raises(ValueError):study_closure(cube(),100,recipe(seats=[ClosureSeat(xy_mm=p) for p in points]))

def test_approval_and_preview():
    src=cube();r=recipe();report=study_closure(src,100,r);token=report['snapshot'];d,_=unpack(preview_closure(src,100,r));assert d['extras']['forma_reference_only']
    for rr,ok in [(r,False),(recipe(land_mm=3),True)]:
        with pytest.raises(ValueError,match='Approvazione'):apply_closure(src,100,rr,token,ok)
    assert apply_closure(src,100,r,token,True)[1]['snapshot']==token

def test_export_closure():
    src=cube();r=recipe();report=study_closure(src,100,r)
    with ZipFile(BytesIO(export_closure(src,100,r,report['snapshot'],True))) as z:
        assert z.testzip() is None
        for n in ('organic-body.stl','organic-lid.stl','hardware-reference/pin-1.stl'):assert trimesh.load(BytesIO(z.read(n)),file_type='stl').is_volume
        assert 'hardware-reference/magnet-2-lower.step' in z.namelist() and not any('magnet' in n and n.endswith('.stl') for n in z.namelist())

def test_panel_block_and_pilot():
    import cadquery as cq
    p,r=build_retained_panel(PanelRetentionRecipe());assert r['nominal_vertical_panel_blocked'] and not r['hardware_retention_verified'];assert len(p)==5
    for clip in ('clip-left','clip-right'):
        assert p[clip].intersect(p['panel']).Volume()<1e-8 and p[clip].intersect(p['panel'].translate((0,0,.2))).Volume()>0
    for x,y in r['screw_xy_mm']:
        assert not p['lid'].isInside(cq.Vector(x,y,26),1e-6) and p['lid'].isInside(cq.Vector(x,y,24.5),1e-6)

@pytest.mark.parametrize('kw',[dict(cartridge=CartridgeRecipe()),dict(pilot_depth_mm=2.8),dict(pilot_mm=4),dict(screw_offset_mm=20)])
def test_panel_invalid(kw):
    with pytest.raises(ValueError):build_retained_panel(PanelRetentionRecipe(**kw))

def test_panel_exports():
    with ZipFile(BytesIO(export_retained_panel(PanelRetentionRecipe()))) as z:
        assert z.testzip() is None and len([n for n in z.namelist() if n.endswith('.step')])==5
        for n in z.namelist():
            if n.endswith('.stl'):assert trimesh.load(BytesIO(z.read(n)),file_type='stl').is_volume

def test_api(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    src=cube();store=OrganicArchive(tmp_path);a=store.add('p',src,name='source',mm_per_unit=100);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base={'project_id':'p','asset_id':a.id,'recipe_json':recipe().model_dump_json()};r=c.post('/organic/closure',data=base);assert r.status_code==200,r.text;t=r.json()['snapshot'];assert len(store.list('p'))==1
    r=c.post('/organic/closure',data={**base,'action':'apply','snapshot':t,'confirmed':'true'});assert r.status_code==200,r.text;assert r.json()['asset']['parent_id']==a.id and store.read('p',a.id)[1]==src
    r=c.post('/organic/retained-panel-kit',data={'project_id':'p','recipe_json':PanelRetentionRecipe().model_dump_json()});assert r.status_code==200 and ZipFile(BytesIO(r.content)).testzip() is None
