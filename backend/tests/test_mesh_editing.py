import numpy as np
import pytest
from types import SimpleNamespace
from test_mesh_segmentation import fixture
from forma.services.mesh_segmentation import unpack,pack
from forma.services.mesh_editing import CutPlane,cut_glb,repair_glb,analyze_glb,load

P=np.array([[0,0,0],[2,0,0],[2,2,0],[0,2,0],[0,0,2],[2,0,2],[2,2,2],[0,2,2]],dtype=float)
F=np.array([[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]])
def cube(f=F):return fixture(P,f)

def test_cube_volume_texture_and_parent_transform():
    src=cube();a,b,r=cut_glb(src,CutPlane(offset=.75));d,raw=unpack(src)
    assert r['before']['signed_volume_local3']==pytest.approx(8)
    assert r['positive']['signed_volume_local3']==pytest.approx(5)
    assert r['negative']['signed_volume_local3']==pytest.approx(3)
    for result in (a,b):
        dd,bb=unpack(result);assert bb[:len(raw)]==raw and dd['images']==d['images'] and dd['textures']==d['textures'] and dd['materials'][0]==d['materials'][0] and dd['nodes']==d['nodes']
        assert analyze_glb(result)['closed_edge_manifold'];assert len(dd['meshes'][0]['primitives'])==2
        attrs=load(result)[3][0][0];assert 'TEXCOORD_0' in attrs
        cut=attrs['POSITION'][:,2]==.75
        # fixture UV = linear sequence; every cut UV equals interpolation of a source edge.
        original=load(src)[3][0][0];edges={tuple(sorted((int(i),int(j)))) for tri in F for i,j in zip(tri,np.roll(tri,-1))}
        expected=[]
        for i,j in edges:
            if (P[i,2]-.75)*(P[j,2]-.75)<0:
                t=(.75-P[i,2])/(P[j,2]-P[i,2]);expected.append((1-t)*original['TEXCOORD_0'][i]+t*original['TEXCOORD_0'][j])
        assert all(any(np.allclose(uv,e) for e in expected) for uv in attrs['TEXCOORD_0'][cut])
    assert cut_glb(src,CutPlane(offset=.75))[0]==a

@pytest.mark.parametrize('normal,offset',[((1,0,0),.7),((0,1,0),1.2),((1,2,3),1.35),((-1,0,0),-.4)])
def test_oblique_and_axis(normal,offset):
    a,b,r=cut_glb(cube(),CutPlane(normal=normal,offset=offset));assert r['volume_error_local3']<1e-5;assert all(analyze_glb(x)['closed_edge_manifold'] for x in (a,b))

def test_repeat_cut_multiple_primitives():
    a,_,_=cut_glb(cube(),CutPlane(offset=.75));b,c,r=cut_glb(a,CutPlane(normal=(1,0,0),offset=.6));assert r['before']['signed_volume_local3']==pytest.approx(5);assert r['volume_error_local3']<1e-6

@pytest.mark.parametrize('plane',[CutPlane(offset=0),CutPlane(offset=3),CutPlane(normal=(0,0,0)),CutPlane(offset=1e-8)])
def test_bad_planes(plane):
    with pytest.raises(ValueError):cut_glb(cube(),plane)

def test_repair_top():
    src=cube(np.delete(F,[2,3],axis=0));assert analyze_glb(src)['boundary_edges']==4
    out,r=repair_glb(src);assert r['cap_faces']==2 and r['after']['closed_edge_manifold'] and r['after']['signed_volume_local3']==pytest.approx(8)
    with pytest.raises(ValueError):repair_glb(out)
    with pytest.raises(ValueError):cut_glb(src,CutPlane(offset=.75))

def test_nonplanar_hole_refused():
    src=cube(np.delete(F,[2,3,4,5],axis=0));with_error=False
    with pytest.raises(ValueError):repair_glb(src)

@pytest.mark.parametrize('f',[np.vstack([F,F[0]]),np.vstack([F,[0,0,1]]),np.vstack([F[0][::-1],F[1:]])])
def test_defects(f):
    src=cube(f);assert not analyze_glb(src)['closed_edge_manifold']
    with pytest.raises(ValueError):cut_glb(src,CutPlane(offset=.75))

def ring():
    # Square annular prism, outer ring CCW and inner ring same order; cavity walls reversed.
    outer=np.array([[-2,-2],[2,-2],[2,2],[-2,2]]);inner=outer/2
    p=np.vstack([np.column_stack([xy,np.full(4,z)]) for z in [0,2] for xy in [outer,inner]])
    f=[]
    def quad(a,b,c,d):f.extend([[a,b,c],[a,c,d]])
    for i in range(4):
        j=(i+1)%4;quad(i,j,j+8,i+8);quad(i+4,i+12,j+12,j+4);quad(i+8,j+8,j+12,i+12);quad(i,i+4,j+4,j)
    return fixture(p,f)

def test_hole_in_cap_preserved():
    src=ring();assert analyze_glb(src)['signed_volume_local3']==pytest.approx(24)
    a,b,r=cut_glb(src,CutPlane(offset=.7));assert r['positive']['contours']==2 and r['negative']['contours']==2
    for data in (a,b):
        parts=load(data)[3];p=parts[-1][0]['POSITION'][parts[-1][1]];area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1).sum()/2
        assert area==pytest.approx(12);assert analyze_glb(data)['closed_edge_manifold']

def test_concave_cap():
    xy=np.array([[0,0],[3,0],[3,1],[1,1],[1,3],[0,3]]);p=np.vstack([np.column_stack([xy,np.full(6,z)]) for z in [0,2]])
    top=[[0,1,3],[1,2,3],[0,3,5],[3,4,5]];f=[t[::-1] for t in top]+[[i+6 for i in t] for t in top]
    for i in range(6):j=(i+1)%6;f.extend([[i,j,j+6],[i,j+6,i+6]])
    a,b,r=cut_glb(fixture(p,f),CutPlane(offset=.8));assert r['before']['signed_volume_local3']==pytest.approx(10);assert r['positive']['signed_volume_local3']==pytest.approx(6)

@pytest.mark.parametrize('edit',[lambda d:d.update(skins=[{'joints':[0]}]),lambda d:d.update(extensionsUsed=['KHR_draco_mesh_compression']),lambda d:d['nodes'].append({'mesh':0}),lambda d:d['meshes'][0]['primitives'][0]['attributes'].update(UNKNOWN=0)])
def test_unsupported(edit):
    d,b=unpack(cube());edit(d)
    with pytest.raises(ValueError):analyze_glb(pack(d,b))

def test_archive_api(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);src=cube();a=store.add('p',src,name='cube',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app);base={'project_id':'p','asset_id':a.id}
    assert c.post('/organic/analyze-mesh',data=base).json()['closed_edge_manifold']
    for side in ('positive','negative'):
        r=c.post('/organic/cut',data={**base,'offset':.75,'side':side});assert r.status_code==200,r.text;ref=r.json()['asset'];assert ref['parent_id']==a.id and ref['mm_per_unit']==20 and ref['images']==1
    assert store.read('p',a.id)[1]==src and len(store.list('p'))==3
    opened=store.add('p',cube(np.delete(F,[2,3],axis=0)),name='open',mm_per_unit=20)
    r=c.post('/organic/repair-planar',data={**base,'asset_id':opened.id});assert r.status_code==200 and r.json()['report']['after']['closed_edge_manifold']
