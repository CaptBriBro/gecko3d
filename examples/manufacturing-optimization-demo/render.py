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




import json
report=json.loads((ROOT/'report.json').read_text());rr=report['reports'];final=rr['final-drained'];probe=final['drainage']['clearance_probe']
fig,axs=plt.subplots(2,3,figsize=(14,9),facecolor='#1b2530');fig.suptitle('FORMA MAKER STUDIO  /  Manufacturing Optimization',color='white',fontsize=18,fontweight='bold',y=.975)
for ax,(name,direction,title,sub) in zip(axs[0],[('uniform-section',[.15,5,1.1],'01  Gyroid uniforme',f"{100*rr['uniform']['removed_fraction']:.2f}% volume rimosso"),('reinforced-section',[.15,5,1.1],'02  Rinforzo graduale',f"{100*rr['reinforced']['removed_fraction']:.2f}% volume rimosso"),('final-drained-section',[.15,5,1.1],'03  Target finale drenato',f"{100*final['removed_fraction']:.2f}% • target 11% • {len(final['drainage']['ports'])} porte")]):
    ax.imshow(render(name,direction,dim=500));ax.axis('off');ax.set_title(title,color='white',fontsize=13,fontweight='bold');ax.text(.5,-.025,sub,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=10)
for ax in axs[1]:ax.set_facecolor('#253440');ax.tick_params(colors='#b5c8da');[s.set_color('#526271') for s in ax.spines.values()]
ax=axs[1,0];ax.bar(['Uniforme','Rinforzato','Target finale'],[100*r['removed_fraction'] for r in rr.values()],color=['#76a4bf','#87a994','#d6a044']);ax.set_ylabel('Volume rimosso (%)',color='white');ax.set_title('04  Confronto volume reale',color='white');ax.tick_params(axis='x',labelrotation=12)
ax=axs[1,1];counts=[probe['accessible_center_voxels'],probe['unreachable_center_voxels'],probe['below_clearance_voxels']];ax.barh(['Accessibili','Non raggiunti','Sotto soglia'],counts,color=['#87a994','#d6a044','#8993a0']);ax.set_title('05  Sonda discreta Ø3 mm',color='white');ax.set_xlabel('Voxel dei nuovi vuoti',color='white')
ax=axs[1,2];import trimesh
m=trimesh.load(ROOT/'print.3mf',force='mesh');b=m.bounds;ax.add_patch(plt.Rectangle((0,0),220,220,fill=False,edgecolor='#76a4bf',linewidth=2));ax.add_patch(plt.Rectangle(b[0,:2],*(b[1,:2]-b[0,:2]),facecolor='#87a994',edgecolor='white'));ax.set_xlim(-5,225);ax.set_ylim(-5,225);ax.set_aspect('equal');ax.set_title('06  Ingombro sul piatto 220 × 220',color='white');ax.set_xlabel('X (mm)',color='white');ax.set_ylabel('Y (mm)',color='white')
fig.text(.5,.025,'Sezioni reali dei GLB • indicatori voxel e ingombro dal 3MF • nessun G-code o prova di stampa',ha='center',color='#b5c8da',fontsize=10);fig.subplots_adjust(left=.075,right=.98,top=.90,bottom=.12,wspace=.37,hspace=.32);fig.savefig(ROOT/'preview.png',dpi=150,facecolor=fig.get_facecolor())
