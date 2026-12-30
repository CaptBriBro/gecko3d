"""CPU orthographic rendering of the actual exported GLB meshes and base-color UVs."""
from pathlib import Path
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
ROOT=Path(__file__).parent

def scene_items(path,shift=(0,0,0)):
    scene=trimesh.load(path,force='scene',process=False);items=[]
    for node in scene.graph.nodes_geometry:
        mat,g=scene.graph[node];m=scene.geometry[g];vertices=trimesh.transform_points(m.vertices,mat)+np.asarray(shift)
        material=getattr(m.visual,'material',None);image=getattr(material,'baseColorTexture',None);uv=getattr(m.visual,'uv',None)
        if image is not None and uv is not None:
            tex=np.asarray(image.convert('RGB'));p=uv[m.faces].mean(1);col=tex[((1-p[:,1])%1*(tex.shape[0]-1)).astype(int),(p[:,0]%1*(tex.shape[1]-1)).astype(int)]/255.
        else:
            factor=getattr(material,'baseColorFactor',None)
            col=np.array(factor[:3])/255 if factor is not None else np.array([.72,.76,.8]);col=np.tile(col,(len(m.faces),1))
        items.append((vertices[m.faces],col))
    return items

def draw(ax,items,view):
    v=np.array(view,float);v/=np.linalg.norm(v);r=np.cross([0,0,1.],v);r/=np.linalg.norm(r);u=np.cross(v,r);basis=np.stack([r,u,v],axis=1)
    ts=[];cs=[]
    for tri,col in items:
        norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);norm/=np.maximum(np.linalg.norm(norm,axis=1)[:,None],1e-12);shade=.52+.48*np.abs(norm@v)
        ts.append(tri@basis);cs.append(np.clip(col*shade[:,None],0,1))
    t=np.concatenate(ts);c=np.concatenate(cs);order=np.argsort(t[:,:,2].mean(1));ax.add_collection(PolyCollection(t[order,:,:2],facecolors=c[order],edgecolors='none'));p=t[:,:,:2].reshape(-1,2);lo=p.min(0);hi=p.max(0);mid=(lo+hi)/2;size=max(hi-lo)*.57;ax.set_xlim(mid[0]-size,mid[0]+size);ax.set_ylim(mid[1]-size,mid[1]+size);ax.set_aspect('equal');ax.axis('off')

fig,axes=plt.subplots(1,3,figsize=(14,5.4),facecolor='#172431');fig.suptitle('FORMA MAKER STUDIO  /  Organic Enclosure',color='white',fontsize=17,fontweight='bold',y=.975)
for ax,items,view,title,sub in [
 (axes[0],scene_items(ROOT/'original.glb'),(3,-5,2),'01  Forma originale','Texture UV incorporata'),
 (axes[1],scene_items(ROOT/'kit'/'REFERENCE-only.glb'),(1,-2,4),'02  Vano e assemblaggio','4 supporti · 3 cavi · 1 solido CAD'),
 (axes[2],scene_items(ROOT/'kit'/'REFERENCE-only.glb')+scene_items(ROOT/'kit'/'lid.glb',(0,0,.70)),(3,-5,3),'03  Corpo e coperchio','Vista esplosa delle due parti esportate')]:
    draw(ax,items,view);ax.set_title(title,color='white',fontsize=12,fontweight='bold');ax.text(.5,-.025,sub,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=10)
fig.text(.5,.025,'Rendering CPU delle geometrie esportate • Componenti elettronici nominali, cablaggi approssimati; fissaggi non ancora realizzati.',ha='center',color='#b5c8da',fontsize=10)
fig.subplots_adjust(left=.02,right=.98,top=.88,bottom=.1,wspace=.04);fig.savefig(ROOT/'enclosure-preview.png',dpi=150,facecolor=fig.get_facecolor())
