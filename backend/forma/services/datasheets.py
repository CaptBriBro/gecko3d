import re
import pymupdf
from ..domain.models import Evidence

class DatasheetService:
    MAX_BYTES=12_000_000
    def __init__(self, max_bytes=12_000_000):
        self.MAX_BYTES=max_bytes

    def analyze(self,data: bytes,filename: str):
        if len(data)>self.MAX_BYTES: raise ValueError('PDF troppo grande (max 12 MB)')
        if not data.startswith(b'%PDF'): raise ValueError('File non PDF')
        with pymupdf.open(stream=data,filetype='pdf') as doc:
            if doc.needs_pass: raise ValueError('PDF protetto')
            pages=[]; candidates=[]; dimensions=[]
            for i,page in enumerate(doc):
                if i>=100: break
                text=page.get_text()[:25000]
                pages.append({'page':i+1,'text':text})
                for line in text.splitlines():
                    line=line.strip()
                    if not line or len(line)>180: continue
                    for m in re.finditer(r'\b(\d{1,5}(?:[.,]\d+)?)\s*[x×]\s*(\d{1,5}(?:[.,]\d+)?)\s*(mm|millimeters?)\b',line,re.I):
                        dimensions.append({'values_mm':[float(m.group(j).replace(',','.')) for j in (1,2)],'evidence':Evidence(page=i+1,excerpt=line).model_dump()})
                    if re.search(r'\b(GPIO\s*\d+|GND|VCC|VDD|SDA|SCL|MISO|MOSI|SCK|RXD?|TXD?|3V3|5V|VBUS)\b',line,re.I):
                        if len(candidates)<300: candidates.append(Evidence(page=i+1,excerpt=line).model_dump())
            return {'filename':filename,'page_count':len(doc),'pages':pages,'pin_candidates':candidates,'dimension_candidates':dimensions[:100],'warnings':['Candidati testuali non verificati: controllare pin, orientamento, unità e tensioni sul PDF originale.','Le figure raster e i pinout grafici non vengono interpretati automaticamente.'] + (['PDF senza testo estraibile.'] if not any(p['text'].strip() for p in pages) else [])}
