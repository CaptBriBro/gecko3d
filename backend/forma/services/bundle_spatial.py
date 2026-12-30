"""Transfer only self-contained, fresh spatial plans. No implicit regeneration.
Fingerprints bind the new project ID, never bless a stale source.
"""
from ..core.errors import InvalidInput
from ..domain.models import Project
from ..domain.spatial_dependencies import fingerprint, is_stale
from .spatial_dependencies import SpatialDependencyService


def has_spatial(p):
    return p.spatial_dependencies is not None or any(o.get('spatial_managed_case') for o in p.cad_objects)


def validate_spatial(p):
    if not has_spatial(p):
        return
    state=p.spatial_dependencies
    if state is None or not p.package_mode or not p.instances or is_stale(p):
        raise InvalidInput('Dipendenze spaziali OBSOLETE o incomplete: rigenera il piano prima del backup.')
    marked={o['id'] for o in p.cad_objects if o.get('spatial_managed_case') is True}
    if marked!=set(state.case_hashes) or not {c.name for c in state.plan.cables} <= {c.name for c in p.spatial_cables}:
        raise InvalidInput('Output spaziali mancanti o non coerenti.')
    try:
        SpatialDependencyService.graph(p,state.plan)
    except (ValueError, KeyError) as e:
        raise InvalidInput('Piano spaziale non valido: '+str(e)) from e


def rebind(p, pid, name):
    validate_spatial(p)
    data=p.model_dump(mode='json');data.update(id=pid,name=name,revision=0,assistant_history=[])
    q=Project.model_validate(data)
    if q.spatial_dependencies is not None:
        state=q.spatial_dependencies.model_copy(update={'fingerprint':fingerprint(q,q.spatial_dependencies.plan)})
        q=Project.model_validate({**q.model_dump(mode='json'),'spatial_dependencies':state.model_dump(mode='json')})
        validate_spatial(q)
    return q
