"""Render exported STL meshes and the spatial study's nominal AABBs/centerlines."""
from pathlib import Path
import json
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.lines import Line2D
root=Path(__file__).parent;q=json.loads((root/'report.json').read_text());g=q['physical']['geometry'];c=q['case'];outer=c['outer_dimensions']
fig=plt.figure(figsize=(13,6),layout='constrained');fig.suptitle('Forma Maker Studio | Cablaggi spaziali e case ibrido',fontsize=17,fontweight='bold')
colors=['#e59b35','#467fc2','#229977','#b35ba3']
def mesh(ax,name,shift,color,alpha):
 m=trimesh.load_mesh(root/f'{name}.stl');v=m.vertices+np.asarray(shift);pc=Poly3DCollection(v[m.faces],facecolor=color,edgecolor='#5d7485',linewidth=.16,alpha=alpha);ax.add_collection3d(pc)
def box(ax,b,color,alpha=1):
 lo=np.array(b[:3]);hi=np.array(b[3:]);m=trimesh.creation.box(extents=hi-lo);m.apply_translation((lo+hi)/2);ax.add_collection3d(Poly3DCollection(m.vertices[m.faces],facecolor=color,edgecolor='#405665',linewidth=.35,alpha=alpha))
def contents(ax):
 for b in g['boards']:box(ax,b['bounds'],'#459b74' if b['id']=='PCB' else '#c6b7a0' if b['id']=='MF' else '#cbd3da',.88);v=(np.array(b['bounds'][:3])+np.array(b['bounds'][3:]))/2;ax.text(*v,b['id'],fontsize=8,color='#23384b')
 for b in g['bodies']:box(ax,b['bounds'],'#3c5266')
 for i,r in enumerate(q['routes']):
  pts=np.array(r['centerline']);ax.plot(*pts.T,color=colors[i],linewidth=2.4)
for i in [1,2]:
 ax=fig.add_subplot(1,2,i,projection='3d');mesh(ax,'body',(0,0,0),'#92b1c6',.18 if i==1 else .5);contents(ax)
 if i==2:mesh(ax,'lid',(0,0,20),'#a6c5d9',.55)
 b=c['inner_bounds'];ax.set_xlim(b[0]-5,b[3]+5);ax.set_ylim(b[1]-5,b[4]+5);ax.set_zlim(b[2]-5,b[5]+(24 if i==2 else 5));ax.set_box_aspect((outer[0],outer[1],outer[2]+(20 if i==2 else 0)));ax.view_init(elev=27,azim=-59);ax.set_xlabel('X [mm]');ax.set_ylabel('Y [mm]');ax.set_zlabel('Z [mm]');ax.set_title('Interno con percorsi calcolati' if i==1 else 'Case CAD e coperchio sollevato')
fig.savefig(root/'spatial-case.png',dpi=150,bbox_inches='tight');plt.close(fig)
