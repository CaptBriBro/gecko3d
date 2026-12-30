from ..domain.fastener_kits import GasketFlangeSettings, PortPlugSettings, RetainingFrameSettings
from ..cad.fastener_kits import generate as fastener_kit_generate
from ..domain.accessories import VentGrilleSettings, TubeHolderSettings, SensorBezelSettings
from ..cad.accessories import generate as accessory_generate
from ..domain.xyz_ports import TubeAdapterSettings
from ..cad.xyz_ports import generate as adapter_generate
from ..domain.door_cartridge import DoorCartridgeSettings
from ..cad.door_cartridge import generate as door_generate
from ..domain.nest_connector import NestConnectorSettings, JointKeySettings
from ..cad.nest_connector import generate as key_generate
"""One engine for portable multipart definitions, regeneration and rigid translation trees."""
from ..domain.outworld import OutworldSettings
from ..cad.outworld import generate as outworld_generate
from ..domain.tower_nest import TowerNestSettings
from ..cad.tower_nest import generate as tower_generate
from copy import deepcopy
from collections import Counter
from hashlib import sha256
from uuid import uuid5,NAMESPACE_URL
import keyword, math
from pydantic import TypeAdapter
from ..domain.assembly_classes import *
from ..domain.mechanical import GearSettings,DriveSettings,IrisSettings,MotorMountSettings,BoxClosureSettings
from ..domain.access import HatchSettings,PortalSettings
from ..domain.nest import NestSettings
from ..cad.nest import NestKernel
from ..cad.access import AccessKernel
from ..domain.models import Project
from ..cad.model import validate
from ..cad.geometry import solid
from ..cad.mechanisms import MechanismKernel
from ..cad.closures import ClosureKernel
from .history import ProjectFingerprint
from ..domain.formulas import FormulaEngine
from ..domain.rigid import rotate_pose, unit

from ..cad.drives import DriveKernel

