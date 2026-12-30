"""Shared definition/instance operations. No UI, HTTP, LLM or executable source."""
from copy import deepcopy
import keyword, math
from uuid import uuid5,NAMESPACE_URL
from ..domain.templates import (TemplateDefinition,DefineTemplate,InstantiateTemplate,ModifyInstance,CopyInstance,DetachInstance,ImportTemplate)
from ..domain.models import Project
from ..cad.model import validate
from ..cad.geometry import solid
from .history import ProjectFingerprint
from ..domain.formulas import FormulaEngine

class TemplateService:
    allowed_types={'box','sphere','cylinder','cone','extrusion','parametric'}
    reserved={'name','location','rotation','values','self','cls'}
    @classmethod
    def body(cls,obj):
        if obj['type'] not in cls.allowed_types or obj.get('cuts') or obj.get('reference_kind') or obj.get('split_recipe') or obj.get('coupling_pin'):
            raise ValueError('Serve un solido autonomo: integra i tagli nella timeline; riferimenti e sezioni dipendenti non sono supportati.')
        result={k:deepcopy(obj[k]) for k in ('type','params','rotation','scale','color','visible','cuts')}
        if obj['type']=='parametric':
            if any(f.get('kind') in ('face_hatch','face_coupling','face_cartridge') for f in obj['timeline']['features']):raise ValueError('Lavorazione collegata: rimuovi il giunto o usa un generatore standalone per una classe portabile')
            result['timeline']=deepcopy(obj['timeline'])
        return result
    @staticmethod
    def paths(body):
        out={}
        def add(key,path,value):
            if isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value):out[key]=path
        if body['type']=='parametric':
            t=body['timeline'];add('height','timeline.height',t['height'])
            for k,v in t['profile'].items():add(k,'timeline.profile.'+k,v)
            for i,f in enumerate(t['features'],1):
                for k,v in f.items():add(f'feature_{i}_{k}',f'timeline.features.{f["id"]}.{k}',v)
        else:
            for k,v in body['params'].items():add(k,'params.'+k,v)
        return out
    @staticmethod
    def slot(body,path):
        bits=path.split('.')
        if len(bits)==2 and bits[0]=='params':parent=body['params'];key=bits[1]
        elif bits==['timeline','height']:parent=body['timeline'];key='height'
        elif len(bits)==3 and bits[:2]==['timeline','profile']:parent=body['timeline']['profile'];key=bits[2]
        elif len(bits)==4 and bits[:2]==['timeline','features']:
            parent=next((f for f in body['timeline']['features'] if f['id']==bits[2]),None);key=bits[3]
            if parent is None:raise ValueError('Lavorazione collegata non più presente: scollega la definizione o ripristina la lavorazione.')
        else:raise ValueError('Percorso parametro non supportato: '+path)
        v=parent.get(key)
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):raise ValueError('Parametro numerico non valido: '+path)
        return parent,key
    @classmethod
    def values(cls,definition,body):
        result={}
        for name,paths in definition.bindings.items():
            numbers=[]
            for path in paths:
                p,k=cls.slot(body,path);numbers.append(p[k])
            if any(not math.isclose(n,numbers[0],abs_tol=1e-9) for n in numbers):raise ValueError(f'Parametro condiviso {name} divergente; modifica tutte le quote collegate o scollega la classe.')
            result[name]=numbers[0]
        return result
    @classmethod
    def patch(cls,definition,body,values):
        if set(values)-set(definition.bindings):raise ValueError('Parametri sconosciuti: '+', '.join(sorted(set(values)-set(definition.bindings))))
        result=deepcopy(body)
        if definition.formulas:values=FormulaEngine.resolve(cls.values(definition,body),definition.formulas,values)
        for name,value in values.items():
            if isinstance(value,bool) or not math.isfinite(value):raise ValueError('Quota non valida')
            for path in definition.bindings[name]:
                p,k=cls.slot(result,path);p[k]=value
        cls.values(definition,result)
        return result
    @classmethod
    def check_definition(cls,d):
        if keyword.iskeyword(d.name):raise ValueError('Nome classe Python riservato')
        if any(keyword.iskeyword(n) or n in cls.reserved for n in d.bindings):raise ValueError('Nome parametro Python riservato')
        obj={**deepcopy(d.body),'id':'template-check','name':d.name,'position':[0,0,0]}
        validate([obj]);canonical=cls.body(obj)
        if canonical!=d.body:raise ValueError('Definizione non canonica')
        allowed=set(cls.paths(canonical).values())
        if not {p for paths in d.bindings.values() for p in paths}<=allowed:raise ValueError('Binding non supportato')
        cls.values(d,canonical);cls.check_geometry(obj)
        if d.formulas:cls.check_geometry({**obj,**cls.patch(d,canonical,{})})
        return d
    @staticmethod
    def check_geometry(o):
        validate([o]);shape=solid(o,{o['id']:o},{})
        if not shape.isValid() or not shape.Solids() or shape.Volume()<=0:raise ValueError('La ricetta non genera un solido valido')
    @staticmethod
    def find(project,key):
        d=next((d for d in project.cad_templates if d.id==key or d.name==key),None)
        if d is None:raise ValueError('Classe non trovata: '+key)
        return d
    def sweep(self,project,instance,steps=5,minimum_clearance=0):
        from .motion import MotionService
        return MotionService().sweep(project,instance,steps,minimum_clearance)

    def clearance(self,project,minimum_clearance=0.25,focus=None):
        from .interference import InterferenceService
        ids={o['id'] for o in project.cad_objects}
        if focus is not None and not set(focus)<=ids:raise ValueError('ID corpo sconosciuto')
        return InterferenceService().check(project.cad_objects,focus,minimum_clearance)

    def execute_report(self,project,command):
        from .interference import InterferenceService
        candidate,selected=self.execute(project,command)
        checker=InterferenceService()
        changed=checker.changed(project.cad_objects,candidate.cad_objects)
        return candidate,selected,checker.check(candidate.cad_objects,changed) if changed else None

    def execute(self,project,command):
        if command.kind.startswith("assembly_"):
            from .assembly_classes import AssemblyClassService
            return AssemblyClassService().execute(project,command)
        # Same input -> same IDs for preview, approved LLM patch and direct call.
        seed=ProjectFingerprint.state(project)+ProjectFingerprint.encode(command.model_dump(mode='json'))
        stable=lambda tag:str(uuid5(NAMESPACE_URL,'forma-template:'+seed+':'+tag))
        data=project.model_dump(mode='json');rows=data['cad_objects'];defs=data['cad_templates'];selected=''
        def get(id):
            obj=next((o for o in rows if o['id']==id),None)
            if obj is None:raise ValueError('Oggetto non trovato: '+id)
            return obj
        def unique_name(base):
            used={o['name'] for o in rows};candidate=base;n=1
            while candidate in used:candidate=f'{base}.{n:03d}';n+=1
            return candidate
        def register(d):
            self.check_definition(d)
            if any(x['name']==d.name or x['id']==d.id for x in defs) or any(x['name']==d.name for x in data['cad_assembly_templates']):raise ValueError('Nome o ID classe già esistente')
            defs.append(d.model_dump(mode='json'))
        if isinstance(command,DefineTemplate):
            obj=get(command.object_id);body=self.body(obj);bindings=command.bindings
            if bindings is None:bindings={k:[v] for k,v in self.paths(body).items()}
            d=TemplateDefinition(id=stable('definition'),name=command.name,body=body,bindings=bindings,formulas=command.formulas);register(d)
            # A generated member can be saved as an autonomous geometry snapshot.
            # Keep its original generator ownership; newly instantiated copies are independent.
            if not d.formulas and not (obj.get('mechanical_group') or obj.get('generated_group') or obj.get('assembly_instance_id')):obj['template_id']=d.id
            selected=obj['id']
        elif isinstance(command,ImportTemplate):register(command.definition)
        elif isinstance(command,InstantiateTemplate):
            d=self.check_definition(self.find(project,command.template));body=self.patch(d,d.body,command.values)
            obj={**body,'id':stable('instance'),'name':command.name or unique_name(d.name),'position':list(command.location),'template_id':d.id}
            if command.rotation is not None:obj['rotation']=list(command.rotation)
            self.check_geometry(obj);rows.append(obj);selected=obj['id']
        elif isinstance(command,(ModifyInstance,CopyInstance)):
            old=get(command.object_id);d=self.find(project,old.get('template_id',''));body=self.patch(d,self.body(old),command.values)
            obj={**deepcopy(old),**body}
            if isinstance(command,CopyInstance):
                obj.update(id=stable('copy'),name=command.name or unique_name(old['name']+' copia'))
                if command.location is not None:obj['position']=list(command.location)
                self.check_geometry(obj);rows.append(obj)
            else:
                self.check_geometry(obj);rows[rows.index(old)]=obj
            selected=obj['id']
        elif isinstance(command,DetachInstance):
            obj=get(command.object_id);obj.pop('template_id',None);selected=obj['id']
        else:raise ValueError('Comando classe non supportato')
        validate(rows)
        return Project.model_validate(data),selected
