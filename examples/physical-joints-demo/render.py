"""CPU projection of the actual exported meshes, not a GUI screenshot."""
from pathlib import Path
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
ROOT=Path(__file__).parent
COLORS={'fixed':'#4989c8','moving':'#e4a344','pin':'#55b592','rail':'#4989c8','carriage':'#e4a344'}
from matplotlib.colors import to_rgb

def basis(view):
    v=np.asarray(view,float);v/=np.linalg.norm(v);r=np.cross([0,0,1],v);r/=np.linalg.norm(r);u=np.cross(v,r);return np.stack([r,u,v],axis=1)

def draw(ax,items,view,overlay=False):
    b=basis(view);groups={}
    for mesh,vertices,color,alpha,layer in items:
        f=mesh.faces;v=vertices[f];n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-12);shade=.58+.42*np.abs(n@b[:,2]);rgb=np.repeat(np.asarray(to_rgb(color))[None,:],len(f),axis=0) if isinstance(color,str) else color
        c=np.c_[rgb*shade[:,None],np.full(len(f),alpha)];t=v@b;groups.setdefault(layer,[]).append((t,c))
    allp=[]
    for layer,entries in sorted(groups.items()):
        t=np.concatenate([x[0] for x in entries]);c=np.concatenate([x[1] for x in entries]);order=np.argsort(t[:,:,2].mean(1));ax.add_collection(PolyCollection(t[order,:,:2],facecolors=c[order],edgecolors='none'));allp.append(t[:,:,:2].reshape(-1,2))
    p=np.concatenate(allp);lo=p.min(0);hi=p.max(0);mid=(lo+hi)/2;size=max(hi-lo)*.59;ax.set_xlim(mid[0]-size,mid[0]+size);ax.set_ylim(mid[1]-size,mid[1]+size);ax.set_aspect('equal');ax.axis('off')

def stl(folder,name,shift=(0,0,0),angle=0):
    m=trimesh.load(ROOT/folder/(name+'.stl'),force='mesh');v=m.vertices.copy();v=trimesh.transform_points(v,trimesh.transformations.rotation_matrix(np.deg2rad(angle),[0,0,1]));return m,v+np.asarray(shift),COLORS[name],1.,0
fig,axes=plt.subplots(2,2,figsize=(10.5,9),facecolor='#152331');titles=['01  Cerniera assemblata · 60°','02  Cerniera · vista esplosa','03  Guida a coda di rondine','04  Posizionamento su mesh texturizzata']
for ax,title in zip(axes.ravel(),titles):ax.set_title(title,color='white',fontsize=12,fontweight='bold',pad=8)
draw(axes[0,0],[stl('hinge','fixed'),stl('hinge','moving',angle=60),stl('hinge','pin')],(2,-4,2.2))
draw(axes[0,1],[stl('hinge','fixed',(-7,0,0)),stl('hinge','moving',(8,0,0)),stl('hinge','pin',(0,0,-15))],(2,-4,2.2))
draw(axes[1,0],[stl('slider','rail'),stl('slider','carriage',(11,0,0))],(4,-3,2.6))
scene=trimesh.load(ROOT/'overlay.glb',force='scene',process=False);items=[]
for name in scene.graph.nodes_geometry:
    mat,g=scene.graph[name];m=scene.geometry[g];v=trimesh.transform_points(m.vertices,mat);cad=name.startswith('CAD ')
    if cad:color=COLORS[name[4:]]
    else:
        uv=m.visual.uv[m.faces].mean(1);material=m.visual.material;image=material.baseColorTexture if hasattr(material,'baseColorTexture') else material.image;tex=np.asarray(image.convert('RGB'));color=tex[((1-uv[:,1])%1*(tex.shape[0]-1)).astype(int),(uv[:,0]%1*(tex.shape[1]-1)).astype(int)]/255.
    items.append((m,v,color,1. if cad else .38,1 if cad else 0))
draw(axes[1,1],items,(3,-5,1.8))
fig.suptitle('FORMA MAKER STUDIO  /  Physical Joint Designer',color='white',fontweight='bold',fontsize=17,y=.97)
fig.text(.5,.035,'Solidi CAD realmente esportati • Blu: fisso  /  Arancio: mobile  /  Verde: perno\nUltima vista: mesh originale resa trasparente per mostrare il kit; aggancio non verificato.',color='#bbcbda',ha='center',fontsize=10)
fig.subplots_adjust(left=.035,right=.965,top=.89,bottom=.095,wspace=.10,hspace=.22);fig.savefig(ROOT/'joint-preview.png',dpi=150,facecolor=fig.get_facecolor())
