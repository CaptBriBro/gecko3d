"""Track catalogue and cheap layout planning (no CAD). Thin endpoints only."""
from fastapi import APIRouter, Header, HTTPException
from pydantic import Field
from ...domain.models import Model
from ...domain.track import TrackFamily, TrackLayoutItem
from ...domain.track_sim import TrackSimRequest, TrackFitRequest

router = APIRouter(prefix='/tracks', tags=['tracks'])


class PlanRequest(Model):
    family: TrackFamily
    items: list[TrackLayoutItem] = Field(min_length=1, max_length=40)
    elevation: float = Field(default=0, ge=0, le=800)


@router.get('/catalog')
def catalog(family: TrackFamily | None = None):
    from ...cad.track import catalog as build
    try:
        return build(family)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post('/plan')
def plan(request: PlanRequest):
    from ...cad.track import family, plan_layout
    try:
        return plan_layout(family(request.family), request.items, request.elevation)
    except ValueError as e:
        raise HTTPException(422, str(e))


class HeightsRequest(Model):
    """Raise / lower joints by whole height steps, or bring them to one level (no CAD)."""
    family: TrackFamily
    items: list[TrackLayoutItem] = Field(min_length=1, max_length=40)
    elevation: float = Field(default=0, ge=0, le=800)
    joints: list[int] | None = Field(default=None, max_length=41)   # None = every joint
    delta: int = Field(default=0, ge=-40, le=40)                      # height steps
    level: float | None = Field(default=None, ge=0, le=800)           # target mm (snapped to the step)
    base: float = Field(default=0, ge=0, le=400)                      # common plinth of the supports


@router.post('/heights')
def heights(request: HeightsRequest):
    from ...cad.track import family
    from ...cad.track.heights import edit_heights
    try:
        return edit_heights(family(request.family), request.items, request.elevation, request.joints,
                            request.delta, request.level, request.base)
    except ValueError as e:
        raise HTTPException(422, str(e))


def _tracked(progress_id, span, label):
    try:
        from .progress import tracked
        return tracked(progress_id, span, label)
    except Exception:   # progress module unavailable: no-op
        from contextlib import nullcontext
        return nullcontext()


@router.post('/simulate')
def simulate(request: TrackSimRequest,
             x_progress_id: str | None = Header(default=None, alias='X-Progress-Id', max_length=100),
             x_progress_span: str | None = Header(default=None, alias='X-Progress-Span', max_length=40)):
    """Run the train along the layout ("Simula marcia"). Sync: runs in the threadpool."""
    from ...cad.track.simulate import simulate as run
    try:
        with _tracked(x_progress_id, x_progress_span, 'Simulazione di marcia'):
            return run(request)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post('/fit')
def fit(request: TrackFitRequest,
        x_progress_id: str | None = Header(default=None, alias='X-Progress-Id', max_length=100),
        x_progress_span: str | None = Header(default=None, alias='X-Progress-Span', max_length=40)):
    """Fit check of a vehicle on a single piece ("Prova di montaggio")."""
    from ...cad.track.simulate import fit_check
    try:
        with _tracked(x_progress_id, x_progress_span, 'Prova di montaggio'):
            return fit_check(request)
    except ValueError as e:
        raise HTTPException(422, str(e))


castle_router = APIRouter(prefix='/castle', tags=['castle'])


@castle_router.get('/catalog')
def castle_catalog():
    from ...cad.castle import catalog as build
    return build()
