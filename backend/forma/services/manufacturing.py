"""Derive BOM, wiring cut list and assembly checklist from the canonical layout."""
from collections import Counter, defaultdict
from ..domain.models import Project
from ..domain.layout import LayoutIssue
from ..domain.manufacturing import ManufacturingReport, BOMItem, MaterialItem, AssemblyStep
from .layout import LayoutService
from .electronics import CircuitService

class ManufacturingService:
    def __init__(self,layout: LayoutService,circuit: CircuitService):
        self.layout=layout;self.circuit=circuit

    def report(self,p: Project)->ManufacturingReport:
        plan=self.layout.plan(p)
        refs=defaultdict(list)
        for i in p.instances:refs[i.component_id].append(i.label)
        bom=[BOMItem(component_id=c.id,name=c.name,quantity=len(refs[c.id]),references=refs[c.id],source=c.source,verified=c.verified) for c in p.components if refs[c.id]]
        planned=[c for c in plan.connections if c.status=='planned'];unresolved=len(plan.connections)-len(planned)
        materials=[]
        if plan.board:
            b=plan.board;desc='PCB personalizzato' if p.method=='pcb' else 'Basetta millefori'
            materials.append(MaterialItem(description=desc,quantity=1,unit='pz',note=f'{b.xmax-b.xmin:.2f} × {b.ymax-b.ymin:.2f} × {b.thickness:.2f} mm (ingombro previsto)'))
        for c in plan.carriers:
            b=c.bounds;materials.append(MaterialItem(description=f"Carrier {c.id} · {c.method}",quantity=1,unit="pz",note=f"{b.xmax-b.xmin:.2f} × {b.ymax-b.ymin:.2f} × {b.thickness:.2f} mm"))
        # Group cut lengths, never include unresolved wires in a purchasing list.
        for (kind,length),qty in sorted(Counter((c.kind,c.cut_length_mm) for c in planned if c.cut_length_mm is not None).items()):
            materials.append(MaterialItem(description='Jumper' if kind=='jumper' else 'Filo isolato',quantity=qty,unit='pz',note=f'{length:g} mm per pezzo; verificare terminazioni, sezione e corrente.'))
        if p.instances:materials.append(MaterialItem(description='Contenitore stampabile',quantity=1,unit='set',note='Corpo e coperchio; controllare tolleranze, fissaggi e aperture.'))
        issues=list(plan.issues)
        for w in self.circuit.analyze(p)['warnings']:
            if not any(i.message==w['message'] for i in issues):issues.append(LayoutIssue(severity=w['severity'],code='ERC',message=w['message']))
        if not p.nets:issues.append(LayoutIssue(severity='error',code='NO_CONNECTIONS',message='Definire le connessioni prima di assemblare.'))
        steps=[AssemblyStep(title='1 · Verifica componenti',instruction='Confronta pinout, dimensioni, tensioni e porte con datasheet e campioni fisici; risolvi tutte le anomalie.'),AssemblyStep(title='2 · Preparazione supporto',instruction={'pcb':'Rivedi footprint e routing in un ECAD con DRC; non inviare questo piano direttamente in produzione.','perfboard':'Verifica passo e fori, presenta i moduli sulla basetta e controlla lo spazio sotto i ponticelli.','jumper':'Predisponi fissaggi e connettori compatibili, verifica ingombri e accesso alle porte.'}[p.method]),AssemblyStep(title='3 · Collegamenti',instruction=f'Controlla i {len(planned)} collegamenti pianificati e risolvi i {unresolved} non pianificati. Lavora a circuito non alimentato.'),AssemblyStep(title='4 · Test e contenitore',instruction='Verifica continuità e assenza di corti prima di alimentare; prova fisicamente il montaggio e il passaggio dei cavi prima di stampare il case definitivo.')]
        return ManufacturingReport(project_name=p.name,revision=p.revision,method=p.method,bom=bom,materials=materials,connections=plan.connections,issues=issues,steps=steps,planned_connections=len(planned),unresolved_connections=unresolved,total_wire_mm=round(sum(c.cut_length_mm or 0 for c in planned),2),ready_for_review=plan.complete and not any(i.severity=='error' for i in issues))
