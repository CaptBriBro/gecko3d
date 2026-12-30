import json
from io import BytesIO
from zipfile import ZipFile
import numpy as np
import pytest
from pydantic import ValidationError
from forma.services.fluidic import FluidRecipe,FluidNode,FluidEdge,BlockSpec,build_tube,build_manifold,channel_glb,export_network
from forma.services.mesh_cavity import cavity_glb,CavityOptions,CavitySpec,_winding
from forma.services.mesh_segmentation import unpack
from forma.services.mesh_editing import load,analyze_glb,CutPlane,cut_glb
from test_mesh_editing import cube,F

def recipe(points=None,edges=None,**kw):
    points=points or [(0,20,20),(20,20,20),(40,20,20),(20,40,20)]
    edges=edges or [(1,0),(1,2),(1,3)]
    return FluidRecipe(nodes=[FluidNode(id=str(i),point_mm=p) for i,p in enumerate(points)],edges=[FluidEdge(first=str(a),second=str(b)) for a,b in edges],**kw)

def inner(**kw):return recipe([(7,8,20),(20,8,20),(33,8,20)],[(0,1),(1,2)],inner_diameter_mm=2,wall_mm=1,separation_mm=2,**kw)

def test_tube_and_open_ports():
    import cadquery as cq
    r=recipe();s,l,rep=build_tube(r);assert s.isValid() and l.isValid() and rep['open_ports'] and rep['junctions']==1 and len(rep['ports'])==3
    for p in rep['ports']:
        v=np.array(p['outward']);a=np.array(p['point_mm'])-v*.5
        probe=cq.Solid.makeCylinder(.9,1,cq.Vector(*a),cq.Vector(*v));assert s.intersect(probe).Volume()<1e-6
        assert l.intersect(probe).Volume()==pytest.approx(np.pi*.9**2*.5,rel=1e-6)

def test_straight_tube_volume():
    s,l,r=build_tube(recipe([(0,0,0),(30,0,0)],[(0,1)]));assert s.Volume()==pytest.approx(np.pi*(4**2-2**2)*30);assert l.Volume()==pytest.approx(np.pi*4*30)

def test_manifold():
    import cadquery as cq
    s,l,r=build_manifold(recipe(),BlockSpec(min_mm=(0,0,0),max_mm=(40,40,40)))
    assert s.isValid() and s.Volume()+l.Volume()==pytest.approx(64000)
    for p in r['ports']:
        v=np.array(p['outward']);a=np.array(p['point_mm'])-v*.5
        assert s.intersect(cq.Solid.makeCylinder(.9,1,cq.Vector(*a),cq.Vector(*v))).Volume()<1e-6

@pytest.mark.parametrize('points,edges',[
 ([(0,0,0),(1,0,0)],[(0,1)]),
 ([(0,0,0),(30,0,0),(30,30,0)],[(0,1),(1,2),(2,0)]),
 ([(0,0,0),(30,0,0),(60,0,0)],[(0,1)]),
 ([(0,0,0),(30,0,0)],[(0,2)]),
 ([(0,0,0),(30,0,0)],[(0,1),(1,0)]),
 ([(0,0,0),(30,0,0),(40,1,0)],[(0,1),(0,2)]),
 ([(0,0,0),(30,0,0),(30,30,0),(0,30,0),(0,-30,0)],[(0,1),(1,2),(2,3),(3,4)])])
def test_bad_graph(points,edges):
    with pytest.raises(ValidationError):recipe(points,edges)

def test_bad_block_ports():
    with pytest.raises(ValueError):build_manifold(recipe(),BlockSpec(min_mm=(-1,0,0),max_mm=(40,40,40)))
    with pytest.raises(ValueError):build_manifold(recipe([(0,20,20),(20,21,20),(40,20,20)],[(0,1),(1,2)]),BlockSpec(min_mm=(0,0,0),max_mm=(40,40,40)))

def test_channel_texture_and_winding():
    src=cube();out,r=channel_glb(src,20,inner());d,b=unpack(src);dd,bb=unpack(out)
    assert bb[:len(b)]==b and dd['meshes'][0]['primitives'][0]==d['meshes'][0]['primitives'][0] and dd['textures']==d['textures']
    assert not r['open_ports'] and r['texture_preserved'] and r['removed_mm3']==pytest.approx(26*np.pi,rel=.01)
    assert analyze_glb(out)['closed_edge_manifold'];tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(out)[3]])*20
    assert _winding(tri,(20,8,20))==pytest.approx(0,abs=1e-5);assert _winding(tri,(20,12,20))==pytest.approx(1,abs=1e-5)
    p,n,_=cut_glb(out,CutPlane(normal=(0,0,1),offset=1.01));assert all(analyze_glb(x)['closed_edge_manifold'] for x in (p,n))

def test_separation_from_electronics():
    src,_=cavity_glb(cube(),20,CavityOptions(cavities=[CavitySpec(id='pcb',center_mm=(20,22,20),size_mm=(12,8,8))]))
    out,r=channel_glb(src,20,inner());assert r['texture_preserved']
    bad=recipe([(7,20,20),(33,20,20)],[(0,1)],inner_diameter_mm=2,wall_mm=1)
    with pytest.raises(ValueError):channel_glb(src,20,bad)

def test_bad_channel_source_and_margin():
    with pytest.raises(ValueError):channel_glb(cube(F[:-1]),20,inner())
    with pytest.raises(ValueError):channel_glb(cube(),0,inner())
    with pytest.raises(ValueError):channel_glb(cube(),20,recipe([(1,8,20),(33,8,20)],[(0,1)],inner_diameter_mm=2,wall_mm=1))
    with pytest.raises(ValueError):channel_glb(cube(),20,recipe([(45,8,20),(65,8,20)],[(0,1)],inner_diameter_mm=2,wall_mm=1))

def test_export():
    with ZipFile(BytesIO(export_network(recipe()))) as z:
        assert z.testzip() is None and {'part.step','part.stl','lumen.step','lumen.stl','report.json'}<=set(z.namelist());assert json.loads(z.read('report.json'))['open_ports']

def test_archive_route(tmp_path):
    from types import SimpleNamespace
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);src=cube();a=store.add('p',src,name='cube',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base={'project_id':'p','asset_id':a.id,'options_json':inner().model_dump_json()}
    res=c.post('/organic/channel',data=base);assert res.status_code==200 and len(store.list('p'))==1
    res=c.post('/organic/channel',data={**base,'save':'true'});assert res.status_code==200 and res.json()['asset']['parent_id']==a.id and store.read('p',a.id)[1]==src
    res=c.post('/organic/fluidic-kit',data={'project_id':'p','options_json':recipe().model_dump_json()});assert res.status_code==200 and ZipFile(BytesIO(res.content)).testzip() is None
