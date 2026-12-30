"""A limited bpy-style compatibility layer, not Blender itself."""
import sys, types, math
from .model import create
from ..domain.limits import MAX_SCENE_OBJECTS
from types import SimpleNamespace as NS
class Vector(list):
 x=property(lambda s:s[0],lambda s,v:s.__setitem__(0,float(v)))
 y=property(lambda s:s[1],lambda s,v:s.__setitem__(1,float(v)))
 z=property(lambda s:s[2],lambda s,v:s.__setitem__(2,float(v)))
class Modifier:
 def __init__(self,name,kind):self.name=name;self.type=kind;self.operation='DIFFERENCE';self.object=None
class Modifiers(list):
 def new(self,name,type):
  if type!='BOOLEAN':raise NotImplementedError('Solo BOOLEAN')
  m=Modifier(name,type);self.append(m);return m
 def get(self,name):return next((m for m in self if m.name==name),None)
class Obj:
 def __init__(self,d):
  self.d=d;self.modifiers=Modifiers();self.selected=False
  for k in ('position','rotation','scale'):d[k]=Vector(d[k])
 def __getattr__(self,k):
  if k in ('location','rotation_euler','scale'):return self.d[{'location':'position','rotation_euler':'rotation','scale':'scale'}[k]]
  if k=='name':return self.d['name']
  if k in ('id','mechanical_group','mechanical_role'):return self.d.get(k)
  if k in ('hide_viewport','hide_render'):return not self.d['visible']
  if k=='type':return 'MESH'
  raise AttributeError(k)
 def __setattr__(self,k,v):
  if k in ('location','rotation_euler','scale'):self.d[{'location':'position','rotation_euler':'rotation','scale':'scale'}[k]]=Vector(map(float,v))
  elif k=='name':self.d['name']=str(v)
  elif k in ('hide_viewport','hide_render'):self.d['visible']=not bool(v)
  else:object.__setattr__(self,k,v)
 def select_set(self,value):self.selected=bool(value)
 def hide_set(self,value):self.d['visible']=not bool(value)
class Mesh:
 def __init__(self,name):self.name=name;self.vertices=[];self.edges=[];self.faces=[]
 def from_pydata(self,vertices,edges,faces):
  if faces:raise NotImplementedError('Facce mesh generiche non supportate; usa cad.extrude')
  self.vertices=list(vertices);self.edges=list(edges)
  if edges:
   adj={}
   for a,b in edges:adj.setdefault(a,[]).append(b);adj.setdefault(b,[]).append(a)
   if any(len(v)>2 for v in adj.values()):raise ValueError('Usa polilinee non ramificate')
   i=next((k for k,v in adj.items() if len(v)==1),next(iter(adj)));order=[i];prev=None
   while len(order)<=len(edges):
    opts=[j for j in adj[i] if j!=prev]
    if not opts:break
    prev,i=i,opts[0];order.append(i)
    if i==order[0]:break
   if len(order)!=len(edges)+1:raise ValueError('Usa polilinee connesse')
   self.vertices=[vertices[i] for i in order]
 def update(self):pass
