"""Orthographic z-buffer rendering of actual B-rep tessellation (no painter ordering)."""
import numpy as np
from matplotlib.colors import to_rgb
from PIL import Image

def render(shapes,colors,azim=20,elev=20,width=650,height=550):
    a,e=np.radians([azim,elev]);view=np.array([np.cos(e)*np.cos(a),np.cos(e)*np.sin(a),np.sin(e)])
    right=np.array([-np.sin(a),np.cos(a),0.]);up=np.cross(view,right)
    meshes=[];screen=[]
    for shape,color in zip(shapes,colors):
        vertices,triangles=shape.tessellate(.06,.12)
        v=np.array([p.toTuple() for p in vertices]);t=np.array(triangles);xyz=v@np.stack([right,up,view],axis=1)
        meshes.append((v,xyz,t,np.array(to_rgb(color))));screen.append(xyz[:,:2])
    coords=np.concatenate(screen);lo=coords.min(0);hi=coords.max(0);mid=(lo+hi)/2
    scale=min((width-35)/max(hi[0]-lo[0],.1),(height-35)/max(hi[1]-lo[1],.1))
    bg=np.array(to_rgb('#182731'));pixels=np.tile(bg,(height,width,1));depth=np.full((height,width),-np.inf)
    light=.72*view-.38*right+.58*up;light/=np.linalg.norm(light)
    for v,xyz,t,color in meshes:
        xyz=xyz.copy();xyz[:,0]=(xyz[:,0]-mid[0])*scale+width/2;xyz[:,1]=height/2-(xyz[:,1]-mid[1])*scale
        for tri in t:
            w=v[tri];p=xyz[tri];normal=np.cross(w[1]-w[0],w[2]-w[0]);n=np.linalg.norm(normal)
            if n<1e-12:continue
            normal/=n
            # Draw both sides; physical outward normals determine the visible shading.
            if normal@view<0:normal=-normal
            shade=.54+.43*max(0,normal@light);rgb=np.clip(color*shade+.025,0,1)
            x0=max(0,int(np.floor(p[:,0].min())));x1=min(width-1,int(np.ceil(p[:,0].max())));y0=max(0,int(np.floor(p[:,1].min())));y1=min(height-1,int(np.ceil(p[:,1].max())))
            if x1<x0 or y1<y0:continue
            x,y=np.meshgrid(np.arange(x0,x1+1)+.5,np.arange(y0,y1+1)+.5)
            dx1,dy1=p[1,:2]-p[0,:2];dx2,dy2=p[2,:2]-p[0,:2];den=dx1*dy2-dy1*dx2
            if abs(den)<1e-10:continue
            rx=x-p[0,0];ry=y-p[0,1];u=(rx*dy2-ry*dx2)/den;wgt=(dx1*ry-dy1*rx)/den
            z=p[0,2]+u*(p[1,2]-p[0,2])+wgt*(p[2,2]-p[0,2]);local=depth[y0:y1+1,x0:x1+1]
            mask=(u>=-1e-7)&(wgt>=-1e-7)&(u+wgt<=1+1e-7)&(z>local)
            local[mask]=z[mask];pixels[y0:y1+1,x0:x1+1][mask]=rgb
    return Image.fromarray((pixels*255).astype(np.uint8))
