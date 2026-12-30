"""Transactional regeneration: poses -> port mates -> cable routes -> managed case.
No mutation of caller state; never delete or overwrite unmanaged geometry.
"""
from ..domain.models import Project
from ..domain.spatial_dependencies import SpatialDependencySettings, SpatialDependencyPlan, SpatialDependencyState, digest, fingerprint
from ..domain.spatial_package import unit_key, PackagePose
from .spatial_connections import SpatialConnections
from .package_optimizer import SpatialPackageOptimizer

class SpatialDependencyService:
    def __init__(self,assembly):
        self.connections=SpatialConnections(assembly)
        self.optimizer=SpatialPackageOptimizer(assembly)

    @staticmethod
    def graph(p,plan):
        instances={i.id:i for i in p.instances};components={c.id:c for c in p.components}
        def unit(ref):
            i=instances.get(ref.instance_id)
            if i is None:raise ValueError('Dipendenza: istanza mancante '+ref.instance_id)
            ports=[v for v in components[i.component_id].ports if v.name==ref.name and v.confirmed]
            if len(ports)!=1:raise ValueError('Dipendenza: porta mancante, ambigua o non confermata.')
            return unit_key(i)
        incoming={};edges=[]
        for m in plan.mates:
            a,b=unit(m.fixed),unit(m.moving)
            if not m.compatibility_confirmed:raise ValueError('Conferma compatibilità fisica prima di collegare le porte.')
            if a==b or b in incoming:raise ValueError('Dipendenza: ciclo locale o più genitori per unità mobile.')
            incoming[b]=(a,m);edges.append([a,b])
        order=[];done=set();pending=dict(incoming)
        while pending:
            ready=sorted(k for k,(a,_) in pending.items() if a not in incoming or a in done)
            if not ready:raise ValueError('Ciclo nelle dipendenze di accoppiamento.')
            for k in ready:order.append((k,pending.pop(k)[1]));done.add(k)
        for c in plan.cables:
            edges.extend([[unit(t.port),'cable:'+c.name] for t in (c.start,c.end)])
        if plan.case is not None:
            # Static case depends on all physical sources, including CAD and unbound cables.
            edges.extend([[k,'case'] for k in sorted({unit_key(i) for i in p.instances})])
            edges.extend([['cable:'+n,'case'] for n in sorted({c.name for c in plan.cables}|{c.name for c in p.spatial_cables})])
            edges.extend([['cad:'+o['id'],'case'] for o in p.cad_objects if o.get('generated_group')!='enclosure'])
        return order,edges

    def regenerate(self,p,settings):
        s=SpatialDependencySettings.model_validate(settings);old=p.spatial_dependencies
        plan=s.plan if s.plan is not None else (old.plan if old else SpatialDependencyPlan())
        if not p.package_mode or not p.instances:raise ValueError('Attiva package con almeno una unità.')
        order,edges=self.graph(p,plan)
        if set(s.poses)&{k for k,_ in order}:raise ValueError('Posa dipendente: modifica il genitore o il piano di dipendenze.')
        previous_hashes=old.case_hashes if old else {};byid={o['id']:o for o in p.cad_objects}
        if previous_hashes and any(id not in byid or digest(byid[id])!=value for id,value in previous_hashes.items()):
            raise ValueError('Case gestito modificato o mancante: rigenerazione rifiutata per proteggere le lavorazioni manuali.')
        # Never delete a managed enclosure referenced by unrelated solids/classes.
        managed=set(previous_hashes)
        if managed:
            for o in p.cad_objects:
                if o['id'] not in managed and any(v in str(o) for v in managed):raise ValueError('Case gestito referenziato da un altro solido: rigenerazione rifiutata.')
            if any(managed.intersection(i.members) for i in p.cad_assembly_instances):raise ValueError('Case gestito usato in una classe.')
        remaining=[o for o in p.cad_objects if o['id'] not in managed]
        if (plan.case is not None or order or s.poses or plan.cables) and any(o.get('generated_group')=='enclosure' for o in remaining):
            raise ValueError('Case non gestito presente: nessuna sostituzione implicita.')
        old_names={c.name for c in old.plan.cables} if old else set()
        static=[c for c in p.spatial_cables if c.name not in old_names]
        if {c.name for c in static}&{c.name for c in plan.cables}:raise ValueError('Nome già utilizzato da un cavo non gestito.')
        if len(static)+len(plan.cables)>6:raise ValueError('Massimo sei cavi salvati.')
        # Remove derived outputs only on this private copy. Mate service requires cable-free input.
        q=Project.model_validate({**p.model_dump(),'spatial_dependencies':None,'cad_objects':remaining,'spatial_cables':[]})
        for k,pose in sorted(s.poses.items()):q=self.connections.spatial.set_pose(q,k,pose)
        if not q.package_poses:q=self.connections.spatial.set_pose(q,unit_key(q.instances[0]),PackagePose()) if not q.instances[0].placement_locked else Project.model_validate({**q.model_dump(),'package_poses':{unit_key(q.instances[0]):PackagePose()}})
        stages=[];warnings=[]
        for k,m in order:
            r=self.connections.mate(q,m);q=r['project'];stages.append('mate:'+k)
        q=Project.model_validate({**q.model_dump(),'spatial_cables':static})
        r=self.connections.study(q)
        if r['collisions']:raise ValueError('Posa risultante con sovrapposizioni.')
        ports={(v['instance_id'],v['name']):v for v in r['spatial']['ports'] if v['confirmed']}
        def endpoint(t):
            port=ports[(t.port.instance_id,t.port.name)]
            return tuple(x+t.offset*n for x,n in zip(port['center'],port['normal']))
        for c in plan.cables:
            route=c.model_dump(exclude={'start','end'});route.update(start=endpoint(c.start),end=endpoint(c.end))
            rr=self.connections.route(q,route);q=rr['project'];stages.append('cable:'+c.name)
        r=self.connections.study(q)
        if r['collisions'] or any(not c['clear'] for c in r['spatial'].get('cables',[])):raise ValueError('Dipendenze: verifica finale di pose o cavi non riuscita.')
        case=None;hashes={}
        if plan.case is not None:
            case=self.optimizer.case(q,plan.case);q=case.pop('project');stages.append('case');warnings.extend(case['warnings'])
            for o in q.cad_objects:
                if o['id'] in case['printable_ids']:o['spatial_managed_case']=True
            hashes={o['id']:digest(o) for o in q.cad_objects if o['id'] in case['printable_ids']}
        # Report edges from final sources (includes newly added paths and excludes removed ones).
        _,edges=self.graph(q,plan)
        if plan.mates or plan.cables or plan.case is not None:
            state=SpatialDependencyState(plan=plan,fingerprint=fingerprint(q,plan),case_hashes=hashes)
            q=Project.model_validate({**q.model_dump(),'spatial_dependencies':state})
        warnings.extend(['Rigenerazione esplicita, atomica; nessun solver continuo. I terminali sono punti liberi a distanza dichiarata dalle porte, non modelli di spine o collegamenti elettrici.','Le modifiche esterne al comando rendono lo studio obsoleto; ricalcolare prima della produzione.'])
        return dict(project=q,stages=stages,edges=edges,case=case,warnings=warnings)
