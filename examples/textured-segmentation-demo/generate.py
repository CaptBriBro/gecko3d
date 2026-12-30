"""Synthetic organic mesh; no Tripo request. Texture retained byte-for-byte."""
from pathlib import Path
from io import BytesIO
import json, numpy as np
from PIL import Image
from forma.services.mesh_segmentation import pack,unpack,segment_glb,SegmentOptions,isolate_part
ROOT=Path(__file__).parent

def generate():
    n=48;m=60;pos=[];uv=[];faces=[]
    for j in range(1,n):
        t=j/n;theta=np.pi*t;z=np.cos(theta)*1.6;r=np.sin(theta)*(.8+.24*np.cos(theta*3.1)+.14*np.sin(theta*5))
        for k in range(m+1):
            a=2*np.pi*(k%m)/m;rr=r*(1+.1*np.cos(5*a)*np.sin(theta));pos.append([rr*np.cos(a),rr*np.sin(a),z]);uv.append([k/m,t])
    for j in range(n-2):
        for k in range(m):
            a=j*(m+1)+k;b=a+m+1;faces.extend([[a,b,a+1],[a+1,b,b+1]])
    for end,z,t in [(0,1.6,0),(n-2,-1.6,1)]:
        for k in range(m):
            i=len(pos);pos.append([0,0,z]);uv.append([(k+.5)/m,t]);a=end*(m+1)+k;faces.append([i,a,a+1] if t==0 else [i,a+1,a])
    pos=np.asarray(pos,dtype='<f4');uv=np.asarray(uv,dtype='<f4');faces=np.asarray(faces,dtype='<u4');raw=bytearray();views=[];accessors=[]
    def append(a,kind,component):
        raw.extend(b'\0'*(-len(raw)%4));off=len(raw);raw.extend(a.tobytes());views.append(dict(buffer=0,byteOffset=off,byteLength=a.nbytes));accessors.append(dict(bufferView=len(views)-1,componentType=component,count=len(a),type=kind));return len(accessors)-1
    p=append(pos,'VEC3',5126);accessors[p].update(min=pos.min(0).tolist(),max=pos.max(0).tolist());u=append(uv,'VEC2',5126);f=append(faces.ravel(),'SCALAR',5125)
    y,x=np.mgrid[0:512,0:1024];wave=np.sin(x*.035+3*np.sin(y*.025))*np.cos(y*.071+x*.013);pattern=(np.sin(x*.018+np.sin(y*.045)*2)>0);fine=np.random.default_rng(42).normal(0,3,x.shape);a=np.array([160,97,51]);b=np.array([50,132,120]);rgb=np.where(pattern[...,None],a,b)+(wave*17+fine)[...,None];rgb=np.uint8(np.clip(rgb,0,255));image=Image.fromarray(rgb);image.save(ROOT/'texture.png');bio=BytesIO();image.save(bio,format='PNG');raw.extend(b'\0'*(-len(raw)%4));off=len(raw);raw.extend(bio.getvalue());views.append(dict(buffer=0,byteOffset=off,byteLength=len(bio.getvalue())))
    doc=dict(asset={'version':'2.0'},scene=0,scenes=[{'nodes':[0]}],nodes=[{'mesh':0,'name':'Organic sample'}],meshes=[{'primitives':[dict(attributes={'POSITION':p,'TEXCOORD_0':u},indices=f,material=0)]}],buffers=[{'byteLength':0}],bufferViews=views,accessors=accessors,images=[{'bufferView':len(views)-1,'mimeType':'image/png'}],textures=[{'source':0}],materials=[{'pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicFactor':0,'roughnessFactor':.8},'doubleSided':True}])
    original=pack(doc,raw);(ROOT/'original.glb').write_bytes(original)
    results={}
    for method in ['connected','crease','geodesic']:
        out,r=segment_glb(original,SegmentOptions(method=method,regions=5,angle=40));(ROOT/f'{method}.glb').write_bytes(out);results[method]=r
    derived=(ROOT/'geodesic.glb').read_bytes();part,name=isolate_part(derived,results['geodesic']['parts'][0]['node']);(ROOT/'part-001.glb').write_bytes(part)
    (ROOT/'report.json').write_text(json.dumps(results,indent=2,ensure_ascii=False));print([(k,len(v['parts']),v['faces']) for k,v in results.items()]);return original,derived
if __name__=='__main__':generate()
