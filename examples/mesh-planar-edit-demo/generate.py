"""Offline demo: use the actual previous textured GLB. Trimesh is optional for independent STL verification."""
from pathlib import Path
import json
import numpy as np
import trimesh
from forma.services.mesh_editing import CutPlane,cut_glb,repair_glb,analyze_glb,load
from forma.services.mesh_segmentation import unpack,pack
ROOT=Path(__file__).parent

def main():
    source=ROOT.parent/'textured-segmentation-demo/original.glb'
    src=(source if source.is_file() else ROOT/'original.glb').read_bytes()
    (ROOT/'original.glb').write_bytes(src)
    a,b,report=cut_glb(src,CutPlane(offset=.013))
    # Remove the new cap of the positive half to simulate a planar open boundary.
    doc,raw=unpack(a);doc['meshes'][0]['primitives'].pop();opened=pack(doc,raw);fixed,repair=repair_glb(opened)
    files={'positive':a,'negative':b,'opened':opened,'repaired':fixed};checks={}
    for name,data in files.items():
        path=ROOT/(name+'.glb');path.write_bytes(data);scene=trimesh.load(path,force='scene');parts=load(data)[3]
        # Independently reimport mesh geometry from GLB, concatenate and weld only for STL demonstration.
        mesh=scene.to_geometry();mesh=trimesh.Trimesh(vertices=mesh.vertices,faces=mesh.faces,process=True)
        checks[name]={'glb_geometry_count':len(scene.geometry),'faces':len(mesh.faces),'watertight':bool(mesh.is_watertight),'winding_consistent':bool(mesh.is_winding_consistent),'volume_local3':float(mesh.volume),'topology':analyze_glb(data)}
        if name!='opened':
            assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume>0
            # Explicit scale for this synthetic sample: 30 mm per glTF unit.
            mesh.apply_scale(30);stl=ROOT/(name+'.stl');mesh.export(stl);read=trimesh.load(stl,force='mesh');assert read.is_watertight and read.is_winding_consistent
            checks[name]['stl_mm3']=float(read.volume)
    result={'scale_mm_per_unit_for_demo_stl':30,'cut':report,'repair':repair,'independent_reimport':checks}
    (ROOT/'report.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
