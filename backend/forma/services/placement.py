"""Application layer for deterministic placement and stale-safe review."""
from ..domain.placement import PlacementMetrics,PlacementCandidate,PlacementResult
from ..assembly.placement import PlacementEngine
from .history import ProjectFingerprint,ProjectHistory
from ..core.errors import Conflict,InvalidInput

class PlacementService:
    def __init__(self,layout):self.layout=layout;self.engine=PlacementEngine(layout)
    def evaluate(self,p,settings,name):
        report=self.layout.plan(p);bounds=report.bounds or (0,0,0,0);s=p.enclosure
        extra=p.layout.wire_diameter/2 if any(c.kind=='jumper' and c.status=='planned' for c in report.connections) else 0
        margin=s.clearance+s.wall+extra+(s.screw_diameter+4 if s.lid_style=='screws' else 0)
        w=bounds[2]-bounds[0]+2*margin;l=bounds[3]-bounds[1]+2*margin
        port_gap,blocked,warnings=self.engine.port_metrics(p,report)
        height=report.max_z+s.headroom+(s.lip_height if s.lid_style=='lip' else 0)+s.lid
        # Envelope estimate includes protruding closure geometry.
        if s.lid_style=='snap':w+=2*(s.lid_clearance+s.snap_beam_thickness)
        elif s.lid_style=='hinge':
            r=s.hinge_pin_diameter/2+s.lid_clearance+1.5;l+=2*r+s.lid_clearance;height+=max(0,r-s.lid)
        elif s.lid_style=='slide':height+=s.lid_clearance+s.wall/2
        elif s.lid_style=='recess':height+=s.lid_clearance
        fits=(settings.max_height is None or height<=settings.max_height+1e-6) and (settings.max_width is None or w<=settings.max_width+1e-6) and (settings.max_length is None or l<=settings.max_length+1e-6)
        if not fits:warnings.append('Il package supera le dimensioni esterne richieste.')
        metrics=PlacementMetrics(width=round(w,3),length=round(l,3),area=round(w*l,3),height=round(height,3),volume=round(w*l*height,3),levels=len({i.elevation for i in p.instances}),cable_mm=round(sum(c.cut_length_mm or 0 for c in report.connections if c.status=='planned'),3),port_gap_mm=port_gap,blocked_ports=blocked,errors=sum(i.severity=='error' for i in report.issues),unrouted=sum(c.status=='unrouted' for c in report.connections),fits=fits)
        return PlacementCandidate(name=name,project=p,metrics=metrics,layout=report,warnings=warnings)
    @staticmethod
    def score(c,objective,stack=False):
        m=c.metrics;prior=(m.errors,m.unrouted,m.blocked_ports,not m.fits)
        return (*prior,*({'compact':((m.volume,m.area,m.cable_mm,m.port_gap_mm) if stack else (m.area,m.cable_mm,m.port_gap_mm)),'wiring':(m.cable_mm,m.area,m.port_gap_mm),'ports':(m.port_gap_mm,m.area,m.cable_mm)}[objective]),c.name)
    def optimize(self,p,settings):
        if not p.instances:raise InvalidInput('Aggiungi almeno un componente.')
        if len(p.instances)>32:raise InvalidInput('Ottimizzazione limitata a 32 istanze.')
        before=self.evaluate(p,settings,'current');candidates=[before];seen={ProjectFingerprint.state(p)}
        for style in ('compact','wiring','ports'):
            candidate=self.engine.arrange(p,settings,style);fingerprint=ProjectFingerprint.state(candidate)
            if fingerprint in seen:continue
            seen.add(fingerprint);candidates.append(self.evaluate(candidate,settings,style))
        if settings.allow_stack and p.package_mode:
            # Start from one valid local packing, compare two deterministic vertical layouts.
            planar=sorted(candidates,key=lambda c:self.score(c,settings.objective))[0].project
            for style in ('aligned','stagger'):
                candidate=self.engine.stack(planar,settings,style);fingerprint=ProjectFingerprint.state(candidate)
                if fingerprint in seen:continue
                seen.add(fingerprint);candidates.append(self.evaluate(candidate,settings,'stack-'+style))
        candidates.sort(key=lambda c:self.score(c,settings.objective,settings.allow_stack))
        return PlacementResult(base_hash=ProjectFingerprint.base(p),before=before.metrics,candidates=candidates,note='Ricerca deterministica limitata a disposizioni planari e, se abilitate, due alternative multilivello; non è un optimum globale. Le reti, i terminali e i componenti bloccati non cambiano. Verificare meccanicamente connessioni e case.')
    def choose(self,p,settings,name):
        result=self.optimize(p,settings);c=next((x for x in result.candidates if x.name==name),None)
        if c is None:raise InvalidInput('Disposizione non disponibile.')
        return c
    def apply(self,request):
        if ProjectFingerprint.base(request.project)!=request.base_hash:raise Conflict('Progetto modificato: ricalcolare la disposizione.')
        c=self.choose(request.project,request.settings,request.candidate_name)
        if c.metrics.errors or c.metrics.unrouted or c.metrics.blocked_ports or not c.metrics.fits:raise InvalidInput('Risolvi i problemi bloccanti prima di applicare la proposta automatica.')
        if ProjectFingerprint.state(c.project)==ProjectFingerprint.state(request.project):return request.project
        return ProjectHistory.record(request.project,c.project,'Ottimizzazione package','Disposizione '+c.name,'deterministic-placement',['Posizionamento del package in XYZ; rigenerare il case.'])
