"""Python class handles over the shared template service; no duplicated geometry."""
from pydantic import TypeAdapter
from ..domain.templates import TemplateCommand
from ..services.templates import TemplateService
from ..services.assembly_classes import AssemblyClassService

class PythonAssemblies:
    def __init__(self,bridge,cad):self.bridge,self.cad=bridge,cad;self.service=AssemblyClassService();self.classes={}
    def execute(self,kind,**data):
        if self.bridge.project is None:raise ValueError('Le classi assemblaggio richiedono il progetto completo')
        command=TypeAdapter(TemplateCommand).validate_python(dict(kind=kind,**data));p,selected,report=TemplateService().execute_report(self.cad._project(),command)
        if report:
            for issue in report.issues:print("[INTERFERENZA]",issue.message)
            if not report.complete:print("[INTERFERENZA] Controllo incompleto")
        self.bridge.project=p.model_dump(mode='json');self.cad._replace(p.cad_objects,[selected] if selected else [])
        return next((i.id for i in p.cad_assembly_instances if selected in i.members),None)
    def definition(self,key):return self.service.find(self.cad._project().cad_assembly_templates,key)
    def record(self,key):return self.service.find(self.cad._project().cad_assembly_instances,key)
    def template(self,key):
        d=self.definition(key);owner=self;did=d.id
        if did in self.classes:return self.classes[did]
        class Bound:
            def __init__(self,*,name=None,location=(0,0,0),**values):self._id=owner.execute('assembly_instantiate',template=did,name=name,location=location,values=values)
            @property
            def id(self):return self._id
            @property
            def name(self):return owner.record(self.id).name
            @property
            def parameters(self):
                record=owner.record(self.id);return {**owner.service.defaults(owner.definition(record.template_id)),**record.values}
            @property
            def location(self):return tuple(owner.record(self.id).location)
            @property
            def parts(self):
                ids=owner.record(self.id).members;byid={o.id:o for o in owner.bridge.objects};return tuple(byid[k] for k in ids if k in byid)
            def update(self,*,location=None,**values):owner.execute('assembly_update',instance=self.id,location=location,values=values);return self
            @property
            def definition_id(self):return owner.record(self.id).template_id
            def migrate(self,template,**values):
                key=getattr(template,'template_id',template)
                owner.execute('assembly_migrate',instance=self.id,template=key,values=values)
                return owner.instance(self.id)
            @classmethod
            def revise(cls,name,**changes):
                owner.execute('assembly_revise',template=did,name=name,changes=changes)
                return owner.template(name)
            @classmethod
            def compare_revision(cls,other):
                target=owner.definition(getattr(other,'template_id',other))
                old=owner.definition(did)
                before=old.model_dump(mode='json',exclude={'id','name','predecessor_id'})
                after=target.model_dump(mode='json',exclude={'id','name','predecessor_id'})
                return {k:{'before':v,'after':after[k]} for k,v in before.items() if v!=after[k]}
            @property
            def parameter_links(self):return {k:v.model_dump(mode='json') for k,v in owner.record(self.id).parameter_links.items()}
            def link_parameter(self,parameter,source,source_parameter,*,scale=1,offset=0):
                owner.execute('assembly_parameter_link',instance=self.id,parameter=parameter,link=dict(source_instance=source.id,source_parameter=source_parameter,scale=scale,offset=offset));return self
            def link_formula(self,parameter,expression,sources):
                refs={alias: (ref if isinstance(ref,dict) else dict(source_instance=ref[0].id,source_parameter=ref[1])) for alias,ref in sources.items()}
                owner.execute('assembly_parameter_link',instance=self.id,parameter=parameter,link=dict(expression=expression,sources=refs));return self
            def unlink_parameter(self,parameter):
                owner.execute('assembly_parameter_unlink',instance=self.id,parameter=parameter);return self
            def copy(self,*,name=None,location=None,**values):return owner.instance(owner.execute('assembly_copy',instance=self.id,name=name,location=location,values=values))
            def attach(self,child,*,offset=None):owner.execute('assembly_attach',instance=child.id,parent=self.id,offset=offset);return child
            @property
            def slider(self):
                joint=owner.record(self.id).slider
                return joint.model_dump(mode='json') if joint else None
            def constrain_slider(self,parent,*,axis=(0,0,1),minimum=0,maximum=20,travel=0,origin=None):
                owner.execute('assembly_slider_define',instance=self.id,parent=parent.id,axis=axis,minimum=minimum,maximum=maximum,travel=travel,origin=origin);return self
            def slide_to(self,travel):owner.execute('assembly_slider_set',instance=self.id,travel=travel);return self
            def sweep(self,steps=5,minimum_clearance=0):return TemplateService().sweep(owner.cad._project(),self.id,steps,minimum_clearance)
            @property
            def revolute(self):
                joint=owner.record(self.id).revolute
                return joint.model_dump(mode='json') if joint else None
            def constrain_revolute(self,parent,*,pivot=None,axis=(0,0,1),minimum=-180,maximum=180):
                owner.execute('assembly_revolute_define',instance=self.id,parent=parent.id,pivot=pivot,axis=axis,minimum=minimum,maximum=maximum);return self
            @property
            def anchors(self):
                record=owner.record(self.id);d=owner.definition(record.template_id)
                if record.revolute:raise ValueError('Punti di aggancio disponibili solo nei gruppi non ruotati')
                return {name:tuple(a+b for a,b in zip(record.location,point.resolve(record.values))) for name,point in d.anchors.items()}
            def mate_to(self,parent,*,own,target,offset=(0,0,0)):
                owner.execute('assembly_anchor_mate',instance=self.id,parent=parent.id,own=own,target=target,offset=offset);return self
            def mate_nest(self,parent,axis='x'):
                owner.execute('assembly_nest_mate',instance=self.id,parent=parent.id,axis=axis);return self
            def mate_rail(self,parent,axis='x'):
                owner.execute('assembly_module_mate',instance=self.id,parent=parent.id,mode='rail',axis=axis);return self
            def mate_key(self,parent,axis='x'):
                owner.execute('assembly_module_mate',instance=self.id,parent=parent.id,mode='key',axis=axis);return self
            def mate_vertical(self,parent,adapter,*,lower_index=0,upper_index=0):
                owner.execute('assembly_module_mate',instance=self.id,parent=parent.id,mode='vertical',axis='z',adapter=adapter,lower_index=lower_index,upper_index=upper_index);return self
            def release_mate(self):owner.execute('assembly_anchor_release',instance=self.id);return self
            @classmethod
            def define_anchor(cls,name,point):
                owner.execute('assembly_anchor_define',template=did,name=name,point=point);return cls
            def rotate_to(self,angle):owner.execute('assembly_revolute_set',instance=self.id,angle=angle);return self
            def release_revolute(self):owner.execute('assembly_revolute_release',instance=self.id);return self
            def couple_gear(self,driver,*,driver_teeth,driven_teeth,internal=False):
                owner.execute('assembly_gear_couple',instance=self.id,driver=driver.id,driver_teeth=driver_teeth,driven_teeth=driven_teeth,internal=internal);return self
            def uncouple_gear(self):owner.execute('assembly_gear_uncouple',instance=self.id);return self
            def release_slider(self):owner.execute('assembly_slider_release',instance=self.id);return self
            def unparent(self):owner.execute('assembly_attach',instance=self.id,parent=None);return self
            def detach(self):owner.execute('assembly_detach',instance=self.id)
            def delete(self):owner.execute('assembly_delete',instance=self.id)
            def __iter__(self):return iter(self.parts)
        Bound.template_id=did;Bound.__name__=d.name;Bound.__qualname__=d.name;Bound.defaults=self.service.defaults(d);self.classes[did]=Bound;return Bound
    def instance(self,key):
        i=self.record(key);cls=self.template(i.template_id);obj=object.__new__(cls);obj._id=i.id;return obj
    def define(self,parts,name,bindings=None,use_generator=True,formulas=None):
        self.execute('assembly_define',name=name,object_ids=[o.id if hasattr(o,'id') else o for o in parts],bindings=bindings,use_generator=use_generator,formulas=formulas or {});return self.template(name)
    def generator(self,name,kind,formulas=None,**recipe):self.execute('assembly_generator',name=name,recipe=dict(kind=kind,**recipe),formulas=formulas or {});return self.template(name)
    def composite(self,name,children,parameters=None,formulas=None):
        self.execute('assembly_composite',name=name,children=children,parameters=parameters or {},formulas=formulas or {});return self.template(name)
    def import_definition(self,definition):self.execute('assembly_import',definition=definition);return self.template(definition['id'])
