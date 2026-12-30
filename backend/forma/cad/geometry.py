"""OpenCascade B-rep construction via CadQuery; triangulate only for the viewport."""
import cadquery as cq
import math
from .model import validate

def transform(shape,o):
 s=o['scale']
 if any(abs(v-1)>1e-8 for v in s):
  shape=shape.transformGeometry(cq.Matrix([[s[0],0,0,0],[0,s[1],0,0],[0,0,s[2],0],[0,0,0,1]]))
 for angle,axis in zip(o['rotation'],[(1,0,0),(0,1,0),(0,0,1)]):
  if abs(angle)>1e-8:shape=shape.rotate((0,0,0),axis,math.degrees(angle))
 return shape.translate(tuple(o['position']))

def solid(o,objects,cache,stack=()):
 id=o['id']
 if id in stack:raise ValueError('Dipendenza booleana circolare')
 if id in cache:return cache[id]
 p=o['params'];t=o['type']
 if t=='face_part':
  from ..domain.face import FacePartRecipe
  from .faces import FaceKernel
  recipe=FacePartRecipe.model_validate(o['face_part_recipe']);host=objects.get(recipe.host_id)
  if host is None or host['type']!='parametric':raise ValueError('Supporto sportello mancante')
  fixed=solid(host,objects,cache,stack+(id,));s=FaceKernel.part(host,recipe)
  if fixed.intersect(s).Volume()>1e-5:raise ValueError('Parte sportello interferisce con il supporto modificato')
  cache[id]=s;return s
 elif t=='track_part':
  from .track.store import shape_for
  s=shape_for(o['track_recipe'])
 elif t=='split_piece':
  from .split import PrintSplitKernel
  recipe=o['split_recipe'];source=objects.get(recipe['source_id'])
  if not source:raise ValueError('Corpo originale mancante')
  if PrintSplitKernel.fingerprint(source,objects)!=recipe['source_hash']:raise ValueError('Originale modificato: elimina e rigenera le sezioni')
  s=PrintSplitKernel.piece(solid(source,objects,cache,stack+(id,)),recipe)
 elif t=='parametric':
  from .parametric import TimelineKernel
  s=TimelineKernel.build(o['timeline'])
 elif t=='box':s=cq.Workplane('XY').box(p['width'],p['depth'],p['height']).val()
 elif t=='sphere':s=cq.Workplane('XY').sphere(p['radius']).val()
 elif t=='cylinder':s=cq.Workplane('XY').cylinder(p['height'],p['radius']).val()
 elif t=='cone':s=cq.Solid.makeCone(p['radius'],0,p['height'],cq.Vector(0,0,-p['height']/2))
 elif t=='extrusion':s=cq.Workplane('XY').polyline([tuple(v) for v in p['points']]).close().extrude(p['height']).val()
 else:raise ValueError('Non è un solido')
 s=transform(s,o)
 for cid in o['cuts']:
  c=objects.get(cid)
  if not c or c['type']=='line':raise ValueError('Utensile booleano mancante o non solido: '+str(cid))
  s=s.cut(solid(c,objects,cache,stack+(id,))).clean()
 if not s.isValid() or not s.Solids() or s.Volume()<=1e-9:raise ValueError('Risultato CAD vuoto o non valido')
 cache[id]=s
 return s

def line_points(o):
 out=[]
 for point in o['params']['points']:
  x,y,z=[a*b for a,b in zip(point,o['scale'])]
  rx,ry,rz=o['rotation'];y,z=y*math.cos(rx)-z*math.sin(rx),y*math.sin(rx)+z*math.cos(rx);x,z=x*math.cos(ry)+z*math.sin(ry),-x*math.sin(ry)+z*math.cos(ry);x,y=x*math.cos(rz)-y*math.sin(rz),x*math.sin(rz)+y*math.cos(rz)
  out.append([a+b for a,b in zip((x,y,z),o['position'])])
 return out

def build(objects,shapes_cache=None,encoding='json'):
 """Preview meshes. ``encoding='b64'`` sends vertices/triangles as base64 float32/uint32
 (``vertices_b64`` / ``triangles_b64``) instead of JSON number arrays."""
 from . import progress
 validate(objects);byid={o['id']:o for o in objects};cache={} if shapes_cache is None else shapes_cache;meshes=[];errors=[]
 n=len(objects)
 for k,o in enumerate(objects):
  if not o['visible']:continue
  progress.report(k,n,f'Anteprima 3D: pezzo {k+1} di {n}')  # outside try: a cancel must not become a per-part error
  try:
   if o['type']=='line':
    m=dict(id=o['id'],color=o['color'],line=line_points(o))
    r=o['params'].get('display_radius')
    if isinstance(r,(int,float)) and math.isfinite(r) and .001<=r<=10:m['radius']=r
    meshes.append(m);continue
   if o['type']=='track_part' and not o['cuts'] and all(abs(v-1)<=1e-8 for v in o['scale']):
    # recipe parts: one local triangulation per shape (shared by identical copies), posed with numpy
    from .track.store import shape_for
    from .mesh_cache import posed_arrays
    v,t=posed_arrays(shape_for(o['track_recipe']),o)
   else:
    from .occ_fast import tessellate
    v,t=tessellate(solid(o,byid,cache),.06,.18)
   if encoding=='b64':
    from .mesh_cache import encode_arrays
    meshes.append(dict(id=o['id'],color=o['color'],**encode_arrays(v,t)))
   else:meshes.append(dict(id=o['id'],color=o['color'],vertices=v.tolist(),triangles=t.tolist()))
  except Exception as e:errors.append(o['name']+': '+str(e))
 return dict(meshes=meshes,errors=errors)

def export_step(objects,path,project=None):
 from ..domain.spatial_dependencies import require_exportable_scene
 require_exportable_scene(objects,project)
 validate(objects);byid={o['id']:o for o in objects};cache={}
 shapes=[solid(o,byid,cache) for o in objects if o['visible'] and o['type']!='line' and not o.get('manufacturing_reference') and o.get('reference_kind')!='electronics']
 if not shapes:raise ValueError('Nessun solido da esportare')
 cq.exporters.export(cq.Compound.makeCompound(shapes),path)
