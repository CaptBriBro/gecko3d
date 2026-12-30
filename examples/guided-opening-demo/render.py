"""CPU render of actual output meshes, not a screenshot of the UI."""
from pathlib import Path
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
ROOT=Path(__file__).parent
fig,axes=plt.subplots(1,3,figsize=(12,4.6),facecolor='#172431');fig.suptitle('FORMA MAKER STUDIO / Aperture guidate',color='white',fontsize=17,fontweight='bold',y=.96)
for ax,name,title,subtitle in zip(axes,['shell','rectangle','ellipse'],['01  Guscio iniziale','02  Finestra rettangolare','03  Apertura ellittica'],['Parete nominale 3 mm','12 × 8 mm • 505,44 mm³ asportati','12 × 8 mm • 404,35 mm³ asportati']):
    m=trimesh.load(ROOT/f'{name}.glb',force='mesh');v=np.array([2.,-3.,6.]);v/=np.linalg.norm(v);r=np.cross([0,0,1.],v);r/=np.linalg.norm(r);u=np.cross(v,r);t=m.triangles@np.stack([r,u,v],axis=1);light=np.array([.5,-.4,.75]);light/=np.linalg.norm(light);cols=(.37+.63*np.clip(m.face_normals@light,0,1))[:,None]*np.array([.43,.68,.78]);order=np.argsort(t[:,:,2].mean(1));ax.add_collection(PolyCollection(t[order,:,:2],facecolors=cols[order],edgecolors='none'));xy=t[:,:,:2].reshape(-1,2);lo=xy.min(0);hi=xy.max(0);mid=(lo+hi)/2;size=max(hi-lo)*.58;ax.set_xlim(mid[0]-size,mid[0]+size);ax.set_ylim(mid[1]-size,mid[1]+size);ax.set_aspect('equal');ax.axis('off');ax.set_title(title,color='white',fontsize=12,fontweight='bold');ax.text(.5,-.06,subtitle,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=9)
# The shell has large external triangles and small internal ones: painter sorting is
# not reliable for the first image. Show the real mid-plane section instead.
ax=axes[0];ax.clear();ax.set_facecolor('#172431');m=trimesh.load(ROOT/'shell.glb',force='mesh');section=m.section(plane_origin=m.bounds.mean(axis=0),plane_normal=[0,0,1]);assert section is not None
for line in section.discrete:ax.plot(line[:,0]*20,line[:,1]*20,color='#87c8a9',lw=2)
ax.set_aspect('equal');ax.tick_params(colors='#b5c8da',labelsize=9);ax.set_xlabel('mm',color='#b5c8da');ax.set_title('01  Guscio: sezione reale',color='white',fontsize=12,fontweight='bold');ax.text(.5,-.17,'Parete nominale 3 mm',color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=9)
fig.text(.5,.025,'Modelli effettivamente elaborati • Selezione simulata • Volumi asportati stimati su voxel',ha='center',color='#b5c8da',fontsize=10);fig.subplots_adjust(left=.025,right=.98,top=.83,bottom=.21,wspace=.10);fig.savefig(ROOT/'preview.png',dpi=150,facecolor=fig.get_facecolor())
