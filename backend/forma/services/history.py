"""Shared, bounded history for explicitly approved AI project changes."""
import hashlib
import json
from datetime import datetime, timezone
from ..core.errors import Conflict, InvalidInput
from ..domain.models import Project, AssistantHistoryEntry

class ProjectFingerprint:
    @staticmethod
    def snapshot(project: Project) -> dict:
        data=project.model_dump(mode='json',exclude={'revision','assistant_history'})
        # Preserve v1.0 history fingerprints when newly added evidence fields are empty.
        def evidence_defaults(e):
            if e:
                for key in ('document','sha256','box'):
                    if e.get(key) is None:e.pop(key,None)
        for key in ('cad_templates','cad_assembly_templates','cad_assembly_instances','organic_placements'):
            if not data.get(key):data.pop(key,None)
        for key in ('cad_templates','cad_assembly_templates'):
            for d in data.get(key,[]):
                if not d.get('formulas'):d.pop('formulas',None)
                if not d.get('anchors'):d.pop('anchors',None)
                if not d.get('parameters'):d.pop('parameters',None)
                if not d.get('children'):d.pop('children',None)
                if d.get('predecessor_id') is None:d.pop('predecessor_id',None)
        for i in data.get('cad_assembly_instances',[]):
            if not i.get('parameter_links'):i.pop('parameter_links',None)
            for key in ('slider','revolute','gear_coupling','mate'):
                if i.get(key) is None:i.pop(key,None)
            if i.get('revolute') and i['revolute'].get('axis')==[0,0,1]:i['revolute'].pop('axis',None)
        if not data.get('package_mode'):data.pop('package_mode',None)
        if not data.get('package_poses'):data.pop('package_poses',None)
        if not data.get('spatial_cables'):data.pop('spatial_cables',None)
        if not data.get('schematic'):data.pop('schematic',None)
        if not data.get('spatial_dependencies'):data.pop('spatial_dependencies',None)
        from ..domain.spatial_dependencies import omit_default_radii
        omit_default_radii(data['enclosure'])
        if data.get('spatial_dependencies'):omit_default_radii(data['spatial_dependencies']['plan'].get('case'))
        for key,default in [('retention',False),('retention_clearance',.25),('retention_width',1.2)]:
            if data['enclosure'].get(key)==default:data['enclosure'].pop(key,None)
        for i in data['instances']:
            for key,default in [('carrier',None),('carrier_method','pcb'),('cable_pins',[]),('internal_ports',[]),('placement_locked',False),('elevation',0)]:
                if i.get(key)==default:i.pop(key,None)
        for c in data['components']:
            if not c.get('evidence'):c.pop('evidence',None)
            if c.get('footprint') and not c['footprint'].get('provisional'):c['footprint'].pop('provisional',None)
            for pin in c['pins']:
                evidence_defaults(pin.get('evidence'))
                if pin.get('pad_evidence') is None:pin.pop('pad_evidence',None)
            for port in c['ports']:
                if port.get('evidence') is None:port.pop('evidence',None)
        return data

    @classmethod
    def _normalize(cls,value):
        # JavaScript serializes integral floats as integers (and -0 as 0).
        # Treat these JSON representations as the same engineering value.
        if isinstance(value,float) and value.is_integer(): return int(value)
        if isinstance(value,dict): return {k:cls._normalize(v) for k,v in value.items()}
        if isinstance(value,(list,tuple)): return [cls._normalize(v) for v in value]
        return value

    @classmethod
    def encode(cls,data: dict) -> str:
        return json.dumps(cls._normalize(data),sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)

    @classmethod
    def state(cls,project: Project) -> str:
        return hashlib.sha256(cls.encode(cls.snapshot(project)).encode()).hexdigest()

    @classmethod
    def base(cls,project: Project) -> str:
        return hashlib.sha256(cls.encode(project.model_dump(mode='json')).encode()).hexdigest()


class ProjectHistory:
    @staticmethod
    def record(project,candidate,instruction,message,model,changes):
        if candidate.id!=project.id or candidate.revision!=project.revision: raise InvalidInput('Identità o revisione non coerente')
        after=ProjectFingerprint.state(candidate)
        if after==ProjectFingerprint.state(project): raise InvalidInput('Nessuna modifica da applicare.')
        before=ProjectFingerprint.encode(ProjectFingerprint.snapshot(project))
        if len(before)>1000000: raise InvalidInput('Progetto troppo grande per la cronologia reversibile.')
        entry=AssistantHistoryEntry(timestamp=datetime.now(timezone.utc).isoformat(),instruction=instruction[:5000],message=message[:5000],model=model[:200],changes=changes,before=before,after_hash=after)
        return Project.model_validate({**candidate.model_dump(), 'assistant_history':[*project.assistant_history[-7:],entry]})

    @staticmethod
    def undo(project):
        if not project.assistant_history: raise InvalidInput('Nessuna modifica AI da annullare.')
        last=project.assistant_history[-1]
        if ProjectFingerprint.state(project)!=last.after_hash: raise Conflict('Il progetto contiene altre modifiche: annullamento AI non sicuro.')
        before=json.loads(last.before)
        if before.get('id')!=project.id: raise InvalidInput('Snapshot di un altro progetto.')
        return Project.model_validate({**before,'revision':project.revision,'assistant_history':project.assistant_history[:-1]})
