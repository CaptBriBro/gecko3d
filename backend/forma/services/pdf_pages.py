"""Bounded PDF adapter. No OCR, network, embedded actions or model execution."""
import base64, hashlib
from pathlib import Path
import pymupdf
from ..domain.documents import ExtractedTable, RegionBox, PagePreview
from ..core.errors import InvalidInput

class PDFPageReader:
    def __init__(self,max_bytes=12_000_000):self.max_bytes=max_bytes
    def open(self,data):
        if len(data)>self.max_bytes or not data.startswith(b'%PDF'):raise InvalidInput('PDF non valido o troppo grande.')
        try:doc=pymupdf.open(stream=data,filetype='pdf')
        except (ValueError,RuntimeError) as e:raise InvalidInput('PDF non leggibile.') from e
        if doc.needs_pass or not len(doc):
            doc.close();raise InvalidInput('PDF protetto o senza pagine.')
        return doc
    @staticmethod
    def page(doc,n):
        if not 1<=n<=len(doc):raise InvalidInput('Pagina PDF inesistente.')
        p=doc[n-1];p.set_rotation(0)
        if p.rect.width<1 or p.rect.height<1:raise InvalidInput('Dimensioni pagina non valide.')
        return p
    @staticmethod
    def clip(page,box):
        r=page.rect
        return pymupdf.Rect(r.x0+box.x0*r.width,r.y0+box.y0*r.height,r.x0+box.x1*r.width,r.y0+box.y1*r.height)
    @staticmethod
    def normalized(page,rect):
        r=page.rect;b=pymupdf.Rect(rect)&r
        clamp=lambda x:max(0,min(1,x))
        return RegionBox(x0=clamp((b.x0-r.x0)/r.width),y0=clamp((b.y0-r.y0)/r.height),x1=clamp((b.x1-r.x0)/r.width),y1=clamp((b.y1-r.y0)/r.height))
    @staticmethod
    def render(page,clip=None,max_edge=1400):
        r=clip or page.rect;scale=min(4,max_edge/max(r.width,r.height,1))
        pix=page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),clip=clip,alpha=False,annots=False)
        return base64.b64encode(pix.tobytes('png')).decode('ascii'),pix.width,pix.height
    @classmethod
    def tables(cls,page):
        result=[];warnings=[]
        try:
            # Bound expensive table detection on complex vector pages.
            if len(page.get_drawings())>3000:return [],['Tabelle non analizzate: pagina vettoriale complessa.']
            tables=page.find_tables().tables
            for t in tables[:8]:
                if t.row_count*t.col_count>2500:
                    warnings.append('Tabella troppo grande: estrazione saltata.');continue
                rows=t.extract();box=cls.normalized(page,t.bbox)
                result.append(ExtractedTable(box=box,rows=[[str(v or '')[:300] for v in row[:16]] for row in rows[:30]],truncated=len(rows)>30 or t.col_count>16 or any(len(str(v or ''))>300 for row in rows for v in row)))
            if len(tables)>8:warnings.append('Solo le prime 8 tabelle sono incluse.')
        except Exception as e:warnings.append('Estrazione tabelle non disponibile per questa pagina.')
        return result,warnings
    def preview(self,data,filename,n):
        with self.open(data) as doc:
            p=self.page(doc,n);image,w,h=self.render(p);tables,warnings=self.tables(p);text=p.get_text()[:10000]
            if not text.strip():warnings.append('Pagina senza testo: usare un modello vision e verificare manualmente.')
            return PagePreview(filename=Path(filename).name[:200],sha256=hashlib.sha256(data).hexdigest(),page=n,page_count=len(doc),width=w,height=h,image=image,text=text,tables=tables,warnings=warnings)
