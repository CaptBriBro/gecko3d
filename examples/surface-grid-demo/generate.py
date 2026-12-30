"""Run from repo root: PYTHONPATH=backend python examples/surface-grid-demo/generate.py"""
from pathlib import Path
import json
import cadquery as cq
import trimesh
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from forma.cad.surface_grid import perforate
from forma.domain.face import GridParameters,FaceReference
OUT=Path(__file__).parent
p=cq.Workplane('XY').rect(50,40).extrude(3).val();ref=FaceReference(fractions=(.5,.5,1),normal=(0,0,1),x_dir=(1,0,0))
reports={};fig,axes=plt.subplots(1,3,figsize=(12,4.2),layout='constrained')
for pat,ax in zip(['hex','square','round'],axes):
    shape,r=perforate(p,ref,GridParameters(pattern=pat))
    step=OUT/f'{pat}.step';stl=OUT/f'{pat}.stl';cq.exporters.export(shape,str(step));cq.exporters.export(shape,str(stl),tolerance=.04,angularTolerance=.15)
    rebuilt=cq.importers.importStep(str(step)).val();mesh=trimesh.load_mesh(stl)
    assert rebuilt.isValid() and len(rebuilt.Solids())==1 and abs(rebuilt.Volume()-shape.Volume())<1e-4
    assert mesh.is_watertight and mesh.is_winding_consistent
    r.update(step_valid=True,stl_closed=True,step_volume_mm3=rebuilt.Volume(),stl_volume_mm3=mesh.volume);reports[pat]=r
    tri=mesh.triangles[(mesh.face_normals[:,2]>.999)&(np.abs(mesh.triangles[:,:,2]-3).max(axis=1)<.001)]
    ax.add_collection(PolyCollection(tri[:,:,:2],facecolors='#4f8d9f',edgecolors='none'));ax.set_aspect('equal');ax.set(xlim=(-27,27),ylim=(-22,22),xlabel='mm',ylabel='mm');ax.set_title(f"{ {'hex':'Esagonale','square':'Quadrato','round':'Circolare'}[pat]}\n{r['holes']} aperture · −{100*r['body_fraction']:.1f}% materiale")
fig.suptitle('Griglie CAD — proiezione delle superfici STL effettive\n50 × 40 × 3 mm · bordo 3 mm · passo 9 mm · nervatura 1,6 mm')
fig.savefig(OUT/'grid-preview.png',dpi=180);(OUT/'report.json').write_text(json.dumps(reports,indent=2))
