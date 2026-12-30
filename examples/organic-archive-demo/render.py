from pathlib import Path
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np
ROOT=Path(__file__).parent
fig=plt.figure(figsize=(10.5,5.6),facecolor='white');fig.suptitle('Forma Maker Studio · Archivio GLB non distruttivo',fontsize=17,fontweight='bold',y=.97)
for i,(file,title) in enumerate([('original.glb','Originale · 3 mesh'),('part-left.glb','Derivato · 1 mesh')]):
    ax=fig.add_subplot(1,2,i+1,projection='3d');scene=trimesh.load_scene(ROOT/file);colors=['#557ca1','#d5a25c','#82a298']
    for j,m in enumerate(scene.dump()):
        v=np.asarray(m.vertices)*1000;faces=np.asarray(m.faces)
        poly=Poly3DCollection(v[faces],facecolor=colors[j%len(colors)] if i==0 else colors[1],edgecolor='#24394b',linewidth=.08,alpha=.97);ax.add_collection3d(poly)
    ax.set_xlim(-66,66);ax.set_ylim(-45,45);ax.set_zlim(-8,66);ax.set_box_aspect((132,90,74));ax.view_init(22,-62);fig.text(.27 if i==0 else .73,.88,title,ha='center',fontsize=12,fontweight='medium');ax.set_xlabel('mm');ax.set_ylabel('mm');ax.set_zlabel('')
fig.text(.5,.04,'Geometrie sintetiche locali rilette dai GLB archiviati · non output Tripo né segmentazione automatica',ha='center',fontsize=10,color='#465564');fig.subplots_adjust(left=.01,right=.97,top=.81,bottom=.10,wspace=.10);fig.savefig(ROOT/'archive-preview.png',dpi=150)
