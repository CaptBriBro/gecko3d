"""CPU orthographic render from exported GLB/STL triangles. Not a GUI screenshot."""
from pathlib import Path
import json
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).parent
KIT=ROOT/'kit'
REPORT=json.loads((KIT/'report.json').read_text());SCALE=REPORT['mm_per_unit']
BG='#172431'

def glb_items(path,shift=(0,0,0),exclude_shell=False):
    scene=trimesh.load(path,force='scene',process=False);items=[]
    for node in scene.graph.nodes_geometry:
        mat,g=scene.graph[node];m=scene.geometry[g]
        if exclude_shell and not any(node.startswith(x) or g.startswith(x) for x in ('board:','body:','wire:','cad:','cartridge-body')):continue
        vertices=trimesh.transform_points(m.vertices,mat)+np.asarray(shift)
        material=getattr(m.visual,'material',None);image=getattr(material,'baseColorTexture',None);uv=getattr(m.visual,'uv',None)
        if image is not None and uv is not None:
            tex=np.asarray(image.convert('RGB'));p=uv[m.faces].mean(1);col=tex[((1-p[:,1])%1*(tex.shape[0]-1)).astype(int),(p[:,0]%1*(tex.shape[1]-1)).astype(int)]/255.
        else:
            factor=getattr(material,'baseColorFactor',None)
            col=np.array(factor[:3])/255 if factor is not None else np.array([.72,.76,.8]);col=np.tile(col,(len(m.faces),1))
        items.append((vertices[m.faces],col))
    return items

def stl_item(name,col,shift=(0,0,0)):
    m=trimesh.load(KIT/(name+'.stl'),force='mesh');return [(m.triangles/SCALE+np.asarray(shift),np.tile(col,(len(m.faces),1)))]

def draw(ax,items,view,zoom=None):
    v=np.array(view,float);v/=np.linalg.norm(v);r=np.cross([0,0,1.],v);r/=np.linalg.norm(r);u=np.cross(v,r);basis=np.stack([r,u,v],axis=1)
    ts=[];cs=[]
    for tri,col in items:
        norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);norm/=np.maximum(np.linalg.norm(norm,axis=1)[:,None],1e-12);shade=.52+.48*np.abs(norm@v)
        ts.append(tri@basis);cs.append(np.clip(col*shade[:,None],0,1))
    t=np.concatenate(ts);c=np.concatenate(cs);p=t[:,:,:2].reshape(-1,2);lo=p.min(0);hi=p.max(0);mid=(lo+hi)/2;size=max(hi-lo)*.55
    if zoom:
        pt,side=zoom;mid=(np.asarray(pt)@basis)[:2];size=side
    # Z-buffer, not painter sorting: correct visibility for deep recesses.
    dim=520;im=np.full((dim,dim,3),[23,36,49],dtype=np.uint8);depth=np.full((dim,dim),-np.inf)
    screen=(t[:,:,:2]-mid)*[dim/(2*size),-dim/(2*size)]+dim/2
    for q,z,color in zip(screen,t[:,:,2],c):
        low=np.maximum(np.floor(q.min(0)).astype(int),0);high=np.minimum(np.ceil(q.max(0)).astype(int),dim-1)
        if np.any(high<low):continue
        x,y=np.meshgrid(np.arange(low[0],high[0]+1)+.5,np.arange(low[1],high[1]+1)+.5);a,b,d=q;den=(b[1]-d[1])*(a[0]-d[0])+(d[0]-b[0])*(a[1]-d[1])
        if abs(den)<1e-10:continue
        w0=((b[1]-d[1])*(x-d[0])+(d[0]-b[0])*(y-d[1]))/den;w1=((d[1]-a[1])*(x-d[0])+(a[0]-d[0])*(y-d[1]))/den;w2=1-w0-w1;zz=w0*z[0]+w1*z[1]+w2*z[2]
        dep=depth[low[1]:high[1]+1,low[0]:high[0]+1];ok=(w0>=-1e-6)&(w1>=-1e-6)&(w2>=-1e-6)&(zz>dep)
        dep[ok]=zz[ok];im[low[1]:high[1]+1,low[0]:high[0]+1][ok]=np.uint8(color*255)
    ax.imshow(im);ax.axis('off')

def pose(items,angle):
    origin=np.asarray(REPORT['hinge_axis_mm'])/SCALE
    mat=trimesh.transformations.rotation_matrix(np.deg2rad(angle),[0,1,0],point=origin)
    return [(trimesh.transform_points(t.reshape(-1,3),mat).reshape(t.shape),c) for t,c in items]

def main():
    fig,axes=plt.subplots(2,2,figsize=(11.8,9.3),facecolor=BG)
    fig.suptitle('FORMA MAKER STUDIO  /  Cerniera, guarnizione e raccordi',color='white',fontsize=17,fontweight='bold',y=.975)
    body=glb_items(KIT/'organic-body.glb');lid=glb_items(KIT/'organic-lid.glb');fixed=stl_item('hinge/fixed',[.32,.66,.85])+stl_item('hinge/adapter-fixed',[.75,.65,.38])+stl_item('hinge/pin',[.78,.79,.82]);moving=stl_item('hinge/moving',[.32,.66,.85])+stl_item('hinge/adapter-moving',[.75,.65,.38]);ref=glb_items(KIT/'REFERENCE-only.glb');inside=glb_items(KIT/'REFERENCE-only.glb',exclude_shell=True)
    origin=np.asarray(REPORT['hinge_axis_mm'])/SCALE
    bridge=stl_item('hinge/closure-bridge',[.80,.65,.32]);ports=stl_item('ports/port-1',[.32,.66,.85])+stl_item('ports/port-2',[.32,.66,.85]);gasket=stl_item('REFERENCE-gasket/gasket-perimeter-proxy',[.88,.59,.19])
    layouts=[(axes[0,0],body+lid+fixed+moving+bridge+ports,(4,-3,1.3),'01  Guscio chiuso','Cerniera, ponte e raccordi inferiori',None),
      (axes[0,1],body+ports,(3,-3,-5),'02  Flange inferiori','Due raccordi avvitabili, senza viti modellate', None),
      (axes[1,0],body+inside+gasket,(1,-2,5),'03  Guarnizione e cartuccia','Proxy chiuso e vano elettronico', None),
      (axes[1,1],body+inside+fixed+ports+pose(lid+moving,90),(3,-5,2),'04  Apertura a 90°','Ponte e proxy rimossi per la posa',None)]
    for ax,items,view,title,sub,zoom in layouts:
        draw(ax,items,view,zoom);ax.set_title(title,color='white',fontsize=12,fontweight='bold');ax.text(.5,-.025,sub,color='#b5c8da',ha='center',transform=ax.transAxes,fontsize=9)
    fig.text(.5,.025,'Rendering CPU di file effettivi • Viti non modellate • Nessuna prova fisica',ha='center',color='#b5c8da',fontsize=10)
    fig.subplots_adjust(left=.03,right=.97,top=.90,bottom=.07,wspace=.10,hspace=.18);fig.savefig(ROOT/'preview.png',dpi=145,facecolor=fig.get_facecolor())
if __name__=='__main__':main()
