import json,subprocess,sys,tempfile
from pathlib import Path
from ..cad.geometry import build,export_step,solid
from ..cad.model import validate
import cadquery as cq

class CadService:
    def mesh(self,objects,check_interference=True,encoding='json'):
        cache={}
        report=build(objects,shapes_cache=cache,encoding=encoding)
        if check_interference:
            from ..cad import progress
            progress.stage('Controllo delle interferenze')
            from .interference import InterferenceService
            report["interference"]=InterferenceService().check(objects,shapes_cache=cache).model_dump(mode="json")
        else:
            report["interference"]=None
        return report
    def script(self,objects,selected,script,project=None):
        validate(objects)
        if project is not None and project.cad_objects!=objects:raise ValueError('Scena e progetto non coincidono')
        if len(script)>200000:raise ValueError('Script troppo lungo')
        result=subprocess.run([sys.executable,'-m','forma.cad.script_worker'],input=json.dumps({'objects':objects,'selected':selected,'script':script,'project':project.model_dump(mode='json') if project else None}),capture_output=True,text=True,timeout=120)
        if result.returncode:raise ValueError(result.stderr[-2000:] or 'Python failed')
        out=json.loads(result.stdout)
        if 'error' in out:raise ValueError(out['error'])
        return out
    def export(self,objects,ids,fmt,project=None):
        from ..domain.spatial_dependencies import require_exportable_scene
        if fmt not in ('stl','step'):raise ValueError('Formato CAD non supportato')
        require_exportable_scene(objects,project)
        validate(objects); selected=set(ids);byid={o['id']:o for o in objects};cache={}
        shapes=[solid(o,byid,cache) for o in objects if o['id'] in selected and o['type']!='line' and o.get('reference_kind')!='electronics' and not o.get('manufacturing_reference')]
        if not shapes:raise ValueError('Seleziona almeno un solido')
        compound=cq.Compound.makeCompound(shapes)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/('model.'+fmt);cq.exporters.export(compound,str(path));return path.read_bytes()

    def measure(self,objects,object_id,other_id=None):
        """B-rep metrics in world coordinates, read-only; distance is not signed."""
        validate(objects);byid={o['id']:o for o in objects};cache={}
        def get(key):
            if key not in byid or byid[key]['type']=='line':raise ValueError('Solido da misurare non trovato')
            return solid(byid[key],byid,cache)
        shape=get(object_id);b=shape.BoundingBox()
        report=dict(object_id=object_id,volume_mm3=shape.Volume(),surface_mm2=shape.Area(),
                    bounds_mm=[b.xlen,b.ylen,b.zlen],center_mm=list(shape.Center().toTuple()))
        if other_id is not None:
            if other_id==object_id:raise ValueError('Seleziona due solidi distinti')
            other=get(other_id)
            report.update(other_id=other_id,minimum_distance_mm=shape.distance(other),intersection_mm3=shape.intersect(other).Volume())
        return report

    def measure_faces(self,objects,object_id,other_id=None):
        """Planar face normals, centers and areas in world coordinates.

        Face indices are transient, never persistent topological references.
        Return angles between pairs of outward normals for the current shapes.
        """
        import math
        validate(objects);byid={o['id']:o for o in objects};cache={}
        def faces(key):
            if key not in byid or byid[key]['type']=='line':raise ValueError('Solido da misurare non trovato')
            shape=solid(byid[key],byid,cache)
            return [dict(index=i,center_mm=list(f.Center().toTuple()),normal=list(f.normalAt().normalized().toTuple()),area_mm2=f.Area())
                    for i,f in enumerate(shape.Faces()) if f.geomType()=='PLANE']
        a=faces(object_id);b=a if other_id is None else faces(other_id)
        if len(a)*len(b)>10000:raise ValueError('Troppe coppie di facce; misura non disponibile')
        pairs=[]
        for f in a:
            for g in b:
                if (other_id is None or other_id==object_id) and f['index']>=g['index']:continue
                dot=sum(x*y for x,y in zip(f['normal'],g['normal']))
                angle=math.degrees(math.acos(max(-1.,min(1.,dot))))
                pairs.append(dict(first_index=f['index'],second_index=g['index'],normal_angle_deg=angle,plane_angle_deg=min(angle,180-angle)))
        return dict(object_id=object_id,other_id=other_id,faces=a,other_faces=None if other_id is None else b,angles=pairs)
