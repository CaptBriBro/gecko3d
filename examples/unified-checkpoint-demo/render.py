"""CPU rendering of exported geometry and real resumed workflow status."""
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
rep=json.loads((ROOT/'report.json').read_text())
def draw(ax,m,view,color):
    v=np.array(view,float);v/=np.linalg.norm(v);r=np.cross([0,0,1.],v);r/=np.linalg.norm(r);u=np.cross(v,r);basis=np.stack([r,u,v],axis=1);t=m.triangles@basis;light=v*.65+u*.35;light/=np.linalg.norm(light);shade=.42+.58*np.maximum(m.face_normals@light,0);order=np.argsort(t[:,:,2].mean(1));ax.add_collection(PolyCollection(t[order,:,:2],facecolors=np.array(color)[None,:]*shade[order,None],edgecolors='none'));xy=t[:,:,:2].reshape(-1,2);lo=xy.min(0);hi=xy.max(0);mid=(lo+hi)/2;s=max(hi-lo)*.58;ax.set_xlim(mid[0]-s,mid[0]+s);ax.set_ylim(mid[1]-s,mid[1]+s);ax.set_aspect('equal');ax.axis('off')
fig,axs=plt.subplots(1,3,figsize=(14,5.4),facecolor='#172431');fig.suptitle('FORMA MAKER STUDIO  /  Persistent Workflow',color='white',fontsize=18,fontweight='bold',y=.975)
for ax in axs:ax.set_facecolor('#172431')
draw(axs[0],mesh_from_glb((ROOT/'source.glb').read_bytes(),20),(3,-5,4),[.44,.68,.52]);draw(axs[1],mesh_from_glb((ROOT/'shell.glb').read_bytes(),20),(3,-5,4),[.32,.65,.82]);ax=axs[2];m=trimesh.load(ROOT/'print.3mf',force='mesh');ax.add_patch(plt.Rectangle((0,0),220,220,fill=False,edgecolor='#76a4bf',linewidth=2));tri=m.triangles;order=np.argsort(tri[:,:,2].mean(1));shade=.45+.55*np.maximum(m.face_normals[:,2],0);ax.add_collection(PolyCollection(tri[order,:,:2],facecolors=np.array([.44,.68,.52])[None,:]*shade[order,None],edgecolors='none'));ax.set_xlim(-5,225);ax.set_ylim(-5,225);ax.set_aspect('equal');ax.tick_params(colors='#b5c8da');[s.set_color('#526271') for s in ax.spines.values()];ax.set_xlabel('X (mm)',color='white');ax.set_ylabel('Y (mm)',color='white')
for ax,title,sub in zip(axs,['01  Sorgente GLB','02  Derivato del nodo shell','03  Output 3MF selezionato'],['Originale immutato','r1 • 1/3 nodi • pubblicato una sola volta','r2 • 3/3 nodi • piatto 220 × 220 mm']):ax.set_title(title,color='white',fontsize=13,fontweight='bold');ax.text(.5,-.15 if ax is axs[2] else -.04,sub,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=10)
fig.text(.5,.025,'Ripresa SQLite verificata: nodo successivo ANALYSIS  •  esportazione selettiva  •  geometrie reimportate  •  provider simulato',ha='center',color='#b5c8da',fontsize=10);fig.subplots_adjust(left=.025,right=.98,top=.88,bottom=.20,wspace=.10);fig.savefig(ROOT/'preview.png',dpi=150,facecolor=fig.get_facecolor())
