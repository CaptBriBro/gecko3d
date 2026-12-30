"""Progress of long CAD requests (client-chosen id, see forma.cad.progress)."""
from fastapi import APIRouter, HTTPException
from ...cad import progress

router = APIRouter(prefix='/progress', tags=['progress'])


def parse_span(raw: str | None, default: tuple[float, float] = (0.0, 1.0)) -> tuple[float, float]:
    """'0,0.85' -> (0.0, 0.85); invalid values fall back to ``default``."""
    if not raw:
        return default
    try:
        a, b = (float(x) for x in raw.split(',', 1))
    except ValueError:
        return default
    if not (0 <= a <= 1 and 0 <= b <= 1) or b < a:
        return default
    return a, b


def tracked(progress_id: str | None, span: str | None, label: str):
    """Context manager for an endpoint body; no-op without an id."""
    return progress.task(progress_id, parse_span(span), label)


@router.get('/{progress_id}')
def get_progress(progress_id: str):
    snap = progress.get(progress_id)
    if snap is None:
        raise HTTPException(404, 'Avanzamento non disponibile (non ancora iniziato o scaduto)')
    return snap


@router.post('/{progress_id}/cancel')
def cancel_progress(progress_id: str):
    known = progress.cancel(progress_id)
    return {'id': progress_id, 'cancelled': True, 'known': known}
