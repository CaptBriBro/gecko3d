"""Bounded parser for KiCad's documented footprint S-expression format.
No external model references are followed. No fabrication data is generated.
"""
import re, math, json
from ..domain.assets import Footprint, FootprintPad

class SExpressionParser:
    TOKEN=re.compile(r'\s*(\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+)')
    def parse(self,text):
        root=[]; stack=[root]; pos=0; count=0
        while pos<len(text):
            if text[pos].isspace() and not self.TOKEN.match(text,pos):
                if not text[pos:].strip():break
            m=self.TOKEN.match(text,pos)
            if not m: raise ValueError('Sintassi S-expression non valida')
            token=m[1];pos=m.end();count+=1
            if count>120000:raise ValueError('Footprint troppo complesso')
            if token=='(':
                if len(stack)>64:raise ValueError('Footprint troppo annidato')
                child=[];stack[-1].append(child);stack.append(child)
            elif token==')':
                if len(stack)==1:raise ValueError('Parentesi non bilanciate')
                stack.pop()
            else:
                if token.startswith('"'):
                    try:token=json.loads(token)
                    except ValueError:raise ValueError('Stringa KiCad non valida')
                stack[-1].append(token)
        if len(stack)!=1 or len(root)!=1 or not isinstance(root[0],list):raise ValueError('Footprint incompleto')
        return root[0]

class KiCadFootprintImporter:
    MAX_BYTES=1_000_000
    @staticmethod
    def child(node,key):return next((v[1:] for v in node if isinstance(v,list) and v and v[0]==key),[])
    @staticmethod
    def number(x):
        try:v=float(x)
        except (ValueError,TypeError):raise ValueError('Coordinata KiCad non valida')
        if not math.isfinite(v) or abs(v)>10000:raise ValueError('Coordinata fuori limite')
        return v
    def parse(self,data:bytes,filename:str)->Footprint:
        if len(data)>self.MAX_BYTES:raise ValueError('Footprint max 1 MB')
        try:root=SExpressionParser().parse(data.decode('utf-8-sig'))
        except UnicodeError:raise ValueError('Footprint non UTF-8')
        if len(root)<2 or root[0] not in ('footprint','module') or not isinstance(root[1],str):raise ValueError('Carica un singolo .kicad_mod')
        pads=[];warnings=[];outline=[];bounds=[]
        for node in root[2:]:
            if not isinstance(node,list) or not node:continue
            if node[0]=='pad':
                if len(node)<4:raise ValueError('Pad incompleto')
                at=self.child(node,'at');size=self.child(node,'size');drill=self.child(node,'drill')
                if len(at)<2 or len(size)!=2:raise ValueError('Pad privo di posizione o dimensioni')
                x,y=self.number(at[0]),-self.number(at[1]);w,l=map(self.number,size);angle=-self.number(at[2]) if len(at)>2 else 0
                dd=[self.number(v) for v in drill if isinstance(v,str) and v!='oval']
                if len(dd)>2 or any(v<=0 for v in dd):raise ValueError('Foratura non valida')
                if any(isinstance(v,list) for v in drill):warnings.append('Offset foratura non applicato: verificare prima della produzione.')
                if node[3]=='custom':warnings.append('Pad custom: solo dimensioni nominali, non contorno reale.')
                pad=FootprintPad(number=node[1],kind=node[2],shape=node[3],x=x,y=y,width=w,length=l,rotation=angle,drill=dd,layers=self.child(node,'layers'));pads.append(pad)
                r=math.radians(angle);dx=(abs(math.cos(r))*w+abs(math.sin(r))*l)/2;dy=(abs(math.sin(r))*w+abs(math.cos(r))*l)/2;bounds.extend([(x-dx,y-dy),(x+dx,y+dy)])
            elif node[0] in ('fp_line','fp_rect','fp_poly','fp_circle','fp_arc') and self.child(node,'layer') in (['F.CrtYd'],['F.Fab'],['Edge.Cuts']):
                if node[0]=='fp_arc':warnings.append('Archi del contorno non inclusi nei limiti: verificare ingombri.');continue
                if node[0]=='fp_circle':
                    c=self.child(node,'center');e=self.child(node,'end')
                    if len(c)==2 and len(e)==2:
                        x,y=map(self.number,c);ex,ey=map(self.number,e);r=math.hypot(ex-x,ey-y);outline.extend([(x-r,-y-r),(x+r,-y+r)])
                    continue
                for k in ('start','end'):
                    v=self.child(node,k)
                    if len(v)==2:outline.append((self.number(v[0]),-self.number(v[1])))
                for v in self.child(node,'pts'):
                    if isinstance(v,list) and len(v)==3 and v[0]=='xy':outline.append((self.number(v[1]),-self.number(v[2])))
            elif node[0]=='model':warnings.append('Riferimento modello esterno ignorato; caricare STEP separatamente.')
        if not pads:raise ValueError('Nessun pad trovato')
        if not outline:warnings.append('Contorno assente: ingombro stimato dai pad.')
        points=bounds+outline;x0,y0=min(x for x,y in points),min(y for x,y in points);x1,y1=max(x for x,y in points),max(y for x,y in points);cx,cy=(x0+x1)/2,(y0+y1)/2
        for p in pads:p.x=round(p.x-cx,6);p.y=round(p.y-cy,6)
        nums=[p.number for p in pads if p.number and p.kind!='np_thru_hole'];
        if len(nums)!=len(set(nums)):warnings.append('Pad con numero ripetuto: associazione elettrica automatica non disponibile.')
        warnings.append('Origine centrata sull’ingombro; Y KiCad invertita. Verificare orientamento, corrispondenza dei pin e dimensioni effettive.')
        return Footprint(name=root[1],filename=filename,width=round(x1-x0,6),length=round(y1-y0,6),origin=[cx,cy],pads=pads,warnings=list(dict.fromkeys(warnings)))
