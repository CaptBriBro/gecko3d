"""Persistent, explicit dependencies for the spatial package (not an electrical netlist)."""
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .spatial_connections import PortRef, SpatialMateSettings
from .spatial_package import PackagePose
from .package_optimizer import SpatialCaseSettings
import hashlib, json

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class CableTerminal(Strict):
    port: PortRef
    offset: float=Field(gt=0,le=100) # declared free point outside connector along outward normal

class LinkedCable(Strict):
    name: str=Field(min_length=1,max_length=80)
    start: CableTerminal
    end: CableTerminal
    diameter: float=Field(default=1,gt=0,le=20)
    clearance: float=Field(default=.5,ge=0,le=10)
    min_bend_radius: float=Field(default=0,ge=0,le=50)
    margin: float=Field(default=5,ge=1,le=50)

class SpatialDependencyPlan(Strict):
    mates: list[SpatialMateSettings]=Field(default_factory=list,max_length=12)
    cables: list[LinkedCable]=Field(default_factory=list,max_length=6)
    case: SpatialCaseSettings | None=None

    @model_validator(mode='after')
    def check(self):
        if len({c.name for c in self.cables})!=len(self.cables):raise ValueError('Nomi dei cavi dipendenti duplicati.')
        if self.case and self.case.cable_paths:raise ValueError('Case dipendente: usare cavi salvati, non percorsi temporanei.')
        return self

class SpatialDependencySettings(Strict):
    # None reuses the saved plan. A supplied plan replaces it explicitly.
    plan: SpatialDependencyPlan | None=None
    poses: dict[str,PackagePose]=Field(default_factory=dict,max_length=32)

class SpatialDependencyState(Strict):
    plan: SpatialDependencyPlan
    fingerprint: str=Field(pattern=r'^[a-f0-9]{64}$')
    case_hashes: dict[str,str]=Field(default_factory=dict,max_length=3)


def digest(value):
    def normalized(v):
        if isinstance(v,float) and v.is_integer():return int(v)
        if isinstance(v,dict):return {k:normalized(x) for k,x in v.items()}
        if isinstance(v,(list,tuple)):return [normalized(x) for x in v]
        return v
    return hashlib.sha256(json.dumps(normalized(value),sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def omit_default_radii(settings):
    if settings is not None:
        for key,value in (('corner_radius',0),('inner_corner_radius',-1),('seal_width',0),('seal_inset',3),('seal_depth',1),('seal_clearance',.1),('lid_countersink_diameter',0),('lid_countersink_depth',1)):
            if settings.get(key)==value:settings.pop(key,None)


def fingerprint(p,plan):
    # Include physical sources and derived outputs. Unrelated revision/name/history edits do not stale the study.
    # organic_placements: GLB visual references only, never a physical source of the spatial plan.
    data=p.model_dump(mode='json',exclude={'revision','name','assistant_history','spatial_dependencies','organic_placements'})
    plan_data=plan.model_dump(mode='json')
    omit_default_radii(data['enclosure']);omit_default_radii(plan_data.get('case'))
    return digest(dict(project=data,plan=plan_data))


def is_stale(project):
    """Canonical freshness rule for preview and project-aware export."""
    state=project.spatial_dependencies
    if state is None:
        return False
    byid={o['id']:o for o in project.cad_objects}
    marked={o['id'] for o in project.cad_objects if o.get('spatial_managed_case')}
    return (fingerprint(project,state.plan)!=state.fingerprint
            or not marked.issubset(state.case_hashes)
            or bool(state.plan.case)!=bool(state.case_hashes)
            or any(key not in byid or digest(byid[key])!=value
                   for key,value in state.case_hashes.items()))

def require_exportable_scene(objects, project=None):
    """Prevent accidental stale export; not an authentication boundary."""
    marked=any(o.get('spatial_managed_case') for o in objects)
    if project is None:
        if marked:
            raise ValueError('Case spaziale gestito: esportazione richiede il progetto completo.')
        return
    if project.cad_objects!=objects:
        raise ValueError('Scena e progetto non coincidono')
    if marked and project.spatial_dependencies is None:
        raise ValueError('Case spaziale gestito senza piano di dipendenze.')
    from .electronic_parameters import electronic_parameter_status
    if any(entry['stale'] for entry in electronic_parameter_status(project)):
        raise ValueError('Quote elettroniche OBSOLETE: aggiorna i collegamenti CAD/ECAD prima di esportare.')
    if is_stale(project):
        raise ValueError('Dipendenze spaziali OBSOLETE: rigenera il piano prima di esportare.')
