"""Read-only nominal ECAD dimensions; stored snapshots make stale drafts loadable."""
from .assembly_classes import ElectronicFormulaSource, FormulaLink


def electronic_refs(instances):
    for instance in instances:
        for target, link in instance.parameter_links.items():
            if isinstance(link, FormulaLink):
                for alias, ref in link.sources.items():
                    if isinstance(ref, ElectronicFormulaSource):
                        yield instance, target, alias, ref


def validate_snapshots(instances):
    for _, _, _, ref in electronic_refs(instances):
        if ref.component_id is None or ref.captured_value <= 0:
            raise ValueError('Snapshot quota elettronica mancante o non valido')


def capture(project, ref, *, new=False):
    matches=[i for i in project.instances if i.id==ref.electronic_instance]
    if len(matches)!=1:
        raise ValueError('Istanza elettronica mancante o ambigua: '+ref.electronic_instance)
    instance=matches[0]
    if not new and instance.component_id!=ref.component_id:
        raise ValueError('Componente elettronico sostituito: scollega e ricrea la formula')
    components=[c for c in project.components if c.id==instance.component_id]
    if len(components)!=1 or not components[0].verified:
        raise ValueError('Componente elettronico mancante o non confermato')
    component=components[0]
    return ElectronicFormulaSource(electronic_instance=instance.id, dimension=ref.dimension,
                                   component_id=component.id, captured_value=getattr(component,ref.dimension))


def electronic_parameter_status(project):
    result=[]
    for instance,target,alias,ref in electronic_refs(project.cad_assembly_instances):
        entry=dict(instance=instance.id,parameter=target,alias=alias,electronic_instance=ref.electronic_instance,
                   dimension=ref.dimension,captured_value=ref.captured_value,current_value=None,stale=True)
        try:
            current=capture(project,ref)
            entry.update(current_value=current.captured_value,stale=current!=ref)
        except ValueError as error:
            entry['error']=str(error)
        result.append(entry)
    return result
