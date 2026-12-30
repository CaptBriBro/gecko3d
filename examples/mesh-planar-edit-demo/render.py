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
    direction=np.array(direction,dtype=float);direction/=np.linalg.norm(direction);right=np.cross([0,0,1.],direction);right/=np.linalg.norm(right);up=np.cross(direction,right);matrix=np.stack([right,up,direction],axis=1);scale=dim/4.2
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

fig,axs=plt.subplots(1,4,figsize=(14,4.7),facecolor='#1b2530');fig.suptitle('FORMA MAKER STUDIO  /  Taglio e chiusura planare',color='white',fontsize=17,fontweight='bold',y=.96)
for ax,(name,direction,title,sub) in zip(axs,[('original',[3,-5,1.4],'01  Originale','5.640 triangoli'),('positive',[3,-5,-4],'02  Parte superiore','2.998 triangoli · chiusa'),('negative',[3,-5,4],'03  Parte inferiore','3.118 triangoli · chiusa'),('opened',[3,-5,-4],'04  Prima della riparazione','120 spigoli aperti')]):
    ax.imshow(render(name,direction));ax.axis('off');ax.set_title(title,color='white',fontsize=11,fontweight='bold');ax.text(.5,-.035,sub,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=9)
fig.text(.5,.035,'Texture UV originale conservata • Facce nuove: materiale neutro • Rendering CPU dei GLB reali',ha='center',color='#b5c8da',fontsize=10)
fig.subplots_adjust(left=.015,right=.985,top=.88,bottom=.12,wspace=.02);fig.savefig(ROOT/'planar-edit.png',dpi=150,facecolor=fig.get_facecolor())
