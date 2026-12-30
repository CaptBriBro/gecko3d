"""CPU plot from exported triangles. No invented geometry."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import trimesh
ROOT=Path(__file__).parent
rep=json.loads((ROOT/'report.json').read_text())['reports']
fig=plt.figure(figsize=(14,9),facecolor='#17232e')
fig.suptitle('FORMA MAKER STUDIO  /  Fluidic Designer avanzato',color='white',fontsize=20,fontweight='bold',y=.965)

def draw(index,name,title,subtitle,color,view=(27,-60),ports=None):
    ax=fig.add_subplot(2,2,index,projection='3d',facecolor=fig.get_facecolor())
    m=trimesh.load(ROOT/(name+'.stl'),force='mesh');tri=m.triangles;n=m.face_normals
    light=np.array([.3,.6,.74] if index==4 else [.3,-.6,.74]);light/=np.linalg.norm(light);shade=.43+.57*np.clip(n@light,0,1);cols=np.array(color)[None,:]*shade[:,None]
    ax.add_collection3d(Poly3DCollection(tri,facecolors=cols,edgecolor='none'))
    lo,hi=m.bounds;mid=(lo+hi)/2;span=max(hi-lo)*.45
    ax.set_xlim(mid[0]-span,mid[0]+span);ax.set_ylim(mid[1]-span,mid[1]+span);ax.set_zlim(mid[2]-span,mid[2]+span);ax.set_box_aspect((1,1,1));ax.view_init(*view);ax.set_axis_off()
    if ports:
        for p in ports:
            x,y,z=p['point_mm'];ax.scatter(x,y,z,s=45,c='#efbd6c',depthshade=False,edgecolors='white',linewidths=.6)
    ax.set_title(title,color='white',fontsize=13,fontweight='bold',pad=2)
    ax.text2D(.5,.015,subtitle,ha='center',transform=ax.transAxes,color='#bdd0df',fontsize=10)
    return ax

draw(1,'bend-part','01  Tubazione CAD con curva tangente','Ø interno 4 mm  •  R10  •  lunghezza 55,71 mm',[.34,.73,.85],view=(40,-115))
draw(2,'reducer-section','02  Riduttore coassiale in sezione','Ø 8 → 4 mm  •  transizione 12 mm  •  collari 6 mm',[.80,.72,.48],view=(18,-65))
draw(3,'channel-section','03  Condotto organico passante in sezione','Due aperture  •  Ø nominale 3 mm  •  R6',[.43,.68,.59],view=(83,-90),ports=rep['organic']['ports'])
draw(4,'cavity-section','04  Vani e condotto in sezione verticale','Cavità interne preservate  •  derivato neutro voxel 0,5 mm',[.43,.68,.59],view=(8,90))
fig.text(.5,.027,'Rendering da STL effettivi  •  Sezioni dimostrative  •  Nessuna certificazione di tenuta o pressione',ha='center',fontsize=11,color='#bdd0df')
fig.subplots_adjust(left=.01,right=.99,top=.90,bottom=.07,wspace=.04,hspace=.10)
fig.savefig(ROOT/'advanced-fluidic-preview.png',dpi=140,facecolor=fig.get_facecolor())
