"""Robot catalogue and instant plan (no CAD). Thin endpoints only."""
from fastapi import APIRouter, HTTPException
from ...domain.robot import RobotSettings

router = APIRouter(prefix='/robots', tags=['robots'])


@router.get('/catalog')
def catalog():
    from ...cad.robot import catalog as build
    return build()


@router.post('/plan')
def plan(request: RobotSettings):
    from ...cad.robot import plan as run
    try:
        return run(request)
    except ValueError as e:
        raise HTTPException(422, str(e))
