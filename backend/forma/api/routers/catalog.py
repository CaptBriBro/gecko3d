from typing import Annotated
from fastapi import APIRouter, Depends
from ..dependencies import get_catalog
from ...domain.models import Component
from ...services.catalog import ComponentCatalog

router = APIRouter(tags=['catalog'])


@router.get('/catalog', response_model=list[Component])
def catalog(service: Annotated[ComponentCatalog, Depends(get_catalog)]):
    return service.parts()
