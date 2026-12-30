"""Bounded HTTP uploads; PDF processing stays in DocumentContextService."""
from ..core.errors import InvalidInput

async def read_pdfs(files, documents, *, required=True):
    try:
        if not (1 if required else 0)<=len(files)<=documents.MAX_FILES: raise InvalidInput('Carica da 1 a 6 PDF (facoltativi nelle modifiche al progetto).')
        result=[]; total=0
        for f in files:
            data=await f.read(documents.max_pdf_bytes+1);total+=len(data)
            if len(data)>documents.max_pdf_bytes or total>documents.MAX_TOTAL_BYTES: raise InvalidInput('Limite PDF superato.')
            result.append((f.filename or 'datasheet.pdf',data))
        return result
    finally:
        for f in files: await f.close()
