"""CPU base-color UV preview of real GLB geometry; not a WebGL/PBR screenshot."""
from pathlib import Path
from io import BytesIO
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from forma.services.mesh_editing import load
ROOT=Path(__file__).parent

def render(name,direction,dim=500):
    doc,raw,_,parts=load((ROOT/(name+'.glb')).read_bytes());bv=doc['bufferViews'][doc['images'][0]['bufferView']];o=bv.get('byteOffset',0);tex=np.array(Image.open(BytesIO(raw[o:o+bv['byteLength']])).convert('RGB'))
    im=np.full((dim,dim,3),[27,37,48],dtype=np.uint8);depth=np.full((dim,dim),-np.inf)
    direction=np.array(direction,dtype=float);direction/=np.linalg.norm(direction);right=np.cross([0,0,1.],direction);right/=np.linalg.norm(right);up=np.cross(direction,right);matrix=np.stack([right,up,direction],axis=1);scale=dim/4.0
    pts=np.concatenate([a['POSITION'][f].reshape(-1,3) for a,f,_ in parts]);center=(pts.min(0)+pts.max(0))/2
    for attrs,f,m in parts:
        v=attrs['POSITION'];uv=attrs.get('TEXCOORD_0');vv=(v-center)@matrix;xy=vv[:,:2]*[scale,-scale]+dim/2
        for tri in f:
            q=xy[tri];z=vv[tri,2];lo=np.maximum(np.floor(q.min(0)).astype(int),0);hi=np.minimum(np.ceil(q.max(0)).astype(int),dim-1)
            if np.any(hi<lo):continue
            x,y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5);a,b,c=q;den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);
            if abs(den)<1e-10:continue
            w0=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/den;w1=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/den;w2=1-w0-w1;zz=w0*z[0]+w1*z[1]+w2*z[2];dd=depth[lo[1]:hi[1]+1,lo[0]:hi[0]+1];ok=(w0>=-1e-6)&(w1>=-1e-6)&(w2>=-1e-6)&(zz>dd)
            if not ok.any():continue
            dd[ok]=zz[ok]
            if uv is not None and m==0:
                uv0=uv[tri];u=w0*uv0[0,0]+w1*uv0[1,0]+w2*uv0[2,0];t=w0*uv0[0,1]+w1*uv0[1,1]+w2*uv0[2,1];color=tex[np.clip((t*(tex.shape[0]-1)).astype(int),0,tex.shape[0]-1),np.clip((u*(tex.shape[1]-1)).astype(int),0,tex.shape[1]-1)]
            else:color=np.array([185,191,201])
            n=np.cross(v[tri[1]]-v[tri[0]],v[tri[2]]-v[tri[0]]);n=n/(np.linalg.norm(n)+1e-10);light=direction*.65+up*.35;light/=np.linalg.norm(light);shade=.46+.54*abs(np.dot(n,light));patch=im[lo[1]:hi[1]+1,lo[0]:hi[0]+1];rgb=np.uint8(np.clip(color*shade,0,255));patch[ok]=rgb if rgb.ndim==1 else rgb[ok]
    return im


from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import trimesh

def cad(ax,name,color):
    m=trimesh.load(ROOT/(name+'.stl'),force='mesh');tri=m.triangles;n=m.face_normals;light=np.array([.3,-.6,.74]);light/=np.linalg.norm(light);shade=.45+.55*np.clip(n@light,0,1);cols=np.array(color)[None,:]*shade[:,None];ax.add_collection3d(Poly3DCollection(tri,facecolors=cols,edgecolor='none'))
    lo,hi=m.bounds;mid=(lo+hi)/2;span=max(hi-lo)*.62
    ax.set_xlim(mid[0]-span,mid[0]+span);ax.set_ylim(mid[1]-span,mid[1]+span);ax.set_zlim(mid[2]-span,mid[2]+span);ax.set_box_aspect((1,1,1));ax.view_init(28,-55);ax.set_axis_off()
fig=plt.figure(figsize=(13,5.1),facecolor='#1b2530');fig.suptitle('FORMA MAKER STUDIO  /  Fluidic & Channel Designer',color='white',fontsize=17,fontweight='bold',y=.96)
a=fig.add_subplot(131,projection='3d',facecolor='#1b2530');cad(a,'tube',[.36,.71,.83]);a.set_title('01  Tubo a T',color='white',fontsize=12,fontweight='bold');a.text2D(.5,.02,'Ø interno 4 mm  •  3 bocche aperte',ha='center',transform=a.transAxes,color='#b5c8da',fontsize=10)
a=fig.add_subplot(132,projection='3d',facecolor='#1b2530');cad(a,'manifold-section',[.70,.78,.85]);a.set_title('02  Distributore CAD in sezione',color='white',fontsize=12,fontweight='bold');a.text2D(.5,.02,'Blocco 40 × 40 × 40 mm',ha='center',transform=a.transAxes,color='#b5c8da',fontsize=10)
a=fig.add_subplot(133);a.imshow(render('negative',[.15,5,1.1]));a.axis('off');a.set_title('03  Canale nella forma organica',color='white',fontsize=12,fontweight='bold');a.text(.5,.015,'Vani elettronici e canale separati',ha='center',transform=a.transAxes,color='#b5c8da',fontsize=10)
fig.text(.5,.03,'Geometrie STL e GLB realmente generate  •  Sezioni dimostrative, non verifica di tenuta',ha='center',color='#b5c8da',fontsize=10);fig.subplots_adjust(left=.01,right=.99,top=.81,bottom=.10,wspace=.02);fig.savefig(ROOT/'fluidic-preview.png',dpi=155,facecolor=fig.get_facecolor())
