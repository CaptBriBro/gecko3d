"""Persistent PDF use cases. Hash checking prevents accidental source substitution."""
from pathlib import Path
from hashlib import sha256
from ..domain.builder import DatasheetAsset
from ..services.pdf_pages import PDFPageReader

class DocumentArchive:
    def __init__(self,repository,max_bytes=12_000_000):self.repository=repository;self.reader=PDFPageReader(max_bytes)
    def all(self):return self.repository.all()
    def save(self,data,filename):
        with self.reader.open(data) as doc:
            ref=DatasheetAsset(sha256=sha256(data).hexdigest(),filename=Path(filename.replace('\\','/')).name[:200] or 'datasheet.pdf',pages=len(doc),size=len(data))
        return self.repository.put(ref,data)
    def get(self,id):
        ref,data=self.repository.get(id)
        if sha256(data).hexdigest()!=id:raise ValueError('PDF archiviato danneggiato: hash discordante')
        return ref,data
    def preview(self,id,page):
        ref,data=self.get(id);return self.reader.preview(data,ref.filename,page)
