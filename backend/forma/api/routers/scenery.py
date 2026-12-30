"""Scenery catalogue and instant plan (no CAD). Thin endpoints only."""
from fastapi import APIRouter, HTTPException
from ...domain.scenery import AdaptRequest, ScenerySettings

router = APIRouter(prefix='/scenery', tags=['scenery'])


@router.get('/catalog')
def catalog():
    from ...cad.scenery import catalog as build
    return build()


@router.post('/plan')
def plan(request: ScenerySettings):
    from ...cad.scenery import plan as run
    try:
        return run(request)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post('/adapt')
def adapt(request: AdaptRequest):
    from ...cad.scenery.adapt import adapt as run
    try:
        return run(request)
    except ValueError as e:
        raise HTTPException(422, str(e))
