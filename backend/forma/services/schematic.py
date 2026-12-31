"""Atomic netlist editing, shared by every representation of the circuit."""
from ..domain.models import Project, Net, Endpoint
from ..domain.schematic import SchematicCommand, SchematicResult

class SchematicService:
    COLORS=('#65c5b2','#e4c676','#7da9ed','#ed9c70','#b3a0e5','#a5b3c5')

    @staticmethod
    def key(e: Endpoint):
        return (e.instance_id,e.pin)

    def edit(self, project: Project, command: SchematicCommand) -> SchematicResult:
        p=project.model_copy(deep=True)
        definitions={c.id:c for c in p.components}
        known={(i.id,pin.number) for i in p.instances for pin in definitions[i.component_id].pins}
        def endpoint(e):
            if e is None or self.key(e) not in known: raise ValueError('Pin inesistente.')
            return e
        def net_for(e):
            return next((n for n in p.nets if any(self.key(x)==self.key(e) for x in n.endpoints)),None)
        def get_net(id):
            n=next((n for n in p.nets if n.id==id),None)
            if n is None: raise ValueError('Rete inesistente.')
            return n
        def name(value):
            v=(value or '').strip()
            if not v: raise ValueError('Inserisci un nome di rete.')
            return v
        action=command.action
        if action=='connect':
            a,b=endpoint(command.first),endpoint(command.second)
            if self.key(a)==self.key(b): raise ValueError('Seleziona due pin distinti.')
            na,nb=net_for(a),net_for(b)
            if na and nb:
                if na.id!=nb.id: raise ValueError('I pin appartengono a reti diverse. Usa Unisci reti esplicitamente.')
                return SchematicResult(project=p,message='Pin già collegati alla stessa rete.')
            if na or nb:
                n=na or nb;n.endpoints.append(b if na else a);message=f'Pin aggiunto a {n.name}.'
            else:
                used={n.name for n in p.nets};index=1
                while f'NET_{index}' in used:index+=1
                n=Net(name=name(command.name) if command.name else f'NET_{index}',color=self.COLORS[len(p.nets)%len(self.COLORS)],endpoints=[a,b]);p.nets.append(n);message=f'Rete {n.name} creata.'
        elif action=='disconnect':
            a=endpoint(command.first);n=net_for(a)
            if n is None:raise ValueError('Il pin non è collegato.')
            n.endpoints=[e for e in n.endpoints if self.key(e)!=self.key(a)]
            if len(n.endpoints)<2:p.nets=[x for x in p.nets if x.id!=n.id]
            message='Pin scollegato; eventuale rete con un solo pin rimossa.'
        elif action=='rename':
            n=get_net(command.net_id);n.name=name(command.name);message='Rete rinominata.'
        elif action=='delete':
            n=get_net(command.net_id);p.nets=[x for x in p.nets if x.id!=n.id];message='Rete rimossa.'
        elif action=='merge':
            a,b=get_net(command.net_id),get_net(command.other_net_id)
            if a.id==b.id:raise ValueError('Seleziona due reti distinte.')
            a.endpoints.extend(b.endpoints);p.nets=[x for x in p.nets if x.id!=b.id];message=f'Reti unite in {a.name}. Verifica la compatibilità elettrica.'
        elif action=='place':
            ids={i.id for i in p.instances}
            if not command.places:raise ValueError('Nessun simbolo da spostare.')
            if set(command.places)-ids:raise ValueError('Componente inesistente nello schema.')
            p.schematic={k:v for k,v in {**p.schematic,**command.places}.items() if k in ids}
            message='Schema aggiornato.'
        # Revalidate all canonical limits and references; original remains untouched on failure.
        return SchematicResult(project=Project.model_validate(p.model_dump()),message=message)
