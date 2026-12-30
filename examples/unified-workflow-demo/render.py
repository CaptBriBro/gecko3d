"""CPU rendering from actual workflow outputs, not GUI screenshots."""
from pathlib import Path
import json
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from forma.services.lattice_manufacturing import mesh_from_glb
ROOT=Path(__file__).parent
rep=json.loads((ROOT/'manifest.json').read_text());nodes={n['id']:n for n in rep['completed']}

def draw(ax,items,view):
    v=np.array(view,float);v/=np.linalg.norm(v);r=np.cross([0,0,1.],v);r/=np.linalg.norm(r);u=np.cross(v,r);basis=np.stack([r,u,v],axis=1);ts=[];cs=[]
    for m,color,shift in items:
        tri=m.triangles+np.array(shift);n=m.face_normals;light=v*.65+u*.35;light/=np.linalg.norm(light);shade=.43+.57*np.maximum(n@light,0);ts.append(tri@basis);cs.append(np.array(color)[None,:]*shade[:,None])
    t=np.concatenate(ts);c=np.concatenate(cs);order=np.argsort(t[:,:,2].mean(1));ax.add_collection(PolyCollection(t[order,:,:2],facecolors=np.clip(c[order],0,1),edgecolors='none'));xy=t[:,:,:2].reshape(-1,2);lo=xy.min(0);hi=xy.max(0);mid=(lo+hi)/2;size=max(hi-lo)*.55;ax.set_xlim(mid[0]-size,mid[0]+size);ax.set_ylim(mid[1]-size,mid[1]+size);ax.set_aspect('equal');ax.axis('off')

def load(name):return trimesh.load(ROOT/name,force='mesh')
blue=[.32,.65,.82];green=[.44,.68,.52];gold=[.87,.69,.36];grey=[.74,.78,.81];zero=(0,0,0)
fig,axs=plt.subplots(2,3,figsize=(14,9),facecolor='#1b2530');fig.suptitle('FORMA MAKER STUDIO  /  Unified Workflow',color='white',fontsize=18,fontweight='bold',y=.975)
for ax in axs.flat:ax.set_facecolor('#1b2530')
draw(axs[0,0],[(mesh_from_glb((ROOT/'source.glb').read_bytes(),20),green,zero)],(3,-5,4))
draw(axs[0,1],[(load('case-1.stl'),blue,zero),(load('case-2.stl'),grey,(0,0,12))],(3,-5,4))
draw(axs[0,2],[(mesh_from_glb((ROOT/'lattice-section.glb').read_bytes(),20),green,zero)],(.15,5,1.1))
r=nodes['analysis']['review']['report'];colors=np.array([[27,37,48],[135,169,148],[227,173,72],[84,141,184],[189,101,114]])/255;codes=np.array(r['section']['codes']);axs[1,0].imshow(colors[codes.T],origin='lower',interpolation='nearest');axs[1,0].axis('off')
ax=axs[1,1];m=load('print-print.3mf');ax.add_patch(plt.Rectangle((0,0),220,220,fill=False,edgecolor='#76a4bf',linewidth=2));tri=m.triangles;order=np.argsort(tri[:,:,2].mean(1));shade=.45+.55*np.maximum(m.face_normals[:,2],0);ax.add_collection(PolyCollection(tri[order,:,:2],facecolors=np.array(green)[None,:]*shade[order,None],edgecolors='none'));ax.set_xlim(-5,225);ax.set_ylim(-5,225);ax.set_aspect('equal');ax.tick_params(colors='#b5c8da');[s.set_color('#526271') for s in ax.spines.values()];ax.set_xlabel('X (mm)',color='white');ax.set_ylabel('Y (mm)',color='white')
draw(axs[1,2],[(load('tube-part.stl'),blue,zero)],(-2,-5,5))
labels=[('INPUT  Forma organica','Sorgente GLB originale, scala 20 mm/u'),('01  CAD/ECAD','Case rigenerato dopo spostamento U2'),('02  Reticolo drenato','Sezione reale del derivato approvato'),('03  Analisi','Mappa voxel di spessore e supporto'),('04  Preparazione slicer','Stesso hash mesh del nodo di analisi'),('05  Fluidica','Ramo CAD indipendente: tubo R10')]
for ax,(title,sub) in zip(axs.flat,labels):ax.set_title(title,color='white',fontsize=13,fontweight='bold');ax.text(.5,-.20 if ax is axs[1,1] else -.06,sub,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=10)
fig.text(.5,.025,'Workflow manuale approvato nodo per nodo • geometrie e mappe reali • nessun provider live o prova fisica',ha='center',color='#b5c8da',fontsize=10);fig.subplots_adjust(left=.035,right=.98,top=.90,bottom=.15,wspace=.12,hspace=.30);fig.savefig(ROOT/'preview.png',dpi=150,facecolor=fig.get_facecolor())
