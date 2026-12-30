"""Discrete linear/rotational preview, without mutating the project."""
from ..domain.assembly_classes import SetSlider,SetRevolute
from ..domain.interference import SweepReport,InterferenceReport
from .assembly_classes import AssemblyClassService
from .interference import InterferenceService

class MotionService:
    def sweep(self,project,instance,steps=5,minimum_clearance=0):
        if not 2<=steps<=9:raise ValueError('Da 2 a 9 campioni')
        if not 0<=minimum_clearance<=100:raise ValueError('Gioco minimo da 0 a 100 mm')
        engine=AssemblyClassService();i=engine.find(project.cad_assembly_instances,instance)
        joint=i.slider or i.revolute
        if not joint:raise ValueError('Giunto non definito')
        if i.gear_coupling:raise ValueError('Esegui la scansione sul gruppo motore')
        focus=set(i.members);descendants={i.id}
        while True:
            children=[x for x in project.cad_assembly_instances if x.id not in descendants and (x.parent in descendants or (x.gear_coupling and x.gear_coupling.driver in descendants))]
            if not children:break
            for child in children:descendants.add(child.id);focus.update(child.members)
        checker=InterferenceService(budget=40);samples=[]
        for k in range(steps):
            v=joint.minimum+(joint.maximum-joint.minimum)*k/(steps-1)
            try:
                cmd=SetSlider(instance=i.id,travel=v) if i.slider else SetRevolute(instance=i.id,angle=v)
                p,_=engine.execute(project,cmd)
                report=checker.check(p.cad_objects,focus,minimum_clearance)
                samples.append({'travel':v,'report':report.model_dump(mode='json')})
            except ValueError as e:
                samples.append({'travel':v,'error':str(e),'report':InterferenceReport(complete=False,minimum_clearance_mm=minimum_clearance).model_dump(mode='json')})
        return SweepReport(samples=samples,unit='mm' if i.slider else 'deg',complete=all(s['report']['complete'] for s in samples)).model_dump(mode='json')
