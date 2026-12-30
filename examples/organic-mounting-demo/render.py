"""CPU rendering from actual exported STL triangles."""
from pathlib import Path
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
ROOT=Path(__file__).parent

def draw(ax,parts,view=(1,-1.7,1.8)):
    v=np.asarray(view,float);v/=np.linalg.norm(v);right=np.cross([0,0,1.],v);right/=np.linalg.norm(right);up=np.cross(v,right);basis=np.stack([right,up,v],axis=1);ts=[];cs=[]
    for name,color,shift in parts:
        m=trimesh.load(ROOT/name,force='mesh');tri=m.triangles+shift;light=np.array([.25,-.6,.76]);light/=np.linalg.norm(light);shade=.46+.54*np.maximum(0,m.face_normals@light);ts.append(tri@basis);cs.append(shade[:,None]*np.array(color)[None,:])
    t=np.concatenate(ts);c=np.concatenate(cs);p=t[:,:,:2].reshape(-1,2);lo=p.min(0);hi=p.max(0);mid=(lo+hi)/2;size=max(hi-lo)*.56
    N=520;scale=(N-1)/(2*size);xy=(t[:,:,:2]-mid)*[scale,-scale]+(N-1)/2;depth=np.full((N,N),-np.inf);im=np.tile(np.array([25,38,50],dtype=np.uint8),(N,N,1))
    for q,z,col in zip(xy,t[:,:,2],c):
        low=np.maximum(np.floor(q.min(0)).astype(int),0);high=np.minimum(np.ceil(q.max(0)).astype(int),N-1)
        if np.any(high<low):continue
        x,y=np.meshgrid(np.arange(low[0],high[0]+1)+.5,np.arange(low[1],high[1]+1)+.5);a,b,d=q;den=(b[1]-d[1])*(a[0]-d[0])+(d[0]-b[0])*(a[1]-d[1])
        if abs(den)<1e-10:continue
        u=((b[1]-d[1])*(x-d[0])+(d[0]-b[0])*(y-d[1]))/den;v=((d[1]-a[1])*(x-d[0])+(a[0]-d[0])*(y-d[1]))/den;w=1-u-v;zz=u*z[0]+v*z[1]+w*z[2];dd=depth[low[1]:high[1]+1,low[0]:high[0]+1];ok=(u>=-1e-6)&(v>=-1e-6)&(w>=-1e-6)&(zz>dd);dd[ok]=zz[ok];im[low[1]:high[1]+1,low[0]:high[0]+1][ok]=np.uint8(np.clip(col*255,0,255))
    ax.imshow(im);ax.axis('off')
fig,axs=plt.subplots(1,3,figsize=(14,5.6),facecolor='#192632');fig.suptitle('FORMA MAKER STUDIO  /  Cartuccia meccanica parametrica',color='white',fontsize=18,fontweight='bold',y=.96)
for ax,parts,title,sub,view in [
 (axs[0],[('full/body.stl',[.33,.68,.59],(0,0,0))],'01  Corpo e supporti','4 torrette + 4 distanziali',(1,-1.7,2.4)),
 (axs[1],[('full/body.stl',[.33,.68,.59],(0,0,0)),('full/lid.stl',[.60,.70,.85],(0,0,30))],'02  Coperchio pieno','Labbro di centraggio e lamature',(1,-1.7,1.6)),
 (axs[2],[('frame/body.stl',[.33,.68,.59],(0,0,0)),('frame/lid.stl',[.60,.70,.85],(0,0,26)),('frame/panel.stl',[.88,.70,.36],(0,0,48))],'03  Cornice e pannello','Pannello separato, sede incassata',(1,-1.7,1.6))]:
    draw(ax,parts,view);ax.set_title(title,color='white',fontsize=12,fontweight='bold');ax.text(.5,-.03,sub,ha='center',transform=ax.transAxes,color='#b5c8da',fontsize=10)
fig.text(.5,.025,'Rendering da STL esportati • Vista esplosa dimostrativa • Cartuccia indipendente, non ancorata alla mesh organica',ha='center',color='#b5c8da',fontsize=10);fig.subplots_adjust(left=.01,right=.99,top=.86,bottom=.1,wspace=.02);fig.savefig(ROOT/'preview.png',dpi=150,facecolor=fig.get_facecolor())
