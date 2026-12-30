"""Generate and reimport two successive operations on an existing organic body."""
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import json
import numpy as np
import cadquery as cq
import trimesh
from forma.services.organic_insert import InsertRecipe,_prepare_insert,export_insert
from forma.services.organic_access import AccessRecipe,study_access,prepare_access,export_access
from forma.services.organic_enclosure import _overlay
from forma.services.mesh_editing import load,CutPlane,cut_glb
from forma.services.mesh_cavity import _winding
ROOT=Path(__file__).parent
p=ROOT.parent/'organic-seal-demo';source=(p/'insert-source.glb').read_bytes();scale=70
(ROOT/'source.glb').write_bytes(source)
r=InsertRecipe.model_validate_json((p/'insert/recipe.json').read_text());r=InsertRecipe.model_validate({**r.model_dump(),'anchors':{'xy_mm':[[-8,0],[8,0]],'pilot_depth_mm':4}})
insert,ir,body=_prepare_insert(source,scale,r);(ROOT/'insert-kit.zip').write_bytes(export_insert(source,scale,r,ir['snapshot'],True))
# The second operation starts from the actual first derivative, not the old source.
rr=AccessRecipe(rim_z_mm=-19.42433476448059,size_mm=(100,70),anchors={'xy_mm':[[-44,0],[44,0],[0,-29],[0,29]],'pilot_depth_mm':4})
final,cover,ar=prepare_access(body,scale,rr);(ROOT/'access-kit.zip').write_bytes(export_access(body,scale,rr,ar['snapshot'],True))
# Verify the original lower pilots have not been opened or filled by the second operation.
t=np.concatenate([a['POSITION'][f] for a,f,_ in load(final)[3]])*scale
for row in ir['anchor_rows']+ar['anchor_rows']:
    x,y,z=row['center_mm'];depth=row['depth_mm']
    assert abs(_winding(t,(x,y,z-depth*.5)))<1e-4 and abs(_winding(t,(x,y,z-depth-.4))-1)<1e-4
# Cover and insert are independent parts, in the same coordinate system.
assert cover.intersect(insert).Volume()<1e-7
entries=[];shapes={}
for name,shape in [('support-insert',insert),('service-cover',cover)]:
    b=shape.BoundingBox();entries.append(dict(id=name,kind='cad',bounds=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]));shapes[name]=shape
(ROOT/'REFERENCE-combined.glb').write_bytes(_overlay(final,scale,dict(rotation=np.eye(3).tolist(),translation_mm=[0,0,0],entries=entries),shapes))
# Both kits independently verified; combined body is the access-shell.
checks={}
for name in ['insert','access']:
    with ZipFile(ROOT/(name+'-kit.zip')) as z:
        assert z.testzip() is None;z.extractall(ROOT/name)
    for p in (ROOT/name).rglob('*'):
        key=str(p.relative_to(ROOT))
        if p.suffix=='.step':
            s=cq.importers.importStep(str(p)).val();assert s.isValid() and len(s.Solids())==1;checks[key]={'volume_mm3':s.Volume()}
        elif p.suffix=='.stl':
            s=trimesh.load(p,force='mesh');assert s.is_volume;checks[key]={'volume_mm3':float(s.volume),'faces':len(s.faces)}
        elif p.suffix=='.glb':
            s=trimesh.load(p,force='scene',process=False);assert s.geometry;checks[key]={'meshes':len(s.geometry),'faces':sum(len(m.faces) for m in s.geometry.values())}
# Actual planar section near y=0, not exactly on bore tessellation vertices.
_,section,_=cut_glb(final,CutPlane(normal=(0,1,0),offset=.137/scale));(ROOT/'pilot-section.glb').write_bytes(section)
for name in ('REFERENCE-combined.glb','pilot-section.glb'):
    s=trimesh.load(ROOT/name,force='scene',process=False);assert s.geometry;checks[name]={'meshes':len(s.geometry),'faces':sum(len(m.faces) for m in s.geometry.values())}
(ROOT/'verification.json').write_text(json.dumps({'insert':ir,'access':ar,'six_pilots_preserved':True,'cover_insert_overlap_mm3':0,'reimport':checks},indent=2,allow_nan=False))
print(json.dumps({'insert_volume_mm3':ir['volume_mm3'],'insert_removed_mm3':ir['removed_shell_mm3'],'access_area_mm2':ar['opening_area_mm2'],'access_removed_mm3':ar['removed_shell_mm3'],'cover_volume_mm3':ar['plate_volume_mm3'],'reimport':checks},indent=2))