class Bridge:
 def __init__(self,objects,selected,project=None):
  self.project=project
  self.objects=[Obj(o) for o in objects];self.active=next((o for o in self.objects if o.d['id']==selected),None)
  if self.active:self.active.selected=True
 def add(self,kind,p,location=(0,0,0),rotation=(0,0,0),name=None,link=True):
  o=Obj(create(kind,p,location,name));o.rotation_euler=rotation
  if name is None:
   root=o.name;i=1
   while any(a.name==o.name for a in self.objects):o.name=root+'.%03d'%i;i+=1
  if link:
   if len(self.objects)>=MAX_SCENE_OBJECTS:raise ValueError(f'Massimo {MAX_SCENE_OBJECTS} oggetti')
   for a in self.objects:a.selected=False
   o.selected=True;self.objects.append(o);self.active=o
  return o
 def subtract(self,a,b):
  if a is b:raise ValueError('Utensile uguale al solido')
  if b.d['id'] not in a.d['cuts']:a.d['cuts'].append(b.d['id'])
  b.hide_set(True);return a
 def remove(self,o):
  if o.d.get('coupling_pin') or any(f['kind']=='face_coupling' for f in o.d.get('timeline',{}).get('features',[])):raise ValueError('Rimuovi prima la coppia con cad.remove_face_coupling()')
  if o.d.get('face_part_recipe') or any(a.d.get('face_part_recipe',{}).get('host_id')==o.id for a in self.objects):raise ValueError('Rimuovi prima lo sportello con cad.remove_face_feature()')
  if o.d.get('assembly_instance_id'):raise ValueError('Scollega o elimina il gruppo tramite assembly_instance()')
  if o in self.objects:self.objects.remove(o)
  for a in self.objects:a.d['cuts']=[i for i in a.d['cuts'] if i!=o.d['id']]
  if self.active is o:self.active=None
 def export(self):
  for o in self.objects:
   for m in o.modifiers:
    if m.object and m.operation=='DIFFERENCE':self.subtract(o,m.object)
  result={'objects':[o.d for o in self.objects],'selected':self.active.d['id'] if self.active else ''}
  if self.project is not None:
   from ..domain.models import Project
   result['project']=Project.model_validate({**self.project,'cad_objects':result['objects']}).model_dump(mode='json')
  return result
 def install(self):
  s=self
  class MeshOps:
   def primitive_cube_add(self,size=2,location=(0,0,0),rotation=(0,0,0),**kw):s.add('box',dict(width=size,depth=size,height=size),location,rotation);return {'FINISHED'}
   def primitive_uv_sphere_add(self,radius=1,location=(0,0,0),rotation=(0,0,0),**kw):s.add('sphere',dict(radius=radius),location,rotation);return {'FINISHED'}
   def primitive_cylinder_add(self,radius=1,depth=2,location=(0,0,0),rotation=(0,0,0),**kw):s.add('cylinder',dict(radius=radius,height=depth),location,rotation);return {'FINISHED'}
   def primitive_cone_add(self,radius1=1,radius2=0,depth=2,location=(0,0,0),rotation=(0,0,0),**kw):
    if radius2!=0:raise NotImplementedError('Solo cono a punta')
    s.add('cone',dict(radius=radius1,height=depth),location,rotation);return {'FINISHED'}
  class ObjOps:
   def select_all(self,action='TOGGLE'):
    for o in s.objects:o.selected=not o.selected if action=='TOGGLE' else action=='SELECT'
    return {'FINISHED'}
   def delete(self,**kw):
    for o in list(s.objects):
     if o.selected:s.remove(o)
    return {'FINISHED'}
   def modifier_apply(self,modifier):
    o=s.active;m=o.modifiers.get(modifier)
    if not m or m.operation!='DIFFERENCE' or not m.object:raise ValueError('Serve un modificatore DIFFERENCE valido')
    s.subtract(o,m.object);o.modifiers.remove(m);return {'FINISHED'}
  class Objects:
   def __iter__(self):return iter(s.objects)
   def __len__(self):return len(s.objects)
   def __getitem__(self,key):
    if isinstance(key,int):return s.objects[key]
    o=self.get(key)
    if o is None:raise KeyError(key)
    return o
   def get(self,key):return next((o for o in s.objects if o.name==key),None)
   def remove(self,o,do_unlink=True):s.remove(o)
   def new(self,name,mesh):return s.add('line',{'points':[list(p) for p in mesh.vertices]},name=name,link=False)
   def link(self,o):
    if o not in s.objects:s.objects.append(o)
  class Active:
   @property
   def active(self):return s.active
   @active.setter
   def active(self,v):s.active=v
  class Context:
   object=property(lambda self:s.active);active_object=object
   selected_objects=property(lambda self:[o for o in s.objects if o.selected])
   collection=NS(objects=Objects());scene=NS(objects=Objects());view_layer=NS(objects=Active())
  class CAD:
   def __init__(self):
    from .template_api import PythonTemplates
    self._templates=PythonTemplates(s,self,Obj)
    from .assembly_api import PythonAssemblies
    self._assemblies=PythonAssemblies(s,self)
   def define_template(self,obj,name,bindings=None,formulas=None):return self._templates.define(obj,name,bindings,formulas)
   def template(self,key):return self._templates.template(key)
   def instance(self,key):return self._templates.instance(key)
   def template_definition(self,key):return self._templates.definition(key).model_dump(mode='json')
   def import_template(self,definition):return self._templates.import_definition(definition)
   def define_assembly(self,parts,name,bindings=None,use_generator=True,formulas=None):return self._assemblies.define(parts,name,bindings,use_generator,formulas)
   def define_assembly_generator(self,name,kind,**recipe):return self._assemblies.generator(name,kind,**recipe)
   def define_composite(self,name,children,parameters=None,formulas=None):return self._assemblies.composite(name,children,parameters,formulas)
   def electronic_parameter_status(self):
    from ..domain.electronic_parameters import electronic_parameter_status
    return electronic_parameter_status(self._project())
   def refresh_electronic_parameters(self):
    self._assemblies.execute('assembly_electronic_refresh')
    return self.electronic_parameter_status()
   def parametric_transaction(self,updates=(),*,refresh_electronics=False,spatial=None,apply=False,expected_base=None):
    from pydantic import TypeAdapter
    from ..domain.templates import TemplateCommand
    from ..services.templates import TemplateService
    from ..services.history import ProjectFingerprint
    if s.project is None:raise ValueError('Richiede il progetto completo')
    original=self._project();base=ProjectFingerprint.base(original)
    if expected_base is not None and expected_base!=base:raise ValueError('Anteprima obsoleta: ricalcola la transazione')
    command=TypeAdapter(TemplateCommand).validate_python(dict(kind='assembly_transaction',updates=list(updates),refresh_electronics=refresh_electronics,spatial=spatial))
    candidate,selected,report=TemplateService().execute_report(original,command)
    before={i.id:i.values for i in original.cad_assembly_instances}
    result=dict(base_hash=base,applied=apply,parameters={i.id:dict(i.values) for i in candidate.cad_assembly_instances if before.get(i.id)!=i.values},interference=report.model_dump(mode='json') if report else None)
    if apply:
     s.project=candidate.model_dump(mode='json');self._replace(candidate.cad_objects,[selected] if selected else [])
    return result
   def assembly_class(self,key):return self._assemblies.template(key)
   def assembly_instance(self,key):return self._assemblies.instance(key)
   def assembly_definition(self,key):return self._assemblies.definition(key).model_dump(mode="json")
   def import_assembly(self,definition):return self._assemblies.import_definition(definition)
   def check_interferences(self,parts=None,minimum_clearance=0):
    from ..services.interference import InterferenceService
    ids=None if parts is None else [o.id if hasattr(o,"id") else o for o in parts]
    return InterferenceService().check([o.d for o in s.objects],ids,minimum_clearance).model_dump(mode="json")
   def _project(self):
    from ..domain.models import Project
    return Project.model_validate({**(s.project or {}),'cad_objects':[o.d for o in s.objects]})
   def _replace(self,objects,ids=()):
    old={o.d['id']:o for o in s.objects};updated=[]
    for d in objects:
     o=old.get(d['id'])
     if o is None:o=Obj(d)
     else:o.d=d;[d.__setitem__(k,Vector(d[k])) for k in ('position','rotation','scale')];o.selected=False
     updated.append(o)
    s.objects=updated;s.active=next((o for o in s.objects if o.d['id'] in ids),None)
    if s.active:s.active.selected=True
    return [o for o in s.objects if o.d['id'] in ids]
   def mechanical(self,kind,**settings):
    from pydantic import TypeAdapter
    from ..domain.mechanical import MechanicalCommand
    from ..services.mechanical import MechanicalService
    cmd=TypeAdapter(MechanicalCommand).validate_python(dict(kind=kind,**settings));r=MechanicalService().execute(self._project(),cmd)
    for w in r.warnings:print(w)
    return self._replace(r.objects,r.printable_ids+r.reference_ids)
   def scenery(self,element,location=(0,0,0),**settings):
    made=self.mechanical('scenery',element=element,**settings)
    for o in made:o.location=[a+b for a,b in zip(o.location,location)]
    return made
   def tree(self,location=(0,0,0),clearance=.2,**tree):
    if 'wood' in tree:tree.setdefault('custom',True)
    return self.scenery('tree',location,clearance=clearance,tree=tree)
   def solve_sketch(self,points,constraints):
    from .sketch import solve_polygon
    return solve_polygon(points,constraints)
   def solve_mixed_sketch(self,profile):
    from .mixed_sketch import solve_mixed
    return solve_mixed(profile).model_dump(mode="json")
   def update_mixed_sketch(self,body,profile):
    return self.mechanical('mixed_sketch_update',object_id=body.id if isinstance(body,Obj) else body,profile=profile)[0]
   def update_sketch(self,body,constraints):
    return self.mechanical('sketch_update',object_id=body.id if isinstance(body,Obj) else body,constraints=constraints)[0]
   def measure_faces(self,body,other=None):
    from ..services.cad import CadService
    key=lambda o:o.id if isinstance(o,Obj) else o
    return CadService().measure_faces([o.d for o in s.objects],key(body),key(other))
   def measure(self,body,other=None):
    from ..services.cad import CadService
    key=lambda o:o.id if isinstance(o,Obj) else o
    return CadService().measure([o.d for o in s.objects],key(body),key(other))
   def pattern_feature(self,body,source_id,mode='linear',vector=(5,0,0),origin=(0,0,0),count=2,angle_step=90):
    return self.advanced_cad(body,dict(kind='feature_pattern',source_id=source_id,mode=mode,vector=vector,origin=origin,count=count,angle_step=angle_step))
   def rebind_face(self,body,feature_id,face):
    return self.mechanical('face_rebind',object_id=body.id if isinstance(body,Obj) else body,feature_id=feature_id,face=face)[0]
   def preview_face_rebind(self,body,feature_id):
    from ..services.mechanical import MechanicalService
    return MechanicalService().rebind_preview(self._project(),body.id if isinstance(body,Obj) else body,feature_id)
   def advanced_cad(self,body,feature,face=None):return self.mechanical('advanced_cad',object_id=body.id if isinstance(body,Obj) else body,feature=feature,face=face)[0]
   def drive(self,**settings):return self.mechanical('drive',**settings)
   def gear(self,**settings):return self.mechanical('gear',**settings)
   def motor_mount(self,**settings):return self.mechanical('motor_mount',**settings)
   def iris(self,**settings):return self.mechanical('iris',**settings)
   def iris_curve(self,steps=21,**settings):
    from ..domain.mechanical import IrisSettings
    from .mechanisms import MechanismKernel
    from .iris import IrisKernel
    recipe=IrisSettings.model_validate(settings)
    if recipe.replace_group is not None:raise ValueError('La curva non modifica gruppi esistenti')
    # Generate one nominal geometry in memory, without changing the scene.
    recipe=recipe.model_copy(update={'layout':'assembly','actuation':0.0})
    return IrisKernel.aperture_curve(MechanismKernel.iris(recipe),recipe,steps)
   def iris_motion(self,steps=5,**settings):
    from ..domain.mechanical import IrisSettings
    from ..domain.models import Project
    from ..services.mechanical import MechanicalService
    from ..services.interference import InterferenceService
    from .iris_drive import IrisDriveKernel
    if not isinstance(steps,int) or isinstance(steps,bool) or not 2<=steps<=21:raise ValueError('Campioni da 2 a 21')
    recipe=IrisSettings.model_validate(settings)
    if recipe.replace_group is not None:raise ValueError('La verifica non modifica gruppi esistenti')
    samples=[]
    for i in range(steps):
     u=i/(steps-1);cmd=recipe.model_copy(update={'actuation':u,'layout':'assembly'})
     result=MechanicalService().execute(Project(),cmd);report=InterferenceService(budget=400).check(result.objects)
     row=dict(actuation=u,report=report.model_dump(mode='json'))
     if cmd.servo_linkage:
      driver=next(o for o in result.objects if o['mechanical_role']=='driver');post=next(f for f in driver['timeline']['features'] if f.get('label')=='Presa esterna attuatore');row.update(IrisDriveKernel.solve(cmd,post,u))
     samples.append(row)
    return samples
   def sliding_hatch(self,**settings):return self.mechanical('sliding_hatch',**settings)
   def mount_hatch(self,body,**settings):return self.mechanical('mount_hatch',object_id=body.id if isinstance(body,Obj) else body,**settings)
   def box_portal(self,**settings):return self.mechanical('box_portal',**settings)
   def couple_boxes(self,first,second,**settings):return self.mechanical('couple_boxes',first_id=first.id if isinstance(first,Obj) else first,second_id=second.id if isinstance(second,Obj) else second,**settings)
   def fastener(self,body,**settings):return self.mechanical('fastener',object_id=body.id if isinstance(body,Obj) else body,**settings)[0]
   def face_fastener(self,body,point,normal,x_dir=None,**settings):return self.mechanical('face_fastener',object_id=body.id if isinstance(body,Obj) else body,face=dict(point=point,normal=normal,x_dir=x_dir),**settings)[0]
   def face_grid(self,body,point,normal,x_dir=None,**settings):return self.mechanical('face_grid',object_id=body.id if isinstance(body,Obj) else body,face=dict(point=point,normal=normal,x_dir=x_dir),**settings)[0]
   def face_opening(self,body,point,normal,x_dir=None,**settings):return self.mechanical('face_opening',object_id=body.id if isinstance(body,Obj) else body,face=dict(point=point,normal=normal,x_dir=x_dir),**settings)[0]
   def face_cartridge(self,body,point,normal,x_dir=None,**settings):return self.mechanical('face_cartridge',object_id=body.id if isinstance(body,Obj) else body,face=dict(point=point,normal=normal,x_dir=x_dir),**settings)
   def face_hatch(self,body,point,normal,x_dir=None,**settings):return self.mechanical('face_hatch',object_id=body.id if isinstance(body,Obj) else body,face=dict(point=point,normal=normal,x_dir=x_dir),**settings)
   def update_face_feature(self,body,feature_id,**changes):return self.mechanical('face_update',object_id=body.id if isinstance(body,Obj) else body,feature_id=feature_id,changes=changes)
   def remove_face_feature(self,body,feature_id):return self.mechanical('face_remove',object_id=body.id if isinstance(body,Obj) else body,feature_id=feature_id)
   def face_features(self,body):return [dict(f) for f in body.d.get('timeline',{}).get('features',[]) if f['kind'] in ('face_fastener','face_opening','face_grid','face_hatch','face_cartridge')]
   def face_coupling_preset(self,**settings):
    from .coupling_api import FaceCouplingPreset
    return FaceCouplingPreset(self,**settings)
   def face_couple(self,first,second,first_face,second_face,**settings):return self.mechanical('face_couple',first_id=first.id if isinstance(first,Obj) else first,second_id=second.id if isinstance(second,Obj) else second,first_face=first_face,second_face=second_face,**settings)
   def update_face_coupling(self,coupling_id,**changes):return self.mechanical('face_couple_update',coupling_id=coupling_id,changes=changes)
   def remove_face_coupling(self,coupling_id):return self.mechanical('face_couple_remove',coupling_id=coupling_id)
   def face_couplings(self,body):return [dict(f) for f in body.d.get('timeline',{}).get('features',[]) if f['kind']=='face_coupling']
   def tube_adapter(self,**settings):return self.mechanical('tube_adapter',**settings)
   def side_rail_connection_plan(self,first,second,axis='x'):
    from .rail_joints import side_connection_plan
    return side_connection_plan(first,second,axis)
   def vertical_connection_plan(self,lower,upper,adapter,lower_index=0,upper_index=0):
    from .xyz_ports import plan
    return plan(lower,upper,adapter,lower_index,upper_index)
   def door_cartridge(self,**settings):return self.mechanical('door_cartridge',**settings)
   def joint_key(self,**settings):return self.mechanical('joint_key',**settings)
   def nest_connector(self,**settings):return self.mechanical('nest_connector',**settings)
   def nest_connector_plan(self,first=None,second=None,axis="x"):
    from ..domain.nest import NestSettings
    from .nest_connector import plan
    return plan(NestSettings.model_validate(first or {}),NestSettings.model_validate(second or {}),axis)
   def gasket_flange(self,**settings):return self.mechanical('gasket_flange',**settings)
   def port_plug(self,**settings):return self.mechanical('port_plug',**settings)
   def retaining_frame(self,**settings):return self.mechanical('retaining_frame',**settings)
   def vent_grille(self,**settings):return self.mechanical('vent_grille',**settings)
   def test_tube_holder(self,**settings):return self.mechanical('test_tube_holder',**settings)
   def sensor_bezel(self,**settings):return self.mechanical('sensor_bezel',**settings)
   def modular_outworld(self,**settings):return self.mechanical('modular_outworld',**settings)
   def tower_nest(self,**settings):return self.mechanical('tower_nest',**settings)
   def modular_nest(self,**settings):return self.mechanical('modular_nest',**settings)
   def nest_mating_offset(self,first=None,second=None,axis="x"):
    from ..domain.nest import NestSettings
    from .nest import NestKernel
    return NestKernel.mating_offset(NestSettings.model_validate(first or {}),NestSettings.model_validate(second or {}),axis=axis)
   def nest_mechanical_offset(self,first=None,second=None,axis="z"):
    from ..domain.nest import NestSettings
    from .nest_accessories import mating_offset
    return mating_offset(NestSettings.model_validate(first or {}),NestSettings.model_validate(second or {}),axis)
   def box_closure(self,**settings):return self.mechanical('box_closure',**settings)
   def regenerate_box_closure(self,part,**settings):
    if not isinstance(part,Obj) or part not in s.objects or part.d.get('mechanical_recipe',{}).get('kind')!='box_closure':raise ValueError('Seleziona un pezzo della scatola corrente')
    recipe={k:v for k,v in part.d['mechanical_recipe'].items() if k not in ('kind','replace_group')}
    return self.box_closure(**{**recipe,**settings,'replace_group':part.d['mechanical_group']})
   def regenerate_iris(self,part,**settings):
    if not isinstance(part,Obj) or part not in s.objects or part.d.get('mechanical_recipe',{}).get('kind')!='iris':raise ValueError('Seleziona un pezzo del gruppo iride corrente')
    recipe={k:v for k,v in part.d['mechanical_recipe'].items() if k not in ('kind','replace_group')}
    return self.iris(**{**recipe,**settings,'replace_group':part.d['mechanical_group']})
   def split(self,obj,**settings):return self.mechanical('split',object_id=obj.d['id'] if isinstance(obj,Obj) else obj,**settings)
   def joint(self,lower,upper,**settings):return self.mechanical('joint',settings=dict(lower_id=lower.d['id'],upper_id=upper.d['id'],**settings))
   def joint_recipes(self,lower):
    from copy import deepcopy
    return deepcopy(lower.d.get('joint_recipes',{}))
   def update_joint(self,lower,upper,joint_id,**settings):
    recipe=self.joint_recipes(lower).get(joint_id)
    if not recipe or recipe.get('upper_id')!=upper.d['id']:raise ValueError('Ricetta giunzione non trovata per questa coppia')
    recipe={k:v for k,v in recipe.items() if k not in ('lower_id','upper_id','replace_joint_id')}
    return self.joint(lower,upper,**{**recipe,**settings,'replace_joint_id':joint_id})
   def joint_preset(self,**defaults):
    from .joint_api import PrintableJointPreset
    return PrintableJointPreset(self,**defaults)
   def package_pose(self,unit,rotation=(0,0,0),translation=(0,0,0),pivot=(0,0,0),reset=False):
    if s.project is None:raise ValueError('Richiede il progetto completo.')
    from ..services.spatial_package import SpatialPackageService
    p=SpatialPackageService.set_pose(self._project(),unit,None if reset else dict(rotation=rotation,translation=translation,pivot=pivot))
    s.project=p.model_dump(mode='json')
    return s.project['package_poses']
   def package_study(self):
    from ..services.spatial_package import SpatialPackageService
    from ..services.assembly import AssemblyService
    from ..services.cad import CadService
    from ..services.electronics import CircuitService
    return SpatialPackageService(AssemblyService(CircuitService(),CadService())).preview(self._project())
   def _spatial_optimizer(self):
    from ..services.package_optimizer import SpatialPackageOptimizer
    from ..services.assembly import AssemblyService
    from ..services.cad import CadService
    from ..services.electronics import CircuitService
    return SpatialPackageOptimizer(AssemblyService(CircuitService(),CadService()))
   def _spatial_connections(self):
    from ..services.spatial_connections import SpatialConnections
    return SpatialConnections(self._spatial_optimizer().spatial.assembly)
   def mate_spatial_ports(self,apply=False,**settings):
    r=self._spatial_connections().mate(self._project(),settings);q=r.pop('project')
    r['poses']={k:v.model_dump(mode='json') for k,v in q.package_poses.items()}
    if apply:s.project=q.model_dump(mode='json')
    return r
   def route_spatial_cable(self,apply=False,**settings):
    r=self._spatial_connections().route(self._project(),settings);q=r.pop('project')
    if apply:s.project=q.model_dump(mode='json')
    return r
   def regenerate_spatial_dependencies(self,apply=False,**settings):
    from ..services.spatial_dependencies import SpatialDependencyService
    r=SpatialDependencyService(self._spatial_optimizer().spatial.assembly).regenerate(self._project(),settings);q=r.pop('project')
    if apply:
     s.project=q.model_dump(mode='json');self._replace(q.cad_objects)
    return r
   def remove_spatial_cable(self,name):
    from ..domain.models import Project
    p=self._project()
    if not any(c.name==name for c in p.spatial_cables):raise ValueError('Cavo sconosciuto.')
    q=Project.model_validate({**p.model_dump(),'spatial_cables':[c for c in p.spatial_cables if c.name!=name]})
    s.project=q.model_dump(mode='json')
   def optimize_spatial_package(self,apply=False,**settings):
    r=self._spatial_optimizer().optimize(self._project(),settings)
    q=r.pop('project');r['poses']={k:v.model_dump(mode='json') for k,v in q.package_poses.items()}
    if apply:s.project=q.model_dump(mode='json')
    return r
   def preview_spatial_case(self,**settings):
    r=self._spatial_optimizer().case(self._project(),settings);r.pop("project");return r
   def generate_spatial_case(self,**settings):
    r=self._spatial_optimizer().case(self._project(),settings);q=r['project'];s.project=q.model_dump(mode='json')
    for w in r['warnings']:print(w)
    return self._replace(q.cad_objects,r['printable_ids'])
   def optimize_package(self,**settings):
    if s.project is None:raise ValueError('Richiede il progetto completo.')
    from ..domain.placement import PlacementSettings
    from ..services.placement import PlacementService
    from ..services.layout import LayoutService
    from ..services.electronics import CircuitService
    p=self._project();r=PlacementService(LayoutService(CircuitService())).optimize(p,PlacementSettings.model_validate(settings));c=r.candidates[0];m=c.metrics
    if m.errors or m.unrouted or m.blocked_ports or not m.fits:raise ValueError('Nessuna disposizione valida trovata')
    s.project=c.project.model_dump(mode='json');print('Package:',c.name,m.model_dump());return m.model_dump()
   def generate_enclosure(self,**settings):
    if s.project is None:raise ValueError('Richiede il progetto completo.')
    from ..domain.models import Project
    from ..services.enclosure import EnclosureService
    p=self._project();p=Project.model_validate({**p.model_dump(),'enclosure':{**p.enclosure.model_dump(),**settings}})
    r=EnclosureService().generate(p);s.project=p.model_dump(mode='json');objects=[o for o in p.cad_objects if o.get('generated_group')!='enclosure']+r['objects']
    for w in r['warnings']:print(w)
    return self._replace(objects,r['printable_ids'])
   def box(self,width,depth,height,location=(0,0,0),name='Box'):return s.add('box',dict(width=width,depth=depth,height=height),location,name=name)
   def line(self,points,name='Line'):return s.add('line',dict(points=[list(p) for p in points]),name=name)
   def extrude(self,points,height=1,name='Extrusion'):return s.add('extrusion',dict(points=[list(p)[:2] for p in points],height=height),name=name)
   def parametric(self,profile,height=3,features=None,name='Parametric body',location=(0,0,0)):
    from ..domain.parametric import BodyTimeline
    timeline=BodyTimeline.model_validate(dict(profile=profile,height=height,features=features or []))
    from .parametric import TimelineKernel
    TimelineKernel.build(timeline)
    obj=s.add('parametric',{},location,name=name);obj.d['timeline']=timeline.model_dump(mode='json');return obj
   def subtract(self,target,cutter):return s.subtract(target,cutter)
   def color(self,obj,hex):obj.d['color']=hex;return obj
   def clear(self):
    s.objects.clear();s.active=None
    if s.project is not None:s.project['cad_assembly_instances']=[]
  bpy=types.ModuleType('bpy');bpy.ops=NS(mesh=MeshOps(),object=ObjOps());bpy.context=Context();bpy.data=NS(objects=Objects(),meshes=NS(new=Mesh));sys.modules['bpy']=bpy
  mathutils=types.ModuleType('mathutils');mathutils.Vector=Vector;sys.modules['mathutils']=mathutils
  return {'bpy':bpy,'cad':CAD(),'math':math}
