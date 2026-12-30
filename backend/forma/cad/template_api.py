"""Python class adapter, backed by the same typed operations as the GUI and LLM."""
from pydantic import TypeAdapter
from ..domain.templates import TemplateCommand
from ..services.templates import TemplateService

class PythonTemplates:
    def __init__(self,bridge,cad,object_type):
        self.bridge,self.cad,self.object_type=bridge,cad,object_type
        self.service=TemplateService();self.classes={}
    def execute(self,kind,**data):
        if self.bridge.project is None:raise ValueError('Le classi CAD richiedono il progetto completo.')
        cmd=TypeAdapter(TemplateCommand).validate_python(dict(kind=kind,**data))
        project,selected,report=self.service.execute_report(self.cad._project(),cmd)
        if report:
            for issue in report.issues:print("[INTERFERENZA]",issue.message)
            if not report.complete:print("[INTERFERENZA] Controllo incompleto")
        self.bridge.project=project.model_dump(mode='json')
        objects=self.cad._replace(project.cad_objects,[selected] if selected else [])
        return objects[0] if objects else None
    def definition(self,key):return self.service.find(self.cad._project(),key)
    def template(self,key):
        definition=self.definition(key);owner=self;did=definition.id
        if did in self.classes:return self.classes[did]
        # __new__ creates and registers a canonical scene object, not a second geometry engine.
        class Bound(self.object_type):
            def __new__(cls,*,name=None,location=(0,0,0),rotation=None,**values):
                o=owner.execute('instantiate',template=did,name=name,location=location,rotation=rotation,values=values)
                o.__class__=cls;return o
            def __init__(self,**kw):pass
            @property
            def parameters(self):return owner.service.values(owner.definition(did),self.d)
            def update(self,**values):
                owner.require_live(self);return owner.cast(owner.execute('modify',object_id=self.id,values=values))
            def copy(self,*,name=None,location=None,**values):
                owner.require_live(self);return owner.cast(owner.execute('copy',object_id=self.id,name=name,location=location,values=values))
            def detach(self):
                owner.require_live(self);o=owner.execute('detach',object_id=self.id);o.__class__=owner.object_type;return o
        Bound.__name__=definition.name;Bound.__qualname__=definition.name
        Bound.__doc__='Parametric CAD class. Parameters: '+str(self.service.values(definition,definition.body))
        Bound.defaults=self.service.values(definition,self.service.patch(definition,definition.body,{}))
        self.classes[did]=Bound;return Bound
    def require_live(self,obj):
        if obj not in self.bridge.objects:raise ValueError('Istanza non più presente nella scena')
    def cast(self,obj):
        if not obj.d.get('template_id'):raise ValueError('Oggetto senza classe CAD')
        obj.__class__=self.template(obj.d['template_id']);return obj
    def instance(self,key):
        matches=[o for o in self.bridge.objects if o.id==key or o.name==key]
        if len(matches)!=1:raise ValueError('Istanza non trovata o nome ambiguo: usa ID')
        return self.cast(matches[0])
    def define(self,obj,name,bindings=None,formulas=None):
        self.require_live(obj);o=self.execute('define',object_id=obj.id,name=name,bindings=bindings,formulas=formulas or {});
        if o.d.get('template_id'):self.cast(o)
        return self.template(name)
    def import_definition(self,definition):
        self.execute('import',definition=definition);return self.template(definition['id'])
