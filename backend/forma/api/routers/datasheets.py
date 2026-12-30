from typing import Annotated
from fastapi import APIRouter, Depends, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool
from ..dependencies import get_datasheets, get_design
from ..schemas import DatasheetReport
from ...services.datasheets import DatasheetService
from ...services.design import DesignService
from ...domain.documents import PagePreview

router = APIRouter(prefix='/datasheets', tags=['datasheets'])


@router.post('/analyze', response_model=DatasheetReport)
async def analyze(service: Annotated[DatasheetService, Depends(get_datasheets)], file: UploadFile = File(...)):
    try:
        data = await file.read(service.MAX_BYTES + 1)
        return await run_in_threadpool(service.analyze, data, file.filename or 'datasheet.pdf')
    finally:
        await file.close()


@router.post('/page',response_model=PagePreview)
async def page_preview(service: Annotated[DesignService,Depends(get_design)], file:UploadFile=File(...), page:int=Form(...)):
    try:
        data=await file.read(service.documents.max_pdf_bytes+1)
        return await run_in_threadpool(service.documents.reader.preview,data,file.filename or 'datasheet.pdf',page)
    finally:
        await file.close()
