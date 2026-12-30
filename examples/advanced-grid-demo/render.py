"""CPU base-color/neutral material render of exported GLB and STL; not GUI screenshot."""
from pathlib import Path
from io import BytesIO
import json
import numpy as np
import trimesh
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from forma.services.mesh_editing import load
ROOT=Path(__file__).parent

def render(name,dim=340):
    doc,raw,_,parts=load((ROOT/(name+'.glb')).read_bytes());tex=None
    if doc.get('images'):
        bv=doc['bufferViews'][doc['images'][0]['bufferView']];o=bv.get('byteOffset',0);tex=np.array(Image.open(BytesIO(raw[o:o+bv['byteLength']])).convert('RGB'))
    im=np.full((dim,dim,3),[27,37,48],dtype=np.uint8);depth=np.full((dim,dim),-np.inf)
    direction=np.array([0,1,.04],dtype=float);direction/=np.linalg.norm(direction);right=np.cross([0,0,1.],direction);right/=np.linalg.norm(right);up=np.cross(direction,right);matrix=np.stack([right,up,direction],axis=1)
    pts=np.concatenate([a['POSITION'][f].reshape(-1,3) for a,f,_ in parts]);center=(pts.min(0)+pts.max(0))/2;pr=(pts-center)@matrix;scale=.86*dim/max(np.ptp(pr[:,0]),np.ptp(pr[:,1]));zrange=max(np.ptp(pr[:,2]),1e-8);zmin=pr[:,2].min()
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
            if uv is not None and m==0 and tex is not None:
                uv0=uv[tri];u=w0*uv0[0,0]+w1*uv0[1,0]+w2*uv0[2,0];t=w0*uv0[0,1]+w1*uv0[1,1]+w2*uv0[2,1];color=tex[np.clip((t*(tex.shape[0]-1)).astype(int),0,tex.shape[0]-1),np.clip((u*(tex.shape[1]-1)).astype(int),0,tex.shape[1]-1)]
            else:color=np.array([178,201,194])
            n=np.cross(v[tri[1]]-v[tri[0]],v[tri[2]]-v[tri[0]]);n=n/(np.linalg.norm(n)+1e-10);light=direction*.75+up*.25;light/=np.linalg.norm(light);shade=(.40+.60*abs(np.dot(n,light)))*(.25+.75*np.clip((zz-zmin)/zrange,0,1));patch=im[lo[1]:hi[1]+1,lo[0]:hi[0]+1];rgb=np.uint8(np.clip(color*shade[:,:,None],0,255));patch[ok]=rgb[ok]
    return im

def main():
    rep=json.loads((ROOT/'report.json').read_text());bg='#1b2530';fig,axs=plt.subplots(1,4,figsize=(14,4.7),facecolor=bg)
    fig.suptitle('FORMA MAKER STUDIO  /  Griglia proiettata su gusci curvi',color='white',fontsize=16,fontweight='bold',y=.975)
    names=[('source','Originale texturizzato','Sorgente invariata'),('organic-hex','Esagonale','4 aperture'),('organic-triangle','Triangolare','17 aperture'),('ellipsoid-variable','Voronoi a due densità','Altro guscio · 6 aperture')]
    for ax,(name,title,sub) in zip(axs,names):
        if name in rep:sub=f"{rep[name]['holes']} aperture · −{100*rep[name]['removed_fraction']:.1f}% voxel" if name!='ellipsoid-variable' else f"Altro guscio · {rep[name]['holes']} aperture"
        ax.imshow(render(name));ax.axis('off');ax.set_title(title,color='white',fontsize=11,fontweight='bold');ax.text(.5,-.05,sub,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=9)
    fig.text(.5,.035,'Rendering CPU delle geometrie GLB effettive • Derivati voxel in materiale neutro, sorgente UV conservata separatamente',ha='center',color='#b5c8da',fontsize=10)
    fig.subplots_adjust(left=.012,right=.988,top=.81,bottom=.12,wspace=.02);fig.savefig(ROOT/'organic-grid-preview.png',dpi=150,facecolor=bg);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(12,4.2),layout='constrained')
    for name,title,ax in zip(['cad-diamond','cad-triangle','cad-voronoi'],['Romboidale','Triangolare','Voronoi · doppia densità'],axes):
        r=rep[name];m=trimesh.load(ROOT/f'{name}.stl',force='mesh');tri=m.triangles[(m.face_normals[:,2]>.999)&(np.abs(m.triangles[:,:,2]-3).max(axis=1)<.001)]
        ax.add_collection(PolyCollection(tri[:,:,:2],facecolors='#4f8d9f',edgecolors='none'));ax.set_aspect('equal');ax.set(xlim=(-32,32),ylim=(-22,22),xlabel='mm',ylabel='mm');ax.set_title(f"{title}\n{r['holes']} aperture · −{100*r['body_fraction']:.1f}% materiale")
    fig.suptitle('Griglie CAD avanzate — proiezione delle superfici STL effettive\n60 × 40 × 3 mm · zona piena protetta · passo 10 mm (7 mm a destra nel Voronoi)');fig.savefig(ROOT/'cad-grid-preview.png',dpi=170);plt.close(fig)
if __name__=='__main__':main()
