"""CPU base-color sampled from actual GLB texture; overlaid rig from scene graph."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from forma.services.mesh_rigging import inspect_rig
import trimesh
ROOT=Path(__file__).parent
fig,axes=plt.subplots(1,3,figsize=(13,5),facecolor='#172431')
view=np.array([3,-5,1.8]);view=view/np.linalg.norm(view);right=np.cross([0,0,1],view);right/=np.linalg.norm(right);up=np.cross(view,right);matrix=np.stack([right,up,view],axis=1)
for ax,stem,show,title in zip(axes,['rest','rest','pose'],[False,True,True],['01  Posa originale','02  Scheletro e texture','03  Posa articolata']):
    scene=trimesh.load(ROOT/(stem+'.glb'),force='scene',process=False);tris=[];cols=[]
    for node in scene.graph.nodes_geometry:
        m,g=scene.graph[node];mesh=scene.geometry[g];verts=trimesh.transform_points(mesh.vertices,m);faces=mesh.faces;v=verts[faces];uv=mesh.visual.uv[faces].mean(1);mat=mesh.visual.material;image=mat.baseColorTexture if hasattr(mat,'baseColorTexture') else mat.image;tex=np.asarray(image.convert('RGB'));u=(uv[:,0]%1*(tex.shape[1]-1)).astype(int);t=((1-uv[:,1])%1*(tex.shape[0]-1)).astype(int);color=tex[t,u]/255.;normal=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]);normal/=np.maximum(np.linalg.norm(normal,axis=1)[:,None],1e-12);shade=.50+.5*np.abs(normal@view);cols.extend(color*shade[:,None]);tris.extend(v@matrix)
    tris=np.array(tris);cols=np.array(cols);order=np.argsort(tris[:,:,2].mean(1));ax.add_collection(PolyCollection(tris[order,:,:2],facecolors=cols[order],edgecolors='none'));ax.autoscale();ax.set_aspect('equal');ax.set_xlim(-2.05,2.05);ax.set_ylim(-2.05,2.05);ax.axis('off');ax.set_title(title,color='white',fontweight='bold',fontsize=12)
    if show:
        bones=inspect_rig((ROOT/(stem+'.glb')).read_bytes())['bones'];pts={b['node']:np.array(b['position'])@matrix for b in bones}
        for b in bones:
            if b['parent'] is not None:
                a,c=pts[b['node']],pts[b['parent']];ax.plot([a[0],c[0]],[a[1],c[1]],color='#ffcc59',linewidth=2.2,zorder=3)
        for p in pts.values():ax.scatter(p[0],p[1],s=35,c='#ffe1a0',edgecolors='#a46a20',zorder=4)
fig.suptitle('FORMA MAKER STUDIO  /  Scheletro rigido locale',color='white',fontweight='bold',fontsize=17,y=.96);fig.text(.5,.05,'GLB reali • 5 parti • 5.640 triangoli • Texture UV originale • Overlay articolazioni',color='#b4c8db',ha='center',fontsize=10);fig.subplots_adjust(left=.01,right=.99,top=.80,bottom=.11,wspace=.02);fig.savefig(ROOT/'rig-preview.png',dpi=150,facecolor=fig.get_facecolor())
