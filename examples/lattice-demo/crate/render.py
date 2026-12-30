"""CPU rendering from actual reimported STL triangles."""
from pathlib import Path
import json
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
ROOT=Path(__file__).parent
r=json.loads((ROOT/'report.json').read_text());fig=plt.figure(figsize=(12,5.4),facecolor='#f4f6f7');fig.suptitle('FORMA MAKER STUDIO  /  Cassetta a griglia parametrica',color='#20384a',fontsize=17,fontweight='bold',y=.96)
def raster(m,dim=650):
    direction=np.array([.50,-.80,.62]);direction/=np.linalg.norm(direction);right=np.cross([0,0,1.],direction);right/=np.linalg.norm(right);up=np.cross(direction,right);basis=np.stack([right,up,direction],axis=1)
    center=(m.bounds[0]+m.bounds[1])/2;v=(m.vertices-center)@basis;xy=v[:,:2]*[dim/350,-dim/350]+dim/2
    img=np.full((dim,dim,3),[244,246,247],dtype=np.uint8);depth=np.full((dim,dim),-np.inf);light=direction*.6+up*.4;light/=np.linalg.norm(light)
    for tri,n in zip(m.faces,m.face_normals):
        q=xy[tri];z=v[tri,2];lo=np.maximum(np.floor(q.min(0)).astype(int),0);hi=np.minimum(np.ceil(q.max(0)).astype(int),dim-1)
        if np.any(hi<lo):continue
        x,y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5);a,b,c=q;den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den)<1e-10:continue
        w0=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/den;w1=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/den;w2=1-w0-w1;zz=w0*z[0]+w1*z[1]+w2*z[2];dd=depth[lo[1]:hi[1]+1,lo[0]:hi[0]+1];ok=(w0>=-1e-6)&(w1>=-1e-6)&(w2>=-1e-6)&(zz>dd)
        if ok.any():
            dd[ok]=zz[ok];patch=img[lo[1]:hi[1]+1,lo[0]:hi[0]+1];patch[ok]=np.array([132,174,110])*(.55+.45*max(0,float(n@light)))
    return img
for i,(name,title,sub) in enumerate([('solid-walls','01  Pareti piene','Geometria CAD di partenza'),('grid-crate','02  Quattro superfici a rombi',f"{r['holes']} aperture · −{100*r['removed_fraction']:.1f}% materiale")],1):
    ax=fig.add_subplot(1,2,i,facecolor=fig.get_facecolor());m=trimesh.load(ROOT/(name+'.stl'),force='mesh');ax.imshow(raster(m));ax.set_axis_off();ax.set_title(title,color='#20384a',fontsize=12,fontweight='bold');ax.text(.5,.015,sub,ha='center',transform=ax.transAxes,color='#405a70',fontsize=11)
fig.text(.5,.045,'240 × 200 × 140 mm  •  Parete 4 mm  •  Passo 30 mm  •  Nervatura 5 mm  •  Cornice 12 mm',ha='center',color='#405a70',fontsize=11);fig.subplots_adjust(left=.01,right=.99,top=.85,bottom=.10,wspace=.02);fig.savefig(ROOT/'preview.png',dpi=150,facecolor=fig.get_facecolor())
