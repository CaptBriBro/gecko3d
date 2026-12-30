"""CPU rendering of exported geometry (not a browser screenshot)."""
from pathlib import Path
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
ROOT=Path(__file__).parent
fig,axes=plt.subplots(1,3,figsize=(13,4.7),facecolor='#172431');fig.suptitle('FORMA MAKER STUDIO / Integrazione guidata',color='white',fontsize=17,fontweight='bold',y=.95)
def draw(ax,path,view,subtitle,title,scale=1):
    m=trimesh.load(path,force='mesh');m.apply_scale(scale);t=m.triangles;norm=m.face_normals;v=np.array(view,float);v/=np.linalg.norm(v);r=np.cross([0,0,1.],v);r/=np.linalg.norm(r);u=np.cross(v,r);tri=t@np.stack([r,u,v],axis=1);light=np.array([.5,-.4,.75]);light/=np.linalg.norm(light);shade=.43+.57*np.maximum(norm@light,0);base=m.visual.face_colors[:,:3]/255 if hasattr(m.visual,"face_colors") and len(m.visual.face_colors)==len(t) else np.tile([.38,.67,.8],(len(t),1));colors=base*shade[:,None];order=np.argsort(tri[:,:,2].mean(1));ax.add_collection(PolyCollection(tri[order,:,:2],facecolors=colors[order],edgecolors='none'));xy=tri[:,:,:2].reshape(-1,2);mid=(xy.max(0)+xy.min(0))/2;d=max(xy.max(0)-xy.min(0))*.58;ax.set_xlim(mid[0]-d,mid[0]+d);ax.set_ylim(mid[1]-d,mid[1]+d);ax.set_aspect('equal');ax.axis('off');ax.set_title(title,color='white',fontsize=12,fontweight='bold');ax.text(.5,-.06,subtitle,ha='center',transform=ax.transAxes,color='#b5c8da',fontsize=9)
draw(axes[0],ROOT/'open-reference.glb',(2,-4,7),'3 componenti · 67,3 × 31,32 × 20 mm','01  Elettronica nel contenitore',1000)
draw(axes[1],ROOT/'shell.glb',(3,-5,7),'Guscio di partenza approvato','02  Modello intermedio',20)
draw(axes[2],ROOT/'grid.glb',(3,-5,7),'9 aperture · 1.749,6 mm³ rimossi','03  Superficie traforata',20)
fig.text(.5,.025,'Modelli esportati realmente • Selezione simulata • Elettronica nominale, non collaudo fisico',color='#b5c8da',ha='center',fontsize=10);fig.subplots_adjust(left=.015,right=.985,top=.84,bottom=.15,wspace=.10);fig.savefig(ROOT/'preview.png',dpi=150,facecolor=fig.get_facecolor())
