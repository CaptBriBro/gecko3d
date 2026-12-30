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
colors={key:('#dcb16b' if 'gate' in key else '#b9d1df' if 'lid' in key else '#668ca7') for key in meshes}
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
save('curved-nest-open.png',[(k,z) for k in meshes if 'lid' not in k],'01 / Pareti curve e ingressi multipli','174 × 87 × 26 mm · 8 fissaggi · 3 attacchi · 6 aperture interne',az=-60,el=61)
save('curved-nest-exploded.png',[(k,(0,0,38) if 'lid' in k else z) for k in meshes],'02 / Coperchio e colonnine','Corpo, coperchio e tre porticine indipendenti · vista esplosa',az=-62,el=36)
# Horizontal intersection of the actual exported STL with the plane Z=5 mm.
from matplotlib.collections import LineCollection
segs=trimesh.intersections.mesh_plane(meshes['A-body'],plane_normal=[0,0,1],plane_origin=[0,0,5])
assert len(segs)>10
fig,ax=plt.subplots(figsize=(11,6.1),facecolor='#f4f6f7');ax.set_facecolor('#f4f6f7')
ax.add_collection(LineCollection(segs[:,:,:2],colors='#456780',linewidths=2.2));ax.autoscale();ax.set_aspect('equal');ax.axis('off');ax.margins(.05)
fig.subplots_adjust(left=.025,right=.975,bottom=.07,top=.81);fig.text(.04,.94,'03 / Sezione orizzontale reale',fontsize=23,fontweight='bold',color='#20384a');fig.text(.04,.875,'Quota Z = 5 mm · passaggi multipli sotto gli architravi',fontsize=12,color='#435b6c');fig.text(.04,.035,'FORMA MAKER STUDIO / Intersezione del modello STL con il piano XY · mm',fontsize=9,color='#526573');fig.savefig(root/'curved-nest-section.png',dpi=150,facecolor=fig.get_facecolor());plt.close(fig)
