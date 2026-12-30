from typing import Annotated
from fastapi import APIRouter,Depends,File,UploadFile
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel
from ..dependencies import get_builder,get_archive
from ...domain.models import Component
from ...domain.builder import DatasheetAsset,PadArray,PackageRecipe
from ...domain.documents import PagePreview
from ...services.component_builder import ComponentBuilder
from ...services.document_archive import DocumentArchive

router=APIRouter(tags=['component-builder'])
Builder=Annotated[ComponentBuilder,Depends(get_builder)]
Archive=Annotated[DocumentArchive,Depends(get_archive)]
class PadRequest(BaseModel):
    component:Component
    spec:PadArray
class PackageRequest(BaseModel):
    component:Component
    recipe:PackageRecipe
@router.post('/builder/pads',response_model=Component)
def pads(request:PadRequest,service:Builder):return service.pads(request.component,request.spec)
@router.post('/builder/package',response_model=Component)
def package(request:PackageRequest,service:Builder):return service.package(request.component,request.recipe)
@router.get('/documents',response_model=list[DatasheetAsset])
def documents(service:Archive):return service.all()
@router.post('/documents',response_model=DatasheetAsset)
async def upload(service:Archive,file:UploadFile=File(...)):
    try:return await run_in_threadpool(service.save,await file.read(service.reader.max_bytes+1),file.filename or 'datasheet.pdf')
    finally:await file.close()
@router.get('/documents/{id}/file')
def file(id:str,service:Archive):
    ref,data=service.get(id)
    return Response(data,media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="datasheet.pdf"','X-Content-Type-Options':'nosniff'})
@router.get('/documents/{id}/pages/{page}',response_model=PagePreview)
def page(id:str,page:int,service:Archive):return service.preview(id,page)