class AssemblyClassService:
    generators={'gasket_flange':(GasketFlangeSettings,lambda s:fastener_kit_generate(s)[0]),'port_plug':(PortPlugSettings,lambda s:fastener_kit_generate(s)[0]),'retaining_frame':(RetainingFrameSettings,lambda s:fastener_kit_generate(s)[0]),'vent_grille':(VentGrilleSettings,lambda s:accessory_generate(s)[0]),'test_tube_holder':(TubeHolderSettings,lambda s:accessory_generate(s)[0]),'sensor_bezel':(SensorBezelSettings,lambda s:accessory_generate(s)[0]),'modular_outworld':(OutworldSettings,lambda s:outworld_generate(s)[0]),'tube_adapter':(TubeAdapterSettings,lambda s:adapter_generate(s)[0]),'door_cartridge':(DoorCartridgeSettings,lambda s:door_generate(s)[0]),'joint_key':(JointKeySettings,lambda s:key_generate(s)[0]),'nest_connector':(NestConnectorSettings,lambda s:key_generate(s)[0]),'tower_nest':(TowerNestSettings,lambda s:tower_generate(s)[0]),'modular_nest':(NestSettings,lambda s:NestKernel.generate(s)[0]),'drive':(DriveSettings,DriveKernel.generate),'sliding_hatch':(HatchSettings,lambda s:AccessKernel.hatch(s)[0]),'box_portal':(PortalSettings,lambda s:AccessKernel.portal(s)[0]),'iris':(IrisSettings,MechanismKernel.iris),'gear':(GearSettings,MechanismKernel.gear),'motor_mount':(MotorMountSettings,MechanismKernel.mount),'box_closure':(BoxClosureSettings,lambda s:ClosureKernel.generate(s)[0])}
    @staticmethod
    def find(items,key):
        matches=[i for i in items if i.id==key or i.name==key]
        if len(matches)!=1:raise ValueError('Classe/istanza non trovata o ambigua: '+key)
        return matches[0]
    @staticmethod
    def hash(rows):return sha256(ProjectFingerprint.encode(rows).encode()).hexdigest()
    @staticmethod
    def plus(a,b):return [x+y for x,y in zip(a,b)]
    @staticmethod
    def minus(a,b):return [x-y for x,y in zip(a,b)]
    @classmethod
    def recipe(cls,recipe):
        kind=recipe.get('kind')
        if kind not in cls.generators or recipe.get('replace_group'):raise ValueError('Generatore autonomo non supportato')
        model,_=cls.generators[kind];return model.model_validate(recipe).model_dump(mode='json',exclude={'replace_group'})
    @classmethod
    def slot(cls,rows,path):
        from .templates import TemplateService
        parts=path.split('.',2)
        if len(parts)!=3 or parts[0]!='members':raise ValueError('Binding: members.m1.timeline.height')
        row=next((o for o in rows if o['id']==parts[1]),None)
        if row is None:raise ValueError('Parte binding inesistente')
        return TemplateService.slot(row,parts[2])
    @classmethod
    def raw_defaults(cls,d):
        if d.source=='composite':return dict(d.parameters)
        if d.source=='generator':return {k:v for k,v in cls.recipe(d.recipe).items() if k not in ('kind',)}
        values={}
        for name,paths in d.bindings.items():
            nums=[]
            for path in paths:
                parent,k=cls.slot(d.members,path);nums.append(parent[k])
            if any(not math.isclose(n,nums[0],abs_tol=1e-9) for n in nums):raise ValueError('Quote condivise divergenti: '+name)
            values[name]=nums[0]
        return values
    @classmethod
    def defaults(cls,d):return FormulaEngine.resolve(cls.raw_defaults(d),d.formulas)
    @classmethod
    def canonical(cls,rows):
        from .templates import TemplateService
        origin=rows[0]['position'];ids={o['id']:f'm{i+1}' for i,o in enumerate(rows)};out=[]
        if len(ids)!=len(rows):raise ValueError('Parti duplicate')
        cids={}
        for o in rows:
            for f in o.get('timeline',{}).get('features',[]):
                if f['kind']=='face_coupling':
                    if f.get('angle',0) or f.get('separation',0):raise ValueError('Salva le giunzioni in posa chiusa')
                    cids.setdefault(f['coupling_id'],f'c{len(cids)+1}')
        for o in rows:
            if o['type'] not in TemplateService.allowed_types or o.get('reference_kind') or o.get('split_recipe'):raise ValueError('Sono ammessi solo solidi autonomi o tagli interni al gruppo')
            if not set(o['cuts'])<=ids.keys():raise ValueError('Includi tutti gli utensili booleani nel gruppo')
            row={k:deepcopy(o[k]) for k in ('type','params','rotation','scale','color','visible','cuts','name')}
            if o['type']=='parametric':
                row['timeline']=deepcopy(o['timeline'])
                for f in row['timeline']['features']:
                    if f['kind']=='face_coupling':f['coupling_id']=cids[f['coupling_id']]
            if o.get('coupling_pin'):
                if o['coupling_pin'] not in cids:raise ValueError('Includi la cerniera del perno selezionato')
                row['coupling_pin']=cids[o['coupling_pin']]
            row.update(id=ids[o['id']],position=cls.minus(o['position'],origin),cuts=[ids[i] for i in o['cuts']]);out.append(row)
        return out
    @staticmethod
    def binding_paths(o):
        from .templates import TemplateService
        if o.get('coupling_pin'):return {}
        common={'clearance','backing'}
        relevant={
            'peg':{'diameter','depth'},'tongue':{'width','length','depth'},
            'trapezoid':{'width','length','depth','taper'},'magnet':{'diameter','depth'},
            'screw':{'diameter','depth','wall_b'},'portal':{'width','length','depth','collar','wall_a','wall_b'},
            'dovetail':{'width','length','depth','taper'},'snap':{'width','length','depth','collar'},
            'gasket':{'width','length','depth','collar'},'hinge':{'width','length','diameter','collar'},
        }
        fs={f['id']:f for f in o.get('timeline',{}).get('features',[]) if f['kind']=='face_coupling'}
        out={}
        for k,p in TemplateService.paths(o).items():
            bits=p.split('.');f=fs.get(bits[2]) if len(bits)==4 else None
            if not f or bits[3] in common|relevant[f['style']]:out[k]=p
        return out

    @classmethod
    def auto_bindings(cls,rows):
        out={}
        for o in rows:
            fs={f['id']:f for f in o.get('timeline',{}).get('features',[]) if f['kind']=='face_coupling'}
            for k,p in cls.binding_paths(o).items():
                bits=p.split('.');f=fs.get(bits[2]) if len(bits)==4 else None
                name=f'joint_{f["coupling_id"]}_{bits[3]}' if f else f'{o["id"]}_{k}'
                out.setdefault(name,[]).append(f'members.{o["id"]}.{p}')
        return dict(list(out.items())[:100])

    @staticmethod
    def align_couplings(rows,solve=False):
        from .face_coupling import FaceCouplingService,linked_pairs,connected
        pairs=linked_pairs(rows);pending=set(pairs)
        if solve:
            for o in rows:
                cid=o.get('coupling_pin')
                if cid:
                    f=pairs[cid]['a'][1];o['params']={'radius':f['diameter']/2,'height':f['width']+2}
        validate(rows)
        while pending:
            cid=min(pending);root=pairs[cid]['a'][0]['id'];group,ids=connected(pairs,{root});pending-=group.keys()
            if solve:FaceCouplingService.solve_closed(group,root)
            FaceCouplingService.check_closed(rows,group,ids)

    @classmethod
    def geometry(cls,rows):
        validate(rows);byid={o['id']:o for o in rows};cache={}
        for o in rows:
            if not set(o['cuts'])<=byid.keys():raise ValueError('Riferimento esterno nel gruppo')
            s=solid(o,byid,cache)
            if not s.isValid() or not s.Solids() or s.Volume()<=1e-8:raise ValueError('Solido non valido: '+o['name'])
    @classmethod
    def validate_definition(cls,d,definitions=None):
        from .templates import TemplateService
        if keyword.iskeyword(d.name) or any(keyword.iskeyword(n) or n in TemplateService.reserved for n in cls.defaults(d)):raise ValueError('Nome Python riservato')
        if d.source=='snapshot':
            if cls.canonical(d.members)!=d.members:raise ValueError('Snapshot non canonico')
            allowed={f'members.{o["id"]}.{p}' for o in d.members for p in cls.binding_paths(o).values()}
            if not {p for v in d.bindings.values() for p in v}<=allowed:raise ValueError('Binding non supportato')
            cls.geometry(d.members)
            cls.align_couplings(deepcopy(d.members))
        elif d.source=='generator':cls.geometry(cls.generators[d.recipe['kind']][1](cls.generators[d.recipe['kind']][0].model_validate(cls.recipe(d.recipe))))
        for anchor in d.anchors.values():anchor.resolve(cls.defaults(d))
        if d.formulas or d.source=='composite':cls.build(d,{},"formula-check",d.name,(0,0,0),definitions)
        return d
    @classmethod
    def build(cls,d,values,instance_id,name,location,definitions=None):
        defaults=cls.defaults(d)
        if set(values)-defaults.keys():raise ValueError('Parametro sconosciuto: '+str(set(values)-defaults.keys()))
        values=FormulaEngine.resolve(defaults,d.formulas,values)
        if d.source=='composite':
            if definitions is None:raise ValueError('Composizione richiede le definizioni del progetto')
            if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>1e9 for v in values.values()):raise ValueError('Parametro composito non numerico o fuori limite')
            for anchor in d.anchors.values():anchor.resolve(values)
            rows=[]
            for child in d.children:
                sub=definitions[child.template_id]
                overrides=dict(child.values)
                for key,expr in child.expressions.items():
                    # Evaluate in the parent's public namespace, without executing Python.
                    result_key='composite_result'
                    while result_key in values:result_key+='x'
                    overrides[key]=FormulaEngine.resolve({**values,result_key:0},{result_key:expr})[result_key]
                    raw=cls.raw_defaults(sub).get(key)
                    if type(raw) is int and float(overrides[key]).is_integer():overrides[key]=int(overrides[key])
                child_id=str(uuid5(NAMESPACE_URL,'forma-composite:'+instance_id+':'+child.id))
                parts,_=cls.build(sub,overrides,child_id,name+' / '+child.id,cls.plus(location,child.location.resolve(values)),definitions)
                for part in parts:part['assembly_instance_id']=instance_id
                rows.extend(parts)
                if len(rows)>100:raise ValueError('Massimo 100 parti per composizione')
            cls.geometry(rows)
            return rows,values
        if d.source=='generator':
            for k in d.formulas:
                if isinstance(cls.raw_defaults(d)[k],int) and float(values[k]).is_integer():values[k]=int(values[k])
            recipe=cls.recipe({**d.recipe,**values});values={k:v for k,v in recipe.items() if k not in ('kind',)}
            model,kernel=cls.generators[recipe['kind']];rows=kernel(model.model_validate(recipe))
        else:
            rows=deepcopy(d.members)
            for k,value in values.items():
                if type(value) not in (int,float) or not math.isfinite(value):raise ValueError('Quota numerica non valida: '+k)
                for path in d.bindings[k]:p,key=cls.slot(rows,path);p[key]=value
        if d.source=='snapshot':cls.align_couplings(rows,solve=True)
        for anchor in d.anchors.values():anchor.resolve(values)
        stable=lambda key:str(uuid5(NAMESPACE_URL,'forma-assembly:'+instance_id+':'+key))
        counts=Counter();ids={}
        for i,o in enumerate(rows):
            role=o.get('mechanical_role',f'member{i}');counts[role]+=1;ids[o['id']]=stable(f'{role}:{counts[role]}')
        linked_feature_ids={(o['id'],f['id']):stable(ids[o['id']]+':feature:'+str(j)) for o in rows for j,f in enumerate(o.get('timeline',{}).get('features',[]))}
        from ..cad.recipe_cartridge import remap_face_parts
        remap_face_parts(rows,ids,linked_feature_ids)
        for o in rows:
            o['id']=ids[o['id']];o['cuts']=[ids[c] for c in o['cuts']];o['position']=cls.plus(o['position'],location) if o['type']!='face_part' else [0,0,0];o['name']=name+' / '+o['name'];o['assembly_instance_id']=instance_id
            # Do not let legacy generator or enclosure commands overwrite this group.
            for k in ('mechanical_group','mechanical_recipe','generated_group','generated_role','template_id'):o.pop(k,None)
            if 'assembly_pose' in o:o['assembly_pose']['position']=cls.plus(o['assembly_pose']['position'],location)
            if o.get('coupling_pin'):o['coupling_pin']=stable('coupling:'+o['coupling_pin'])
            features=o.get('timeline',{}).get('features',[])
            feature_ids={f['id']:stable(o['id']+':feature:'+str(j)) for j,f in enumerate(features)}
            for f in features:
                if f['kind']=='feature_pattern':f['source_id']=feature_ids[f['source_id']]
                if f['kind']=='face_coupling':f['coupling_id']=stable('coupling:'+f['coupling_id'])
                # Snapshot bindings refer to original feature IDs, preserved in the definition only.
                f['id']=feature_ids[f['id']]
        cls.geometry(rows)
        return rows,values
    def execute(self,project,command):
        from .templates import TemplateService
        data=project.model_dump(mode='json');rows=data['cad_objects'];defs=data['cad_assembly_templates'];instances=data['cad_assembly_instances'];selected=''
        seed=ProjectFingerprint.state(project)+ProjectFingerprint.encode(command.model_dump(mode='json'))
        stable=lambda tag:str(uuid5(NAMESPACE_URL,'forma-assembly-command:'+seed+':'+tag))
        def definition(key):return self.find([AssemblyDefinition.model_validate(d) for d in defs],key)
        def inst(key):return self.find([AssemblyInstance.model_validate(i) for i in instances],key)
        def registry():return {x['id']:AssemblyDefinition.model_validate(x) for x in defs}
        def register(d):
            if any(x['id']==d.id or x['name']==d.name for x in defs) or any(x['name']==d.name for x in data['cad_templates']):raise ValueError('Nome o ID classe già esistente')
            candidates={**registry(),d.id:d};validate_revision_graph(candidates);validate_composite_graph(candidates)
            self.validate_definition(d,candidates)
            defs.append(d.model_dump(mode='json'))
        def members(i,clean=True):
            byid={o['id']:o for o in rows};group=[byid[k] for k in i.members if k in byid]
            if len(group)!=len(i.members) or any(o.get('assembly_instance_id')!=i.id for o in group):raise ValueError('Gruppo incompleto: scollega la classe prima di continuare')
            if clean and self.hash(group)!=i.fingerprint:raise ValueError('Parti modificate direttamente: scollega la classe o ripristina le modifiche prima di rigenerare')
            return group
        def no_external(i):
            ids=set(i.members)
            if any(o['id'] not in ids and (ids.intersection(o.get('cuts',[])) or o.get('split_recipe',{}).get('source_id') in ids) for o in rows):raise ValueError('Dipendenze esterne al gruppo: rimuovile prima della modifica')
        def save(i,parts):
            i.members=[o['id'] for o in parts];i.fingerprint=self.hash(parts)
            instances[:]=[x for x in instances if x['id']!=i.id]+[i.model_dump(mode='json')]
        def check_parent(i,parent):
            if parent and parent.revolute:raise ValueError('I giunti rotazionali devono essere terminali')
            cursor=parent
            while cursor:
                if cursor.id==i.id:raise ValueError('Ciclo di assemblaggio')
                cursor=inst(cursor.parent) if cursor.parent else None
        def unique(name):
            used={i['name'] for i in instances};base=name;j=1
            while name in used:name=f'{base}.{j:03d}';j+=1
            return name
        def new(d,values,name,loc):
            iid=stable('instance');name=name or unique(d.name)
            if any(i['name']==name for i in instances):raise ValueError('Nome istanza già usato')
            parts,values=self.build(d,values,iid,name,loc,registry());rows.extend(parts)
            i=AssemblyInstance(id=iid,template_id=d.id,name=name,values=values,location=loc,members=[o['id'] for o in parts],fingerprint=self.hash(parts));save(i,parts);return parts[0]['id']
        def move(i,delta):
            no_external(i);parts=members(i);i.location=tuple(self.plus(i.location,delta))
            for o in parts:
                if o['type']=='face_part':continue
                o['position']=self.plus(o['position'],delta)
                if 'assembly_pose' in o:o['assembly_pose']['position']=self.plus(o['assembly_pose']['position'],delta)
            save(i,parts)
            for child in list(instances):
                if child.get('parent')==i.id:move(inst(child['id']),delta)
        def rebuild(i,updates,loc):
            members(i);no_external(i);d=definition(i.template_id)
            zero=self.plus(inst(i.parent).location,i.revolute.origin) if i.revolute else loc
            parts,values=self.build(d,{**{k:v for k,v in i.values.items() if k not in d.formulas},**updates},i.id,i.name,zero,registry())
            if i.revolute:rotate_rows(parts,self.plus(inst(i.parent).location,i.revolute.pivot),i.revolute.angle,i.revolute.axis)
            delta=self.minus(loc,i.location)
            rows[:]=[o for o in rows if o['id'] not in i.members]+parts
            i.values=values;i.location=loc;save(i,parts)
            if any(abs(x)>1e-8 for x in delta):
                for child in list(instances):
                    if child.get('parent')==i.id:move(inst(child['id']),delta)
        def propagate_parameters(pending=None):
            pending=pending or {}
            byid={x['id']:AssemblyInstance.model_validate(x) for x in instances}
            definitions={x['id']:AssemblyDefinition.model_validate(x) for x in defs}
            for key in parameter_order(byid,definitions):
                i=inst(key);updates=dict(pending.get(key,{}))
                for target,link in i.parameter_links.items():
                    sources={ref.source_instance:inst(ref.source_instance) for ref in binding_sources(link)}
                    value=binding_value(link,sources)
                    if not math.isclose(i.values[target],value,rel_tol=0,abs_tol=1e-8):
                        for source in sources.values():members(source)
                        updates[target]=value
                if updates:rebuild(i,updates,i.location)
        def guard_parameter_links(i):
            if i.parameter_links or any(ref.source_instance==i.id for x in instances for link in AssemblyInstance.model_validate(x).parameter_links.values() for ref in binding_sources(link)):
                raise ValueError('Rimuovi prima i collegamenti parametrici entranti e uscenti')
        def linked(i):
            return i.gear_coupling or any((x.get('gear_coupling') or {}).get('driver')==i.id for x in instances)
        def guard_joint(i):
            if linked(i):raise ValueError('Scollega prima la trasmissione')
        def rotate_rows(parts,pivot,angle,axis):
            for o in parts:
                if o['type']=='face_part':continue
                rotate_pose(o,pivot,axis,math.radians(angle))
                if 'assembly_pose' in o:rotate_pose(o['assembly_pose'],pivot,axis,math.radians(angle))
        def anchor(i,name):
            d=definition(i.template_id)
            if name not in d.anchors:raise ValueError('Punto di aggancio inesistente: '+name)
            return d.anchors[name].resolve(i.values)
        def reconcile_mates():
            # Parents before children; direct edits of members cannot silently break a mate.
            done=set();active=set()
            from ..domain.nest import assembly_nest_settings,nominal_mating_offset
            original={x.id:x for x in project.cad_assembly_instances}
            olddefs={x.id:x for x in project.cad_assembly_templates}
            network=set();occupied=set();changed=False
            declared=[x for x in instances if isinstance(AssemblyInstance.model_validate(x).mate,NETWORK_MATES)]
            if len({k for x in declared for k in (x['id'],x['parent'])})>12:raise ValueError('Rete moduli: massimo 12 istanze collegate nel progetto')
            def visit(key):
                nonlocal changed
                if key in done:return
                if key in active:raise ValueError('Ciclo di assemblaggio')
                active.add(key);i=inst(key)
                if i.parent:visit(i.parent)
                i=inst(key)
                if i.mate:
                    p=inst(i.parent);members(p);members(i)
                    if isinstance(i.mate,NETWORK_MATES):
                        if p.parent and not isinstance(p.mate,NETWORK_MATES):raise ValueError('Rete moduli: genitore con altro vincolo')
                        ports=module_ports(p.id,i.id,i.mate)
                        if any(port in occupied for port in ports):raise ValueError('Attacco modulo già occupato')
                        occupied.update(ports);network.update((p.id,i.id))
                        previous=original.get(i.id);pp=original.get(p.id)
                        dirty=not previous or not pp or previous.parent!=p.id or previous.mate!=i.mate or previous.template_id!=i.template_id or pp.template_id!=p.template_id or previous.values!=i.values or pp.values!=p.values or olddefs.get(i.template_id)!=definition(i.template_id) or olddefs.get(p.template_id)!=definition(p.template_id)
                        if isinstance(i.mate,NestMate):
                            a=assembly_nest_settings(definition(p.template_id),p);b=assembly_nest_settings(definition(i.template_id),i)
                            if dirty:off=NestKernel.mating_offset(a,b,i.mate.axis);changed=True
                            else:off=nominal_mating_offset(a,b,i.mate.axis)
                        else:
                            a=module_recipe(definition(p.template_id),p);b=module_recipe(definition(i.template_id),i)
                            sig=module_signature(a,b,i.mate)
                            aid=module_adapter_id(i.id)
                            dirty=dirty or sig!=i.mate.signature or (i.mate.mode=='vertical' and aid not in i.members) or (i.mate.mode=='key' and (not i.mate.key_parts or not set(i.mate.key_parts)<=set(i.members)))
                            if dirty:
                                if i.mate.mode=='rail':
                                    from ..cad.rail_joints import side_connection_plan
                                    plan=side_connection_plan(a,b,i.mate.axis)
                                elif i.mate.mode=='key':
                                    from ..cad.nest_connector import plan as key_plan
                                    if a['kind']!='modular_nest' or b['kind']!='modular_nest':raise ValueError('Chiavi persistenti: richiesti due formicai modulari')
                                    plan=key_plan(NestSettings.model_validate(a),NestSettings.model_validate(b),i.mate.axis)
                                else:
                                    from ..cad.xyz_ports import plan as vertical_plan
                                    if a['kind']=='tower_nest' and a.get('top_plug',True):raise ValueError('Rimuovi il tappo superiore nella ricetta della torre')
                                    plan=vertical_plan(a,b,i.mate.adapter,i.mate.lower_index,i.mate.upper_index)
                                    if plan['excluded_lower_roles']:raise ValueError('Rimuovi prima il tappo superiore')
                                off=plan['offset'];i.mate.offset=tuple(off);i.mate.signature=sig
                                if i.mate.mode=='vertical':i.mate.adapter_offset=tuple(plan['adapter_position'])
                                save(i,members(i));changed=True
                            else:off=i.mate.offset
                        loc=self.plus(p.location,off)
                        if previous and tuple(previous.location)!=tuple(loc):changed=True
                    else:
                        loc=self.minus(self.plus(self.plus(p.location,anchor(p,i.mate.target)),i.mate.offset),anchor(i,i.mate.own))
                    delta=self.minus(loc,i.location)
                    if any(abs(x)>1e-8 for x in delta):move(i,delta)
                    i=inst(key)
                    if isinstance(i.mate,ModuleMate) and i.mate.mode=='vertical' and dirty:
                        # Recreate the sleeve at its seating plane; ID is stable across regeneration.
                        no_external(i);parts=members(i);aid=module_adapter_id(i.id)
                        parts=[o for o in parts if o['id']!=aid]
                        rows[:]=[o for o in rows if o['id']!=aid]
                        recipe=TubeAdapterSettings.model_validate(i.mate.adapter)
                        adapter=adapter_generate(recipe)[0][0]
                        pos=self.plus(p.location,i.mate.adapter_offset)
                        adapter.update(id=aid,position=pos,assembly_instance_id=i.id,name=i.name+' / Raccordo persistente')
                        adapter['assembly_pose']['position']=pos
                        for j,f in enumerate(adapter['timeline']['features']):f['id']=str(uuid5(NAMESPACE_URL,aid+':feature:'+str(j)))
                        rows.append(adapter);save(i,parts+[adapter])
                    if isinstance(i.mate,ModuleMate) and i.mate.mode=='key' and dirty:
                        no_external(i);parts=members(i);old_ids=set(i.mate.key_parts)
                        parts=[o for o in parts if o['id'] not in old_ids]
                        rows[:]=[o for o in rows if o['id'] not in old_ids]
                        poses={};generated=[]
                        for index,key_spec in enumerate(plan['keys']):
                            key_rows=key_generate(NestConnectorSettings.model_validate(key_spec['settings']))[0]
                            for part in key_rows:
                                kid=module_key_id(i.id,index,part['mechanical_role'])
                                rotate_pose(part,(0,0,0),(0,0,1),key_spec['rotation'][2])
                                rel=self.plus(part['position'],key_spec['position']);rot=tuple(part['rotation'])
                                poses[kid]=(tuple(rel),rot);pos=self.plus(rel,p.location)
                                part.update(id=kid,position=pos,assembly_instance_id=i.id,name=i.name+' / '+part['name'])
                                part['assembly_pose']={'position':pos,'rotation':list(rot)}
                                for j,f in enumerate(part['timeline']['features']):f['id']=str(uuid5(NAMESPACE_URL,kid+':feature:'+str(j)))
                                generated.append(part)
                        i.mate.key_parts=poses;rows.extend(generated);save(i,parts+generated)
                active.remove(key);done.add(key)
            for x in list(instances):visit(x['id'])
            if len(network)>12:raise ValueError('Rete moduli: massimo 12 istanze collegate nel progetto')
            if changed:
                # Verify all participating modules at their final poses, not only neighbours.
                # Independent CAD and swept paths of other branches are outside this check.
                byid={o['id']:o for o in rows};cache={}
                shapes={key:[solid(o,byid,cache) for o in members(inst(key))] for key in sorted(network)}
                from itertools import combinations
                for a,b in combinations(shapes,2):
                    for u in shapes[a]:
                        for v in shapes[b]:
                            x,y=u.BoundingBox(),v.BoundingBox()
                            if any(getattr(x,k+'max')<=getattr(y,k+'min')+1e-7 or getattr(y,k+'max')<=getattr(x,k+'min')+1e-7 for k in ('x','y','z')):continue
                            AccessKernel.free(u,v,'rete moduli in posa nominale')
        def set_angle(i,angle):
            no_external(i);parts=members(i);j=i.revolute
            if not j:raise ValueError('Giunto rotazionale non definito')
            next_joint=RevoluteConstraint.model_validate({**j.model_dump(),'angle':angle})
            parent=inst(i.parent);d=definition(i.template_id)
            # Rebuild from the zero pose to avoid accumulating floating-point drift.
            zero=self.plus(parent.location,j.origin);pivot=self.plus(parent.location,j.pivot)
            parts,values=self.build(d,{k:v for k,v in i.values.items() if k not in d.formulas},i.id,i.name,zero,registry())
            rotate_rows(parts,pivot,angle,j.axis)
            rows[:]=[o for o in rows if o['id'] not in i.members]+parts
            i.revolute=next_joint;i.location=next_joint.position(parent.location);i.values=values;save(i,parts)
        def refresh_electronic_snapshots():
            nonlocal selected
            from ..domain.electronic_parameters import capture
            for raw in list(instances):
                i=inst(raw['id']);changed=False
                for target,link in list(i.parameter_links.items()):
                    if not isinstance(link,FormulaLink):continue
                    sources={alias:capture(project,ref) if isinstance(ref,ElectronicFormulaSource) else ref for alias,ref in link.sources.items()}
                    if sources!=link.sources:
                        members(i);no_external(i)
                        i.parameter_links[target]=link.model_copy(update={'sources':sources});changed=True
                if changed:
                    save(i,members(i));selected=i.members[0]
        if isinstance(command,DefineAssembly):
            byid={o['id']:o for o in rows};chosen=[byid[k] for k in command.object_ids if k in byid]
            if len(chosen)!=len(command.object_ids) or len(set(command.object_ids))!=len(chosen):raise ValueError('Selezione parti non valida')
            group=chosen[0].get('mechanical_group');recipe=chosen[0].get('mechanical_recipe')
            if command.use_generator and group and recipe and recipe.get('kind') in self.generators and set(command.object_ids)=={o['id'] for o in rows if o.get('mechanical_group')==group}:
                if command.bindings is not None:raise ValueError('Il generatore espone già i parametri della ricetta')
                d=AssemblyDefinition(id=stable('definition'),name=command.name,source='generator',recipe=self.recipe(recipe),formulas=command.formulas)
            else:
                parts=self.canonical(chosen);bindings=command.bindings
                if bindings is None:bindings=self.auto_bindings(parts)
                d=AssemblyDefinition(id=stable('definition'),name=command.name,source='snapshot',members=parts,bindings=bindings,formulas=command.formulas)
            register(d);selected=chosen[0]['id']
        elif isinstance(command,DefineGenerator):register(AssemblyDefinition(id=stable('definition'),name=command.name,source='generator',recipe=self.recipe(command.recipe),formulas=command.formulas))
        elif isinstance(command,DefineComposite):
            children=[c.model_copy(update={'template_id':definition(c.template_id).id}) for c in command.children]
            register(AssemblyDefinition(id=stable('definition'),name=command.name,version=2,source='composite',parameters=command.parameters,children=children,formulas=command.formulas))
        elif isinstance(command,ReviseAssembly):
            previous=definition(command.template)
            allowed={'members','recipe','formulas','bindings','anchors','parameters','children'}
            if set(command.changes)-allowed:raise ValueError('Campi di revisione non consentiti')
            payload={**previous.model_dump(mode='json'),**command.changes,'id':stable('definition'),'name':command.name,'predecessor_id':previous.id}
            if previous.source=='generator':payload['recipe']=self.recipe(payload['recipe'])
            revised=AssemblyDefinition.model_validate(payload)
            if revised.source=='composite':
                revised.children=[c.model_copy(update={'template_id':definition(c.template_id).id}) for c in revised.children]
            # Refuse a no-op revision, including aliases normalized to the same ID.
            if previous.model_dump(exclude={'id','name','predecessor_id'})==revised.model_dump(exclude={'id','name','predecessor_id'}):raise ValueError('Revisione senza modifiche')
            register(revised)
        elif isinstance(command,MigrateAssembly):
            i=inst(command.instance);old=definition(i.template_id);target=definition(command.template);definitions=registry()
            if old.id==target.id or revision_root(definitions,old.id)!=revision_root(definitions,target.id):raise ValueError('Seleziona una revisione differente della stessa classe')
            previous_parts=members(i);no_external(i);guard_joint(i)
            if i.slider or i.revolute or isinstance(i.mate,ModuleMate):raise ValueError('Rimuovi prima il giunto attivo')
            old_defaults=self.defaults(old);new_defaults=self.defaults(target)
            if set(old_defaults)!=set(new_defaults) or set(old.formulas)!=set(target.formulas):raise ValueError('Interfaccia parametrica incompatibile fra revisioni')
            def family(v):return 'number' if type(v) in (int,float) else type(v)
            if any(family(old_defaults[k])!=family(new_defaults[k]) for k in old_defaults):raise ValueError('Tipo parametro incompatibile fra revisioni')
            if set(command.values)&i.parameter_links.keys():raise ValueError('Parametro collegato: modifica la sorgente')
            # Keep current writable values; derived values are recomputed by the target.
            parts,values=self.build(target,{**{k:v for k,v in i.values.items() if k not in old.formulas},**command.values},i.id,i.name,i.location,definitions)
            def signature(part):
                return (part['id'],part['type'],part.get('mechanical_role'),tuple(part['cuts']),tuple((f['id'],f['kind']) for f in part.get('timeline',{}).get('features',[])))
            if [signature(o) for o in previous_parts]!=[signature(o) for o in parts]:raise ValueError('Struttura delle parti incompatibile fra revisioni')
            # Ensure stable paths are not reinterpreted as unrelated slots.
            if old.source=='snapshot':
                if old.bindings!=target.bindings:raise ValueError('Binding incompatibili fra revisioni')
                def source_structure(d):
                    return [(o['id'],o['type'],tuple(o['cuts']),tuple((f['id'],f['kind']) for f in o.get('timeline',{}).get('features',[]))) for o in d.members]
                if source_structure(old)!=source_structure(target):raise ValueError('Identità delle lavorazioni incompatibile fra revisioni')
            if old.source=='generator' and old.recipe['kind']!=target.recipe['kind']:raise ValueError('Generatore incompatibile fra revisioni')
            if old.source=='composite' and [(c.id,c.template_id) for c in old.children]!=[(c.id,c.template_id) for c in target.children]:raise ValueError('Figli incompatibili fra revisioni')
            rows[:]=[o for o in rows if o['id'] not in i.members]+parts
            i.template_id=target.id;i.values=values;save(i,parts);selected=i.members[0]
        elif isinstance(command,ImportAssembly):register(command.definition)
        elif isinstance(command,InstantiateAssembly):selected=new(definition(command.template),command.values,command.name,command.location)
        elif isinstance(command,CopyAssembly):
            i=inst(command.instance);members(i);d=definition(i.template_id);selected=new(d,{**{k:v for k,v in i.values.items() if k not in d.formulas},**command.values},command.name,command.location if command.location is not None else i.location)
        elif isinstance(command,UpdateAssembly):
            i=inst(command.instance);members(i);no_external(i);loc=command.location if command.location is not None else i.location;delta=self.minus(loc,i.location)
            if i.mate and any(abs(x)>1e-8 for x in delta):raise ValueError("Rimuovi prima il vincolo di aggancio")
            if i.slider and any(abs(x)>1e-8 for x in delta):raise ValueError("Giunto lineare attivo: usa la corsa del giunto")
            if i.revolute and any(abs(x)>1e-8 for x in delta):raise ValueError('Giunto rotazionale attivo: usa l’angolo del giunto')
            if set(command.values)&i.parameter_links.keys():raise ValueError('Parametro collegato: modifica la sorgente o rimuovi il collegamento')
            if command.values:rebuild(i,command.values,loc)
            else:move(i,delta)
            selected=inst(i.id).members[0]
        elif isinstance(command,LinkParameter):
            i=inst(command.instance);members(i);no_external(i)
            if command.parameter in i.parameter_links:raise ValueError('Parametro già collegato: rimuovi il collegamento esistente')
            def canonical(ref):
                if isinstance(ref,ElectronicFormulaSource):
                    from ..domain.electronic_parameters import capture
                    return capture(project,ref,new=True)
                source=inst(ref.source_instance);members(source)
                return ref.model_copy(update={'source_instance':source.id})
            if isinstance(command.link,FormulaLink):
                link=command.link.model_copy(update={'sources':{alias:canonical(ref) for alias,ref in command.link.sources.items()}})
            else:link=canonical(command.link)
            i.parameter_links={**i.parameter_links,command.parameter:link};save(i,members(i));selected=i.members[0]
        elif isinstance(command,RefreshElectronicParameters):
            refresh_electronic_snapshots()
        elif isinstance(command,ParametricTransaction):
            pending={}
            for change in command.updates:
                i=inst(change.instance)
                if i.id in pending:raise ValueError('Istanza duplicata nella transazione')
                d=definition(i.template_id)
                if set(change.values)&i.parameter_links.keys():raise ValueError('Parametro collegato: modifica la sorgente')
                if set(change.values)&d.formulas.keys():raise ValueError('Parametro derivato non modificabile')
                if set(change.values)-self.defaults(d).keys():raise ValueError('Parametro sconosciuto')
                members(i);no_external(i)
                pending[i.id]=change.values
            if command.refresh_electronics:refresh_electronic_snapshots()
            propagate_parameters(pending)
            if pending:selected=inst(next(iter(pending))).members[0]
        elif isinstance(command,UnlinkParameter):
            i=inst(command.instance)
            if command.parameter not in i.parameter_links:raise ValueError('Parametro non collegato')
            # Unlink only changes metadata: preserve fingerprint even if members were edited.
            i.parameter_links={k:v for k,v in i.parameter_links.items() if k!=command.parameter}
            instances[:]=[x for x in instances if x['id']!=i.id]+[i.model_dump(mode='json')];selected=i.members[0]
        elif isinstance(command,AttachAssembly):
            i=inst(command.instance);guard_joint(i);parts=members(i);parent=inst(command.parent) if command.parent else None;cursor=parent
            if isinstance(i.mate,ModuleMate):raise ValueError('Rimuovi prima la connessione modulare')
            if i.revolute and i.revolute.angle!=0:raise ValueError('Riporta il giunto a zero prima di scollegarlo')
            check_parent(i,parent)
            if parent and command.offset is not None:
                move(i,self.minus(self.plus(parent.location,command.offset),i.location));i=inst(i.id);parts=members(i)
            i.parent=parent.id if parent else None;i.slider=None;i.revolute=None;i.mate=None;save(i,parts);selected=i.members[0]
        elif isinstance(command,DefineSlider):
            i=inst(command.instance);guard_joint(i);parent=inst(command.parent);check_parent(i,parent);members(i)
            if i.revolute or i.mate:raise ValueError("Rimuovi prima il giunto o il vincolo di aggancio")
            norm=math.hypot(*command.axis)
            if norm<1e-9:raise ValueError('Asse del giunto nullo')
            axis=tuple(v/norm for v in command.axis)
            origin=command.origin if command.origin is not None else tuple(a-b-c*command.travel for a,b,c in zip(i.location,parent.location,axis))
            slider=SliderConstraint(axis=axis,origin=origin,minimum=command.minimum,maximum=command.maximum,travel=command.travel)
            move(i,self.minus(slider.position(parent.location),i.location));i=inst(i.id);i.parent=parent.id;i.slider=slider;save(i,members(i));selected=i.members[0]
        elif isinstance(command,SetSlider):
            i=inst(command.instance)
            if not i.slider or not i.parent:raise ValueError('Giunto lineare non definito')
            slider=SliderConstraint.model_validate({**i.slider.model_dump(),'travel':command.travel})
            move(i,self.minus(slider.position(inst(i.parent).location),i.location));i=inst(i.id);i.slider=slider;save(i,members(i));selected=i.members[0]
        elif isinstance(command,ReleaseSlider):
            i=inst(command.instance);i.slider=None;save(i,members(i));selected=i.members[0]
        elif isinstance(command,DefineRevolute):
            i=inst(command.instance);parent=inst(command.parent);check_parent(i,parent);guard_joint(i);members(i);no_external(i)
            if i.slider or i.revolute or i.mate or any(x.get('parent')==i.id for x in instances):raise ValueError('Rimuovi il giunto esistente e scollega i figli')
            origin=self.minus(i.location,parent.location)
            j=RevoluteConstraint(pivot=command.pivot if command.pivot is not None else origin,origin=origin,axis=unit(command.axis),minimum=command.minimum,maximum=command.maximum)
            i.parent=parent.id;i.revolute=j;save(i,members(i));selected=i.members[0]
        elif isinstance(command,DefineAnchor):
            d=definition(command.template)
            if d.predecessor_id or any(x.get('predecessor_id')==d.id for x in defs):raise ValueError('Definizione versionata: crea una nuova revisione per modificare gli agganci')
            if command.name in d.anchors:raise ValueError('Punto già esistente: definire un nuovo nome')
            point=Anchor(point=command.point);point.resolve(self.defaults(d))
            for x in instances:
                if x['template_id']==d.id:point.resolve(x['values'])
            updated=AssemblyDefinition.model_validate({**d.model_dump(),'anchors':{**d.anchors,command.name:point}})
            defs[:]=[updated.model_dump(mode='json') if x['id']==d.id else x for x in defs]
        elif isinstance(command,MateAnchors):
            i=inst(command.instance);p=inst(command.parent);check_parent(i,p);guard_joint(i);members(i);members(p)
            if i.slider or i.revolute or isinstance(i.mate,NETWORK_MATES):raise ValueError('Rimuovi prima il giunto attivo')
            anchor(i,command.own);anchor(p,command.target)
            i.parent=p.id;i.mate=PointMate(own=command.own,target=command.target,offset=command.offset);save(i,members(i));selected=i.members[0]
        elif isinstance(command,MateNest):
            i=inst(command.instance);p=inst(command.parent);check_parent(i,p);guard_joint(i);members(i);members(p);no_external(i);no_external(p)
            if i.parent:raise ValueError('Scollega prima il modulo mobile')
            if p.parent and not isinstance(p.mate,NETWORK_MATES):raise ValueError('Rete moduli: genitore con altro vincolo')
            from ..domain.nest import assembly_nest_settings
            assembly_nest_settings(definition(i.template_id),i);assembly_nest_settings(definition(p.template_id),p)
            i.parent=p.id;i.mate=NestMate(axis=command.axis);save(i,members(i));selected=i.members[0]
        elif isinstance(command,MateModule):
            i=inst(command.instance);p=inst(command.parent);check_parent(i,p);guard_joint(i);members(i);members(p);no_external(i);no_external(p)
            if i.parent:raise ValueError('Scollega prima il modulo mobile')
            if p.parent and not isinstance(p.mate,NETWORK_MATES):raise ValueError('Rete moduli: genitore con altro vincolo')
            module_recipe(definition(i.template_id),i);module_recipe(definition(p.template_id),p)
            i.parent=p.id;i.mate=ModuleMate(mode=command.mode,axis=command.axis,adapter=command.adapter,lower_index=command.lower_index,upper_index=command.upper_index)
            save(i,members(i));selected=i.members[0]
        elif isinstance(command,ReleaseMate):
            i=inst(command.instance)
            if not i.mate:raise ValueError('Nessun aggancio attivo')
            parts=members(i)
            if isinstance(i.mate,ModuleMate):
                no_external(i);ids={module_adapter_id(i.id)} if i.mate.mode=='vertical' else set(i.mate.key_parts)
                parts=[o for o in parts if o['id'] not in ids];rows[:]=[o for o in rows if o['id'] not in ids]
            i.mate=None;i.parent=None;save(i,parts);selected=i.members[0]
        elif isinstance(command,SetRevolute):
            i=inst(command.instance)
            if i.gear_coupling:raise ValueError('Modifica l’angolo del gruppo motore')
            def propagate(current,angle,seen):
                if current.id in seen:raise ValueError('Ciclo nella trasmissione')
                seen.add(current.id);set_angle(current,angle)
                for x in list(instances):
                    c=x.get('gear_coupling')
                    if c and c['driver']==current.id:propagate(inst(x['id']),GearCoupling.model_validate(c).angle(angle),seen)
            propagate(i,command.angle,set())
            selected=inst(i.id).members[0]
        elif isinstance(command,ReleaseRevolute):
            i=inst(command.instance);guard_joint(i)
            if not i.revolute or i.revolute.angle!=0:raise ValueError('Riporta il giunto a zero prima di rimuoverlo')
            i.revolute=None;save(i,members(i));selected=i.members[0]
        elif isinstance(command,CoupleGears):
            i=inst(command.instance);d=inst(command.driver);members(i);members(d)
            if i.id==d.id or not i.revolute or not d.revolute or i.gear_coupling or i.parent!=d.parent:raise ValueError('Servono due giunti rotazionali con lo stesso genitore e un condotto libero')
            cursor=d;seen={i.id}
            while cursor:
                if cursor.id in seen:raise ValueError('Ciclo nella trasmissione')
                seen.add(cursor.id);cursor=inst(cursor.gear_coupling.driver) if cursor.gear_coupling else None
            i.gear_coupling=GearCoupling(driver=d.id,driver_teeth=command.driver_teeth,driven_teeth=command.driven_teeth,internal=command.internal,driver_zero=d.revolute.angle,driven_zero=i.revolute.angle)
            save(i,members(i));selected=i.members[0]
        elif isinstance(command,UncoupleGears):
            i=inst(command.instance);i.gear_coupling=None;save(i,members(i));selected=i.members[0]
        elif isinstance(command,DeleteAssembly):
            i=inst(command.instance);guard_joint(i);guard_parameter_links(i);members(i);no_external(i)
            if any(x.get('parent')==i.id for x in instances):raise ValueError('Scollega prima i gruppi figli')
            rows[:]=[o for o in rows if o['id'] not in i.members];instances[:]=[x for x in instances if x['id']!=i.id]
        elif isinstance(command,DetachAssembly):
            i=inst(command.instance);guard_joint(i);guard_parameter_links(i)
            if isinstance(i.mate,NETWORK_MATES) or any(x.get('parent')==i.id and isinstance(AssemblyInstance.model_validate(x).mate,NETWORK_MATES) for x in instances):raise ValueError('Scollega prima gli innesti dei moduli')
            if any(x.get('parent')==i.id and (x.get('revolute') or x.get('gear_coupling')) for x in instances):raise ValueError('Scollega prima i giunti figli')
            for o in rows:
                if o.get('assembly_instance_id')==i.id:o.pop('assembly_instance_id',None)
            instances[:]=[x for x in instances if x['id']!=i.id]
            for x in instances:
                if x.get('parent')==i.id:x['parent']=None;x['slider']=None;x['mate']=None
            selected=next((o['id'] for o in rows if o['id'] in i.members),'')
        else:raise ValueError('Comando assemblaggio sconosciuto')
        if not isinstance(command,ParametricTransaction):propagate_parameters()
        reconcile_mates()
        validate(rows);candidate=Project.model_validate(data)
        if isinstance(command,ParametricTransaction):
            from ..domain.electronic_parameters import electronic_parameter_status
            from ..domain.spatial_dependencies import is_stale
            if any(x['stale'] for x in electronic_parameter_status(candidate)):
                raise ValueError('Quote elettroniche OBSOLETE: richiedi refresh_electronics')
            if command.spatial is not None:
                from .spatial_dependencies import SpatialDependencyService
                from .assembly import AssemblyService
                from .electronics import CircuitService
                from .cad import CadService
                candidate=SpatialDependencyService(AssemblyService(CircuitService(),CadService())).regenerate(candidate,command.spatial)['project']
            if is_stale(candidate):raise ValueError('Dipendenze spaziali OBSOLETE: richiedi spatial')
        return candidate,selected
