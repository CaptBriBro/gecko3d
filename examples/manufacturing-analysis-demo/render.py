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
from matplotlib.colors import ListedColormap,BoundaryNorm
from matplotlib.patches import Patch
report=json.loads((ROOT/'report.json').read_text());analyses=report['analyses'];r=report['reports']['automatic']
fig,axs=plt.subplots(2,3,figsize=(14,9),facecolor='#1b2530');fig.suptitle('FORMA MAKER STUDIO  /  Manufacturing Analysis',color='white',fontsize=18,fontweight='bold',y=.975)
for ax,(name,direction,title,sub) in zip(axs[0],[('sealed-section',[.15,5,1.1],'01  Gyroid sigillato','3 regioni vuote chiuse'),('automatic',[3,5,.25],'02  Drenaggio automatico','2 porte Ø6 mm • 2 tentativi'),('automatic-section',[.15,5,1.1],'03  Sezione reale','100% nuovi vuoti connessi sulla griglia')]):
    ax.imshow(render(name,direction,dim=500));ax.axis('off');ax.set_title(title,color='white',fontsize=13,fontweight='bold');ax.text(.5,-.025,sub,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=10)
colors=['#26313b','#87a994','#e3ad48','#548db8','#bd6572'];cmap=ListedColormap(colors);norm=BoundaryNorm(np.arange(-.5,5.5),cmap.N)
for ax,key,title in zip(axs[1],['source','sealed','automatic'],['04  Originale','05  Reticolo sigillato','06  Reticolo drenato']):
    a=analyses[key];s=a['section'];codes=np.asarray(s['codes']);step=s['step_mm'];x,y=s['origin_mm'];extent=[x-step/2,x+(codes.shape[0]-.5)*step,y-step/2,y+(codes.shape[1]-.5)*step]
    ax.imshow(codes.T,origin='lower',extent=extent,cmap=cmap,norm=norm,interpolation='nearest');ax.set_title(title+f"  |  Y={s['coordinate_mm']:.2f} mm",color='white',fontsize=11,fontweight='bold');ax.set_xlabel('X (mm)',color='#b5c8da');ax.set_ylabel('Z (mm)',color='#b5c8da');ax.tick_params(colors='#b5c8da');ax.set_facecolor(colors[0]);ax.text(.5,-.19,f"Spessore: {100*a['thickness']['flagged_fraction']:.2f}%  •  supporto: {100*a['support']['flagged_fraction']:.2f}%",transform=ax.transAxes,ha='center',color='#b5c8da',fontsize=9)
fig.legend(handles=[Patch(facecolor=colors[i],label=n) for i,n in enumerate(['Vuoto','Materiale non segnalato','Spessore da riesaminare','Supporto da riesaminare','Entrambi'])],loc='lower center',bbox_to_anchor=(.5,.04),ncol=5,frameon=False,labelcolor='white',fontsize=10)
fig.text(.5,.015,'Rendering e mappe dai file reali • Screening voxel, non una certificazione strutturale o di stampa',ha='center',color='#b5c8da',fontsize=10);fig.subplots_adjust(left=.06,right=.98,top=.90,bottom=.15,wspace=.25,hspace=.32);fig.savefig(ROOT/'preview.png',dpi=150,facecolor=fig.get_facecolor())
