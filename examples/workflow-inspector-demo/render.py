"""Orthographic CPU rendering from the actual exported meshes, not a UI screenshot."""
from pathlib import Path
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
ROOT=Path(__file__).parent
fig,axes=plt.subplots(1,3,figsize=(12,4.7),facecolor='#172431')
fig.suptitle('FORMA MAKER STUDIO / Ispettore parametrico',color='white',fontsize=17,fontweight='bold',y=.96)
def draw(ax,path,view,subtitle,title,color):
    m=trimesh.load(path,force='mesh');tri=m.triangles;norm=m.face_normals
    v=np.asarray(view,float);v/=np.linalg.norm(v);r=np.cross([0,0,1.],v);r/=np.linalg.norm(r);u=np.cross(v,r);basis=np.stack([r,u,v],axis=1);t=tri@basis
    light=np.array([.5,-.4,.75]);light/=np.linalg.norm(light);shade=.45+.55*np.clip(norm@light,0,1);cols=shade[:,None]*np.array(color)[None,:];order=np.argsort(t[:,:,2].mean(1));ax.add_collection(PolyCollection(t[order,:,:2],facecolors=cols[order],edgecolors='none'));p=t[:,:,:2].reshape(-1,2);lo=p.min(0);hi=p.max(0);mid=(lo+hi)/2;size=max(hi-lo)*.57;ax.set_xlim(mid[0]-size,mid[0]+size);ax.set_ylim(mid[1]-size,mid[1]+size);ax.set_aspect('equal');ax.axis('off');ax.set_title(title,color='white',fontsize=12,fontweight='bold');ax.text(.5,-.04,subtitle,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=9)
for a,p,v,s,t,c in [(axes[0],'before-part.stl',(3,-5,5),'Ø4 • parete 2 • R10 mm','01  Ricetta iniziale',[.35,.67,.85]),(axes[1],'after-part.stl',(3,-5,5),'Ø6 • parete 2,5 • R12 mm','02  Ricetta modificata',[.35,.67,.85]),(axes[2],'grid-result.glb',(3,-5,7),'9 aperture • 1.749,6 mm³ rimossi','03  Griglia da selezione simulata',[.49,.72,.57])]:draw(a,ROOT/p,v,s,t,c)
fig.text(.5,.025,'Modelli effettivamente elaborati • Selezione superficie simulata, interfaccia browser non collaudata',ha='center',fontsize=10,color='#b5c8da');fig.subplots_adjust(left=.02,right=.98,top=.84,bottom=.13,wspace=.07);fig.savefig(ROOT/'preview.png',dpi=150,facecolor=fig.get_facecolor())
