"""CPU base-color texture rasterizer; no browser/GPU needed. Uses indexed triangles from GLB."""
from pathlib import Path
from io import BytesIO
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from forma.services.mesh_segmentation import unpack,accessor
ROOT=Path(__file__).parent

def load(name):
    doc,raw=unpack((ROOT/name).read_bytes());p=[]
    for mesh in doc['meshes']:
        prim=mesh['primitives'][0];v=accessor(doc,raw,prim['attributes']['POSITION'],'VEC3',{5126},600000);a=doc['accessors'][prim['attributes']['TEXCOORD_0']];bv=doc['bufferViews'][a['bufferView']];uv=np.frombuffer(raw,'<f4',a['count']*2,bv.get('byteOffset',0)).reshape(-1,2);f=accessor(doc,raw,prim['indices'],'SCALAR',{5125},600000).reshape(-1,3);p.append((v,uv,f))
    bv=doc['bufferViews'][doc['images'][0]['bufferView']];o=bv.get('byteOffset',0);tex=np.array(Image.open(BytesIO(raw[o:o+bv['byteLength']])).convert('RGB'));return p,tex

def render(parts,tex,*,colors=False,explode=False,dim=600):
    im=np.full((dim,dim,3),[27,37,48],dtype=np.uint8);depth=np.full((dim,dim),-np.inf)
    direction=np.array([3.,-5.,1.4]);direction/=np.linalg.norm(direction);right=np.cross([0,0,1.],direction);right/=np.linalg.norm(right);up=np.cross(direction,right);matrix=np.stack([right,up,direction],axis=1);scale=dim/5.3
    palette=np.array([[69,154,183],[226,168,67],[174,106,187],[87,184,126],[212,100,98],[153,164,188]])
    for i,(v,uv,f) in enumerate(parts):
        c=v[np.unique(f)].mean(0);shift=(c/(np.linalg.norm(c)+1e-10))*.44 if explode else 0;vv=(v+shift)@matrix;xy=vv[:,:2]*[scale,-scale]+dim/2
        for tri in f:
            q=xy[tri];z=vv[tri,2];lo=np.maximum(np.floor(q.min(0)).astype(int),0);hi=np.minimum(np.ceil(q.max(0)).astype(int),dim-1)
            if np.any(hi<lo):continue
            x,y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5);a,b,c0=q;den=(b[1]-c0[1])*(a[0]-c0[0])+(c0[0]-b[0])*(a[1]-c0[1]);
            if abs(den)<1e-10:continue
            w0=((b[1]-c0[1])*(x-c0[0])+(c0[0]-b[0])*(y-c0[1]))/den;w1=((c0[1]-a[1])*(x-c0[0])+(a[0]-c0[0])*(y-c0[1]))/den;w2=1-w0-w1;zz=w0*z[0]+w1*z[1]+w2*z[2];dd=depth[lo[1]:hi[1]+1,lo[0]:hi[0]+1];ok=(w0>=-1e-6)&(w1>=-1e-6)&(w2>=-1e-6)&(zz>dd)
            if not ok.any():continue
            dd[ok]=zz[ok];uvt=uv[tri];u=w0*uvt[0,0]+w1*uvt[1,0]+w2*uvt[2,0];t=w0*uvt[0,1]+w1*uvt[1,1]+w2*uvt[2,1];color=palette[i%len(palette)] if colors else tex[np.clip((t*(tex.shape[0]-1)).astype(int),0,tex.shape[0]-1),np.clip((u*(tex.shape[1]-1)).astype(int),0,tex.shape[1]-1)];n=np.cross(v[tri[1]]-v[tri[0]],v[tri[2]]-v[tri[0]]);n=n/(np.linalg.norm(n)+1e-10);light=np.array([-.35,-.65,.85]);light/=np.linalg.norm(light);shade=.50+.5*abs(np.dot(n,light));patch=im[lo[1]:hi[1]+1,lo[0]:hi[0]+1];rgb=np.uint8(np.clip(color*shade,0,255));patch[ok]=rgb if colors else rgb[ok]
    return im

original,tex=load('original.glb');parts,_=load('geodesic.glb');fig,axs=plt.subplots(1,3,figsize=(12,5),facecolor='#1b2530');fig.suptitle('FORMA MAKER STUDIO  /  Segmentazione locale con texture',color='white',fontsize=16,fontweight='bold',y=.96)
for ax,img,title,sub in zip(axs,[render(original,tex),render(parts,tex,colors=True),render(parts,tex,explode=True)],['01  Originale','02  Regioni geodetiche','03  Parti texturizzate'],['Texture UV incorporata','5 regioni · 5.640 triangoli','Vista esplosa illustrativa, stessi UV']):
    ax.imshow(img);ax.axis('off');ax.set_title(title,color='white',fontsize=12,fontweight='bold',pad=8);ax.text(.5,-.025,sub,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=9)
fig.subplots_adjust(left=.02,right=.98,top=.88,bottom=.08,wspace=.02);fig.savefig(ROOT/'segmentation.png',dpi=150,facecolor=fig.get_facecolor())
