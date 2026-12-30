"""Read selected pages from user PDFs; text and optional bounded raster images."""
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from .pdf_pages import PDFPageReader
from ..domain.documents import PageSelection
from ..domain.design import DocumentSummary
from ..core.errors import InvalidInput


@dataclass(frozen=True)
class DocumentContext:
    summary: DocumentSummary
    pages: list[dict]
    images: list[str]


class DocumentContextService:
    MAX_FILES=6
    MAX_PAGES=16
    MAX_TOTAL_BYTES=24_000_000
    MAX_TEXT=100_000

    def __init__(self, max_pdf_bytes=12_000_000):
        self.max_pdf_bytes=max_pdf_bytes
        self.reader=PDFPageReader(max_pdf_bytes)

    def collect(self, files: list[tuple[str,bytes]], selections: list[str], vision: bool) -> list[DocumentContext]:
        if not 1<=len(files)<=self.MAX_FILES or sum(len(data) for _,data in files)>self.MAX_TOTAL_BYTES:
            raise InvalidInput('Carica da 1 a 6 PDF (massimo 24 MB complessivi).')
        if len(selections)!=len(files): raise InvalidInput('Selezione pagine non valida')
        result=[]; total_pages=0; total_text=0; total_images=0; total_image_bytes=0
        for i, ((filename,data),selection) in enumerate(zip(files,selections),1):
            try:
                spec=PageSelection.model_validate_json(selection) if selection.lstrip().startswith('{') else PageSelection(pages=selection)
                with self.reader.open(data) as doc:
                    pages=self._pages(spec.pages,len(doc));total_pages+=len(pages)
                    if total_pages>self.MAX_PAGES:raise InvalidInput('Seleziona al massimo 16 pagine complessive.')
                    if any(r.page not in pages for r in spec.regions):raise InvalidInput('Ogni area deve appartenere a una pagina selezionata.')
                    texts=[]; images=[]
                    def add_image(p,clip=None):
                        nonlocal total_images,total_image_bytes
                        encoded,_,_=self.reader.render(p,clip)
                        total_images+=1;total_image_bytes+=len(encoded)
                        if total_images>24 or total_image_bytes>20_000_000:raise InvalidInput('Troppe immagini: riduci pagine o aree.')
                        images.append(encoded)
                        return len(images)
                    for n in pages:
                        page=self.reader.page(doc,n);text=page.get_text()[:10000]
                        tables,warnings=self.reader.tables(page)
                        info={'page':n,'text':text,'tables':[t.model_dump() for t in tables],'warnings':warnings,'regions':[]}
                        if vision:info['image_index']=add_image(page)
                        for region in [r for r in spec.regions if r.page==n]:
                            clip=self.reader.clip(page,region)
                            item={**region.model_dump(),'text':page.get_text(clip=clip)[:4000]}
                            if vision:item['image_index']=add_image(page,clip)
                            info['regions'].append(item)
                        total_text+=len(json.dumps(info,ensure_ascii=False))
                        if total_text>self.MAX_TEXT:raise InvalidInput('Troppo contesto PDF: riduci le pagine selezionate.')
                        texts.append(info)
                    summary=DocumentSummary(id=f'D{i}',filename=Path(filename).name[:200],page_count=len(doc),selected_pages=pages,sha256=hashlib.sha256(data).hexdigest(),regions=spec.regions)
                    result.append(DocumentContext(summary,texts,images))
            except (RuntimeError, ValueError) as exc:
                raise InvalidInput('Impossibile leggere il PDF: '+str(exc)[:200]) from exc
        return result

    @staticmethod
    def _pages(selection, count):
        if not selection.strip(): return list(range(1,min(4,count)+1))
        try:
            result=set()
            for token in selection.split(','):
                a,sep,b=token.strip().partition('-');start=int(a);end=int(b) if sep else start
                if not 1<=start<=end<=count or end-start>=16: raise ValueError()
                result.update(range(start,end+1))
            if not 1<=len(result)<=16: raise ValueError()
            return sorted(result)
        except ValueError as exc: raise InvalidInput('Pagine non valide: usa ad esempio 1,3-5.') from exc

    @staticmethod
    def prompt_data(contexts):
        return json.dumps([{'document':c.summary.model_dump(), 'pages':c.pages} for c in contexts],ensure_ascii=False)
