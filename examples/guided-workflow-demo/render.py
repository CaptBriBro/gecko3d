"""CPU illustrations of the generated demo meshes. Not a browser screenshot."""
from pathlib import Path
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
ROOT=Path(__file__).parent
fig,axes=plt.subplots(1,3,figsize=(11,4.2),facecolor='#172431')
fig.suptitle('FORMA MAKER STUDIO / Esempi guidati',color='white',fontsize=17,fontweight='bold',y=.96)
def draw(ax,path,title,sub,color):
    m=trimesh.load(path,force='mesh');v=np.array([3.,-5.,5.]);v/=np.linalg.norm(v);r=np.cross([0,0,1.],v);r/=np.linalg.norm(r);u=np.cross(v,r);t=m.triangles@np.stack([r,u,v],axis=1);light=np.array([.5,-.4,.75]);light/=np.linalg.norm(light);cols=(.45+.55*np.clip(m.face_normals@light,0,1))[:,None]*np.array(color);order=np.argsort(t[:,:,2].mean(1));ax.add_collection(PolyCollection(t[order,:,:2],facecolors=cols[order],edgecolors='none'));p=t[:,:,:2].reshape(-1,2);lo=p.min(0);hi=p.max(0);mid=(lo+hi)/2;size=max(hi-lo)*.62;ax.set_xlim(mid[0]-size,mid[0]+size);ax.set_ylim(mid[1]-size,mid[1]+size);ax.set_aspect('equal');ax.axis('off');ax.set_title(title,color='white',fontsize=12,fontweight='bold');ax.text(.5,-.04,sub,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=9)
draw(axes[0],ROOT/'source.glb','01  Modello iniziale','Cubo di esempio, lato 40 mm',[.45,.65,.76])
m=trimesh.load(ROOT/'shell.glb',force='mesh');section=m.section(plane_origin=m.bounds.mean(axis=0),plane_normal=[0,0,1]);ax=axes[1];assert section is not None
for line in section.discrete:ax.plot(line[:,0]*20,line[:,1]*20,color='#87c8a9',lw=2.5)
ax.set_aspect('equal');ax.set_facecolor('#172431');ax.tick_params(colors='#b5c8da',labelsize=8);ax.set_xlabel('mm',color='#b5c8da');ax.set_title('02  Guscio: sezione reale',color='white',fontsize=12,fontweight='bold');ax.text(.5,-.20,'Parete richiesta 3 mm',color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=9)
draw(axes[2],ROOT/'tube-part.stl','03  Tubo curvo','Ø interno 4 mm • parete 2 mm',[.35,.67,.85])
fig.text(.5,.015,'Geometrie effettivamente esportate • Non è una schermata dell’interfaccia',ha='center',fontsize=9,color='#b5c8da');fig.subplots_adjust(left=.05,right=.97,top=.81,bottom=.22,wspace=.32);fig.savefig(ROOT/'preview.png',dpi=150,facecolor=fig.get_facecolor())
