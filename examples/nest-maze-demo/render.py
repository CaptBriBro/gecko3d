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
colors={'A-body':'#668ca7','B-body':'#769e95','A-lid':'#b9d1df','B-lid':'#c5dcd6','A-gate_left':'#dcb16b','A-gate_right':'#dcb16b','B-gate_left':'#dcb16b','B-gate_right':'#dcb16b'}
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
save('maze-pair.png',[(k,z) for k in meshes if 'lid' not in k],'01 / Due moduli a labirinto','102 × 64 + 120 × 70 mm · 5 + 4 camere · coperchi omessi',az=-60,el=48)
save('maze-exploded.png',[('A-body',z),('A-lid',(0,0,45)),('A-gate_left',(0,0,16)),('A-gate_right',(0,0,20))],'02 / Modulo A esploso','Cinque camere disuguali · otto viti del coperchio · porticine indipendenti',az=-65,el=40)
# Actual horizontal section through the internal low passage voids.
fig,ax=plt.subplots(figsize=(11,6),facecolor='#f4f6f7');ax.set_facecolor('#f4f6f7')
sec=meshes['A-body'].section(plane_origin=[0,0,5],plane_normal=[0,0,1]);assert sec is not None
for line in sec.discrete:ax.plot(line[:,0],line[:,1],color='#456780',linewidth=2)
# Overlay illustrative path through known nominal pass centers; not an animal simulation.
ax.plot([-43,-29,-12,10,28,44],[14,14,-14,14,-14,-14],color='#d18c26',linestyle='--',linewidth=1.6,marker='o',label='Tracciato indicativo fra i passaggi')
for j,(x,w) in enumerate(zip([-38.5,-20.5,-1,19,38],[17,15,20,16,18])):ax.text(x,22,f'C{j+1}\n{w} mm',ha='center',va='center',fontsize=10,color='#20384a')
ax.set_aspect('equal');ax.set_xlim(-55,62);ax.set_ylim(-37,37);ax.set_xlabel('X [mm]');ax.set_ylabel('Y [mm]');ax.legend(loc='lower center',fontsize=9);ax.grid(alpha=.12);fig.suptitle('03 / Sezione reale del corpo a Z = 5 mm',fontsize=20,fontweight='bold',color='#20384a');fig.text(.5,.91,'Passaggi 8 × 6 mm · sfalsamento alternato ±14 mm · porte esterne a quota superiore',ha='center',fontsize=11,color='#435b6c');fig.subplots_adjust(top=.85,bottom=.15);fig.savefig(root/'maze-section.png',dpi=150,facecolor=fig.get_facecolor());plt.close(fig)
