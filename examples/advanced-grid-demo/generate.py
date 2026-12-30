"""Local demo: generate curved and planar grids and reimport actual exports."""
from pathlib import Path
from io import BytesIO
import json,shutil
import numpy as np
import trimesh
import cadquery as cq
from forma.services.mesh_grid import MeshGridOptions,KeepOut,grid_glb
from forma.services.mesh_editing import analyze_glb
from forma.cad.surface_grid import perforate
from forma.domain.face import GridParameters,FaceReference
ROOT=Path(__file__).parent
SRC=ROOT.parent/'organic-shell-demo'/'shell.glb'

def main():
    source=SRC.read_bytes();(ROOT/'source.glb').write_bytes(source)
    opts=dict(center_mm=(0,0,0),normal=(0,1,0),x_dir=(1,0,0),width_mm=30,height_mm=40,front_mm=40,depth_mm=20,voxel_mm=.6,pitch_mm=7,web_mm=2,border_mm=2)
    reports={}
    for name,extra in [('organic-hex',dict(pattern='hex')),('organic-triangle',dict(pattern='triangle')),('organic-variable',dict(pattern='voronoi',pitch_mm=8,pitch_right_mm=6,keepouts=[KeepOut(center_mm=(0,0),radius_mm=3)]))]:
        data,r=grid_glb(source,20,MeshGridOptions(**{**opts,**extra}));(ROOT/f'{name}.glb').write_bytes(data)
        mesh=trimesh.load(BytesIO(data),file_type='glb',force='mesh',process=True);mesh.apply_scale(20);mesh.export(ROOT/f'{name}.stl');stl=trimesh.load(ROOT/f'{name}.stl',force='mesh',process=True)
        assert mesh.is_volume and stl.is_volume and stl.body_count==1 and analyze_glb(data)['closed_edge_manifold']
        r.update(stl_watertight=bool(stl.is_watertight),stl_volume_mm3=float(stl.volume),reimport_faces=len(stl.faces));reports[name]=r
    # Broader curved shell for a visible two-pitch Voronoi example, distinct from the original.
    outer=trimesh.creation.icosphere(subdivisions=3,radius=1);outer.vertices*=np.array([32,25,30]);inner=trimesh.creation.icosphere(subdivisions=3,radius=1);inner.vertices*=np.array([26,19,24]);inner.invert()
    ellipsoid=trimesh.util.concatenate([outer,inner]).export(file_type='glb');(ROOT/'ellipsoid-source.glb').write_bytes(ellipsoid)
    eo=MeshGridOptions(center_mm=(0,0,0),normal=(0,1,0),x_dir=(1,0,0),width_mm=48,height_mm=42,front_mm=40,depth_mm=20,voxel_mm=.8,pitch_mm=10,pitch_right_mm=8,web_mm=2.4,border_mm=2.4,pattern='voronoi',seed=17,keepouts=[KeepOut(center_mm=(10,0),radius_mm=3)])
    data,r=grid_glb(ellipsoid,1,eo);(ROOT/'ellipsoid-variable.glb').write_bytes(data);mesh=trimesh.load(BytesIO(data),file_type='glb',force='mesh',process=True);mesh.export(ROOT/'ellipsoid-variable.stl');stl=trimesh.load(ROOT/'ellipsoid-variable.stl',force='mesh',process=True)
    assert mesh.is_volume and stl.is_volume and stl.body_count==1 and analyze_glb(data)['closed_edge_manifold'];r.update(stl_watertight=bool(stl.is_watertight),stl_volume_mm3=float(stl.volume),reimport_faces=len(stl.faces));reports['ellipsoid-variable']=r
    ref=FaceReference(fractions=(.5,.5,1),normal=(0,0,1),x_dir=(1,0,0));plate=cq.Workplane('XY').rect(60,40).extrude(3).val()
    for name,settings in [('cad-diamond',GridParameters(pattern='diamond',pitch=10,protect_radius=4)),('cad-triangle',GridParameters(pattern='triangle',pitch=10,protect_radius=4)),('cad-voronoi',GridParameters(pattern='voronoi',pitch=10,pitch_right=7,protect_radius=4,protect_x=12,seed=17))]:
        solid,r=perforate(plate,ref,settings);cq.exporters.export(solid,str(ROOT/f'{name}.step'));cq.exporters.export(solid,str(ROOT/f'{name}.stl'),tolerance=.05,angularTolerance=.15)
        step=cq.importers.importStep(str(ROOT/f'{name}.step')).val();stl=trimesh.load(ROOT/f'{name}.stl',force='mesh',process=True)
        assert step.isValid() and len(step.Solids())==1 and stl.is_volume
        r.update(step_valid=True,stl_watertight=bool(stl.is_watertight),step_volume_mm3=step.Volume(),stl_volume_mm3=float(stl.volume),settings=settings.model_dump());reports[name]=r
    (ROOT/'report.json').write_text(json.dumps(reports,indent=2,ensure_ascii=False));print(json.dumps({k:{'holes':v['holes'],'fraction':v.get('removed_fraction',v.get('body_fraction'))} for k,v in reports.items()},indent=2))
if __name__=='__main__':main()
