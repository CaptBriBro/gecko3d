"""Render exact STEP geometry after reimport; visualization only."""
from pathlib import Path
import cadquery as cq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np

root=Path(__file__).resolve().parent
fig=plt.figure(figsize=(10.5,4.7),facecolor='white')
for i,(label,dia) in enumerate([('before',20),('after',30)],1):
    ax=fig.add_subplot(1,2,i,projection='3d',computed_zorder=False)
    shape=cq.importers.importStep(str(root/f'{label}.step')).val()
    v,tri=shape.tessellate(.04,.12)
    xyz=np.array([p.toTuple() for p in v]); polys=xyz[np.array(tri)]
    normal=np.cross(polys[:,1]-polys[:,0],polys[:,2]-polys[:,0]); length=np.linalg.norm(normal,axis=1);normal/=np.maximum(length[:,None],1e-12)
    light=np.array([-.35,-.45,.82]);light/=np.linalg.norm(light)
    shade=.58+.42*np.maximum(normal@light,0); colors=np.clip(np.array([.38,.66,.82])*shade[:,None],0,1)
    coll=Poly3DCollection(polys,facecolors=colors,edgecolor='none',linewidth=0,antialiased=False)
    ax.add_collection3d(coll);ax.set_xlim(-16,16);ax.set_ylim(-6,6);ax.set_zlim(-1,5);ax.set_box_aspect((32,12,6));ax.view_init(elev=49,azim=-65);ax.set_axis_off()
    fig.text(.25 if i==1 else .75,.82,f'Larghezza piastra: {dia} mm\nForo a X = −5 mm · volume {shape.Volume():.2f} mm³',ha='center',va='center',fontsize=12)
fig.suptitle('Riferimento locale alla faccia — modifica a monte',fontsize=16,fontweight='semibold',y=.97)
fig.text(.5,.06,'Geometrie B-rep STEP reimportate e tassellate · Piastra 20 → 30 mm; foro invariato',ha='center',fontsize=11,color='#405166')
fig.subplots_adjust(left=.01,right=.99,top=.73,bottom=.10,wspace=.02)
fig.savefig(root/'geometry.png',dpi=150)
