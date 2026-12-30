import numpy as np, trimesh, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import to_rgb
from pathlib import Path
from numba import njit
@njit
def raster(tris, depth, colors, img, buf):
    H,W=buf.shape
    for i in range(len(tris)):
        a,b,c=tris[i]; d0,d1,d2=depth[i]; den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den)<1e-10: continue
        for y in range(max(0,int(np.floor(min(a[1],b[1],c[1])))),min(H,int(np.ceil(max(a[1],b[1],c[1])))+1)):
            for x in range(max(0,int(np.floor(min(a[0],b[0],c[0])))),min(W,int(np.ceil(max(a[0],b[0],c[0])))+1)):
                u=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den
                v=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den; w=1-u-v
                if min(u,v,w)>=-1e-7:
                    z=u*d0+v*d1+w*d2
                    if z>buf[y,x]:
                        buf[y,x]=z; img[y,x]=colors[i]
root=Path(__file__).resolve().parent
meshes={p.stem:trimesh.load(p,force='mesh') for p in root.glob('*.stl')}
colors={key:('#dcb16b' if 'gate' in key else '#72a9ba' if 'panel' in key else '#c6d9e3' if 'lid' in key else '#668ca7') for key in meshes}
def draw(ax,items,az=-55,el=37):
    a,e=np.deg2rad([az,el]); view=np.array([np.cos(e)*np.cos(a),np.cos(e)*np.sin(a),np.sin(e)]); right=np.array([-np.sin(a),np.cos(a),0]); up=np.cross(view,right)
    polys=[]; zs=[]; cs=[]
    for key,shift in items:
        m=meshes[key]; verts=m.triangles+np.array(shift); norm=m.face_normals; visible=norm@view>1e-8; verts=verts[visible]; norm=norm[visible]
        proj=np.stack([verts@right,verts@up],axis=-1); z=(verts@view); light=np.array([-.3,-.4,.86]); light/=np.linalg.norm(light); shade=.58+.42*np.clip(norm@light,0,1); color=np.array(to_rgb(colors[key])); rgb=np.clip(shade[:,None]*color[None,:]+.07,0,1)
        polys.extend(proj);zs.extend(z);cs.extend(rgb)
    polys=np.array(polys); mn=polys.min((0,1));mx=polys.max((0,1)); pad=(mx-mn).max()*.065;mn-=pad;mx+=pad
    sc=1800/(mx-mn).max(); W,H=np.ceil((mx-mn)*sc).astype(int); img=np.empty((H,W,3),dtype=np.float64);img[:]=np.array(to_rgb('#f4f6f7'));buf=np.full((H,W),-np.inf)
    raster((polys-mn)*sc,np.array(zs),np.array(cs),img,buf)
    ax.imshow(img,origin='lower',extent=(mn[0],mn[0]+W/sc,mn[1],mn[1]+H/sc));ax.set_aspect('equal');ax.axis('off');ax.set_facecolor('#f4f6f7')

def save(name,items,title,subtitle,az=-55,el=37):
    fig,ax=plt.subplots(figsize=(11,6.1),facecolor='#f4f6f7');draw(ax,items,az,el);fig.subplots_adjust(left=.025,right=.975,bottom=.065,top=.81);fig.text(.04,.94,title,fontsize=23,fontweight='bold',color='#20384a');fig.text(.04,.875,subtitle,fontsize=12,color='#435b6c');fig.text(.04,.035,'FORMA MAKER STUDIO  /  Geometria STL effettiva · mm · verifica geometrica, non fisica',fontsize=9,color='#526573');fig.savefig(root/name,dpi=150,facecolor=fig.get_facecolor());plt.close(fig)

z=(0,0,0)
keys=[k for k in meshes if k.endswith('-body') or 'gate' in k]
save('levels-open.png',[(k,z) for k in keys],'01 / Pavimenti a livelli differenti','Formicaio 174 × 87 × 26 mm · rialzi 6 e 3 mm · rampe integrali',az=-60,el=61)
from matplotlib.collections import LineCollection
fig,ax=plt.subplots(figsize=(11,4.2),facecolor='#f4f6f7');ax.set_facecolor('#f4f6f7')
for key,color,label in [('nest-levels-body','#456780','Corpo'),('nest-levels-panel','#168c9b','Lastra'),('nest-levels-lid','#b07826','Cornice')]:
 segs=trimesh.intersections.mesh_plane(meshes[key],plane_normal=[0,1,0],plane_origin=[0,0,0]);assert len(segs)>2
 ax.add_collection(LineCollection(segs[:,:,[0,2]],colors=color,linewidths=2,label=label))
ax.set_xlim(-92,92);ax.set_ylim(-1,30);ax.set_aspect('equal');ax.set_xlabel('X (mm)');ax.set_ylabel('Z (mm)');ax.grid(alpha=.15);ax.legend(loc='upper right',frameon=False)
ax.annotate('Rialzo 6 mm',xy=(0,8),xytext=(-8,15),arrowprops={'arrowstyle':'->','color':'#456780'},color='#456780',fontsize=10)
ax.annotate('Rampa 15 mm',xy=(-20,4.8),xytext=(-37,14),arrowprops={'arrowstyle':'->','color':'#456780'},color='#456780',fontsize=10)
fig.subplots_adjust(left=.07,right=.97,bottom=.18,top=.75);fig.text(.04,.93,'02 / Sezione reale del pavimento rialzato',fontsize=20,fontweight='bold',color='#20384a');fig.text(.04,.84,'Intersezione STL nel piano Y = 0 · quote nominali in mm',fontsize=11,color='#435b6c');fig.savefig(root/'levels-section.png',dpi=150,facecolor=fig.get_facecolor());plt.close(fig)
