"""Partition an exact solid into bed-sized tiles with paired blind bores and loose pins."""
from itertools import product
from math import ceil
from copy import deepcopy
import cadquery as cq
import hashlib,json
from .model import create
from ..domain.mechanical import SplitPieceRecipe

class PrintSplitKernel:
    tol=1e-5
    @staticmethod
    def box(b):return cq.Solid.makeBox(*(b[i+3]-b[i] for i in range(3)),cq.Vector(*b[:3]))
    @staticmethod
    def cylinder(axis,center,d,length):
        direction=[0,0,0];direction[axis]=1
        p=list(center);p[axis]-=length/2
        return cq.Solid.makeCylinder(d/2,length,cq.Vector(*p),cq.Vector(*direction))
    @staticmethod
    def fingerprint(source,objects):
        seen=set();rows=[]
        def visit(o):
            if o['id'] in seen:return
            seen.add(o['id']);rows.append({k:o.get(k) for k in ('id','type','params','timeline','position','rotation','scale','cuts','split_recipe')})
            for id in o['cuts']:
                if id not in objects:raise ValueError('Utensile originale mancante')
                visit(objects[id])
        visit(source)
        def norm(v):
            if isinstance(v,float) and v.is_integer():return int(v)
            if isinstance(v,list):return [norm(x) for x in v]
            if isinstance(v,dict):return {k:norm(x) for k,x in v.items()}
            return v
        return hashlib.sha256(json.dumps(norm(rows),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    @classmethod
    def piece(cls,source,recipe):
        r=SplitPieceRecipe.model_validate(recipe);shape=source.intersect(cls.box(r.bounds)).clean()
        for axis,x,y,z,d,h in r.holes:shape=shape.cut(cls.cylinder(axis,(x,y,z),d,h)).clean()
        if not shape.isValid() or len(shape.Solids())!=1 or shape.Volume()<=cls.tol:raise ValueError('Sezione non valida o non connessa: ripetere il sezionamento')
        return shape
    @classmethod
    def plan(cls,objects,s):
        from .geometry import solid
        byid={o['id']:o for o in objects};source=byid.get(s.object_id)
        if not source or source['type'] in ('line','split_piece','face_part') or source.get('reference_kind') or source.get('generated_group'):raise ValueError('Seleziona un corpo CAD manuale, non una sezione o un riferimento elettronico.')
        if any(o.get('face_part_recipe',{}).get('host_id')==source['id'] for o in objects):raise ValueError('Sportello collegato: rimuovi il gruppo prima di sezionare il supporto')
        if any(o.get('split_recipe',{}).get('source_id')==source['id'] for o in objects):raise ValueError('Elimina prima le sezioni precedenti (l’originale è conservato).')
        shape=solid(source,byid,{})
        if not shape.isValid() or len(shape.Solids())!=1:raise ValueError('Serve un solido unico valido')
        bb=shape.BoundingBox();lo=[bb.xmin,bb.ymin,bb.zmin];hi=[bb.xmax,bb.ymax,bb.zmax];bed=[s.bed_x-2*s.margin,s.bed_y-2*s.margin,s.bed_z-2*s.margin]
        if min(bed)<=0:raise ValueError('Margine eccessivo')
        counts=[max(1,ceil((hi[i]-lo[i])/bed[i]-1e-9)) for i in range(3)]
        if counts==[1,1,1]:raise ValueError('Il solido rientra già nel volume di stampa')
        if counts[0]*counts[1]*counts[2]>24:raise ValueError('Massimo 24 sezioni per calcolo')
        axes=[[lo[i]+(hi[i]-lo[i])*j/counts[i] for j in range(counts[i]+1)] for i in range(3)];tiles={};parts=[]
        for index in product(*(range(n) for n in counts)):
            b=tuple([axes[i][index[i]] for i in range(3)]+[axes[i][index[i]+1] for i in range(3)])
            cut=shape.intersect(cls.box(b)).clean()
            if cut.Volume()<=cls.tol:continue
            if not cut.isValid() or len(cut.Solids())!=1:raise ValueError('Una sezione contiene più solidi: scegli un orientamento o volume differente')
            tiles[index]=[b,cut,[]]
        pins=[];seams=0
        for index,(b,part,holes) in tiles.items():
            for axis in range(3):
                k=list(index);k[axis]+=1;other=tiles.get(tuple(k))
                if other is None:continue
                q,op,oh=other;other_axes=[i for i in range(3) if i!=axis];r=(s.pin_diameter+2*s.clearance)/2;depth=s.pin_depth+s.clearance
                if min(b[axis+3]-b[axis],q[axis+3]-q[axis])<depth+.8:raise ValueError('Sezione troppo sottile per i perni')
                chosen=[]
                for f,g in product((.25,.75,.5,.125,.875),repeat=2):
                    c=[0.,0.,0.];c[axis]=b[axis+3]
                    for j,v in zip(other_axes,(f,g)):c[j]=b[j]+(b[j+3]-b[j])*v
                    if any(sum((c[j]-old[j])**2 for j in other_axes)<(2*r+1)**2 for old in chosen):continue
                    if any(c[j]-b[j]<r+.8 or b[j+3]-c[j]<r+.8 for j in other_axes):continue
                    # Check expanded material on both sides, including a blind bottom.
                    ca=list(c);cb=list(c);ca[axis]-=(depth+.8)/2;cb[axis]+=(depth+.8)/2
                    tests=[(part,cls.cylinder(axis,ca,2*r+1.6,depth+.8)),(op,cls.cylinder(axis,cb,2*r+1.6,depth+.8))]
                    if any(tool.Volume()-piece.intersect(tool).Volume()>max(cls.tol,tool.Volume()*1e-5) for piece,tool in tests):continue
                    tool=cls.cylinder(axis,c,2*r,2*depth)
                    if any(tool.intersect(cls.cylinder(h[0],h[1:4],h[4],h[5])).Volume()>cls.tol for h in holes+oh):continue
                    hole=(axis,*c,2*r,2*depth);holes.append(hole);oh.append(hole);chosen.append(c)
                    pin=create('cylinder',{'radius':s.pin_diameter/2,'height':2*s.pin_depth},(hi[0]+5+len(pins)*(s.pin_diameter+2),lo[1],s.pin_depth),'Perno separato '+str(len(pins)+1));pins.append(pin)
                    if len(chosen)>=s.pins_per_seam:break
                if len(chosen)<s.pins_per_seam:raise ValueError(f'Giunzione {index}/{tuple(k)}: materiale insufficiente per {s.pins_per_seam} perni; riduci diametro, profondità o numero.')
                seams+=1
        if not seams:raise ValueError('Nessuna interfaccia utile per giunzioni')
        for i,(b,_,holes) in tiles.items():
            recipe=SplitPieceRecipe(source_id=source['id'],source_hash=cls.fingerprint(source,byid),bounds=b,holes=holes).model_dump(mode='json');part=cls.piece(shape,recipe);bb=part.BoundingBox()
            if any(x>y+1e-5 for x,y in zip((bb.xlen,bb.ylen,bb.zlen),bed)):raise ValueError('Sezione fuori volume')
            o=create('split_piece',{},name='Sezione '+'-'.join(str(k+1) for k in i));o['split_recipe']=recipe;o['color']=source['color'];parts.append(o)
        if max(2*s.pin_depth,s.pin_diameter)>min(bed):raise ValueError('Perno fuori volume di stampa')
        result=deepcopy(objects);next(o for o in result if o['id']==source['id'])['visible']=False
        return result,parts+pins,[f'{len(parts)} sezioni, {seams} interfacce, {len(pins)} perni separati.', 'Originale nascosto ma conservato. Esporta i pezzi singolarmente e orientali sul piatto nello slicer. Giunzioni di centraggio: verificare resistenza e ritenzione; nessuna simulazione di stampa.']
