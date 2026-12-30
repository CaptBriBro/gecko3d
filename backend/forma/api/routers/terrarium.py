"""Terrarium catalogue and instant plan (no CAD). Thin endpoints only."""
from fastapi import APIRouter, HTTPException
from ...domain.terrarium import TerrariumSettings

router = APIRouter(prefix='/terrarium', tags=['terrarium'])


@router.get('/catalog')
def catalog():
    from ...cad.terrarium import catalog as build
    return build()


@router.post('/workshop')
def workshop(request: TerrariumSettings):
    from ...cad.terrarium import workshop as run
    return _checked(run, request)


@router.post('/plan')
def plan(request: TerrariumSettings):
    from ...cad.terrarium import plan as run
    return _checked(run, request)


def _checked(run, request):
    try:
        return run(request)
    except ValueError as e:
        raise HTTPException(422, str(e))
