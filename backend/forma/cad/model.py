"""Parametric objects, Blender-compatible Z-up coordinates (mm)."""
import uuid, copy, math
from ..domain.limits import MAX_SCENE_OBJECTS
DEFAULTS={'track_part':{},'face_part':{},'split_piece':{},'parametric':{},'box':{'width':2,'depth':2,'height':2},'sphere':{'radius':1},'cylinder':{'radius':1,'height':2},'cone':{'radius':1,'height':2},'line':{'points':[[0,0,0],[2,0,0]]},'extrusion':{'points':[[0,0],[2,0],[2,2],[0,2]],'height':1}}
def create(kind, params=None, location=(0,0,0), name=None):
 return dict(id=str(uuid.uuid4()),name=name or kind.capitalize(),type=kind,params=copy.deepcopy(params or DEFAULTS[kind]),position=list(location),rotation=[0,0,0],scale=[1,1,1],color='#83b2d8',visible=True,cuts=[])
def sample():
 a=create('box',{'width':5,'depth':3.5,'height':.8},(0,0,.4),'Piastra parametrica'); a['color']='#77afd4'
 b=create('cylinder',{'radius':.7,'height':2},(0,0,.4),'Utensile foro');b['visible']=False;a['cuts']=[b['id']]
 c=create('cone',{'radius':.8,'height':1.8},(-3.8,1,.9),'Cono');c['color']='#c9a7df'
 d=create('line',{'points':[[-2.5,-2.5,0],[0,-3.1,0],[2.5,-2.5,0]]},name='Profilo guida');d['color']='#e9bf73'
 return [a,b,c,d]
def validate(objects):
 if not isinstance(objects,list) or len(objects)>MAX_SCENE_OBJECTS: raise ValueError(f'Massimo {MAX_SCENE_OBJECTS} oggetti')
 ids=set()
 for o in objects:
  if o['type'] not in DEFAULTS or not isinstance(o['id'],str) or o['id'] in ids: raise ValueError('Oggetto non valido')
  ids.add(o['id'])
  for k in ('position','rotation','scale'):
   if len(o[k])!=3 or not all(isinstance(v,(int,float)) and math.isfinite(v) and abs(v)<=100000 for v in o[k]): raise ValueError('Trasformazione non valida')
  if any(abs(v)<.001 for v in o['scale']): raise ValueError('Scala non valida')
  for k in DEFAULTS[o['type']]:
   v=o['params'][k]
   if k=='points':
    n=3 if o['type']=='line' else 2
    if not (isinstance(v,list) and (2 if n==3 else 3)<=len(v)<=500 and all(len(p)==n and all(isinstance(x,(int,float)) and math.isfinite(x) and abs(x)<100000 for x in p) for p in v)):raise ValueError('Punti non validi')
   elif not isinstance(v,(int,float)) or not math.isfinite(v) or not .001<=v<=10000:raise ValueError('Dimensione non valida: '+k)
  if o['type']=='face_part':
   from ..domain.face import FacePartRecipe
   FacePartRecipe.model_validate(o.get('face_part_recipe'))
   if o['cuts'] or any(abs(v)>1e-8 for v in o['position']+o['rotation']) or any(abs(v-1)>1e-8 for v in o['scale']):raise ValueError('Parte sportello dipendente: modifica il corpo sorgente o la ricetta')
  if o['type']=='track_part':
   r=o.get('track_recipe')
   if not isinstance(r,dict) or not isinstance(r.get('command'),dict) or not isinstance(r.get('index'),int) or r['index']<0:raise ValueError('Ricetta pezzo pista mancante')
   if o['cuts'] or any(abs(v-1)>1e-8 for v in o['scale']):raise ValueError('Pezzo pista: scala e tagli non supportati, rigenera dalla ricetta')
  if o['type']=='split_piece':
   from ..domain.mechanical import SplitPieceRecipe
   SplitPieceRecipe.model_validate(o.get('split_recipe'))
  if o['type']=='parametric':
   from ..domain.parametric import BodyTimeline
   BodyTimeline.model_validate(o.get('timeline'))
  if not isinstance(o['cuts'],list) or not isinstance(o['visible'],bool):raise ValueError('Operazione non valida')
 from ..domain.face import check_face_links,check_coupling_links
 check_face_links(objects)
 check_coupling_links(objects)
 return objects
