from pathlib import Path
import json
import cadquery as cq
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.colors import to_rgb
from forma.cad.access import AccessKernel as K
from forma.cad.parametric import TimelineKernel
from forma.cad.geometry import transform
from forma.domain.access import HatchSettings,PortalSettings
from forma.domain.models import Project
from forma.services.mechanical import MechanicalService
from forma.cad.bpy_bridge import Bridge
folder=Path('examples/face-demo');folder.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':'#eaf1f5','axes.facecolor':'#182731','figure.facecolor':'#182731'})
colors=['#64c8b3','#9cbce3','#e5b870']
def mesh(ax,shape,colour):
    vertices, triangles=shape.tessellate(.09,.15)
    v=np.array([p.toTuple() for p in vertices]);faces=v[np.array(triangles)]
    normals=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0]);n=np.linalg.norm(normals,axis=1);normals=normals/np.maximum(n[:,None],1e-10)
    sun=np.array([-.45,-.65,.85]);sun/=np.linalg.norm(sun)
    light=.48+.52*np.clip(normals@sun,0,1)
    c=np.clip(np.array(to_rgb(colour))[None,:]*light[:,None]+.055,0,1)
    ax.add_collection3d(Poly3DCollection(faces,facecolors=c,edgecolors='none',linewidths=0,antialiased=False))
def panel(fig,rect,shapes,caption,azim=-56,elev=35,cs=colors):
    ax=fig.add_axes(rect,projection='3d');bbs=[s.BoundingBox() for s in shapes]
    lo=np.array([min(getattr(b,a+'min') for b in bbs) for a in 'xyz']);hi=np.array([max(getattr(b,a+'max') for b in bbs) for a in 'xyz']);dim=hi-lo;pad=3
    for s,c in zip(shapes,cs):mesh(ax,s,c)
    ax.set_xlim(lo[0]-pad,hi[0]+pad);ax.set_ylim(lo[1]-pad,hi[1]+pad);ax.set_zlim(lo[2]-pad,hi[2]+pad);ax.set_box_aspect(dim+2*pad,zoom=1.13);ax.view_init(elev=elev,azim=azim);ax.set_proj_type('ortho');ax.set_axis_off()
    fig.text(rect[0]+rect[2]/2,rect[1]-.015,caption,ha='center',size=12,weight='medium')
def header(title,sub):
    fig=plt.figure(figsize=(11,5.5),dpi=150);fig.text(.045,.92,title,size=24,weight='bold');fig.text(.046,.86,sub,size=12,color='#b5c9d6');return fig
def footer(fig,legend):
    for i,(label,color) in enumerate(legend):fig.text(.046+i*.19,.035,label,color=color,weight='bold',size=10)
    fig.text(.95,.035,'Geometria CAD effettiva · quote in mm',ha='right',color='#b5c9d6',size=9)
from copy import deepcopy
from math import pi
from forma.cad.geometry import solid
from forma.services.interference import InterferenceService

def scene(name):
    p=Project(name=name);b=Bridge([], '',p.model_dump(mode='json'));return b,b.install()['cad'],p

def geometry(objects):
    byid={o['id']:o for o in objects};cache={};return [solid(o,byid,cache) for o in objects]

def export(slug,objects,p):
    p.cad_objects=objects;(folder/f'{slug}-project.json').write_text(p.model_dump_json(indent=2))
    for i,shape in enumerate(geometry(objects)):
        assert shape.isValid() and len(shape.Solids())==1
        for ext in ('stl','step'):cq.exporters.export(shape,str(folder/f'{slug}-{i+1}.{ext}'))
    return InterferenceService().check(objects).model_dump(mode='json')

b,cad,p=scene('Sportello su parete verticale');a=cad.box(4,100,80,location=(2,0,40),name='Parete verticale')
cad.face_hatch(a,point=(4,0,40),normal=(1,0,0),x_dir=(0,0,1));fid=cad.face_features(a)[0]['id']
closed=deepcopy(b.export()['objects']);cad.update_face_feature(a,fid,layout='open');opened=deepcopy(b.export()['objects']);a.rotation_euler=(0,pi/4,0);a.location=(0,0,36);tilted=deepcopy(b.export()['objects'])
fig=header('Sportellino su una faccia orientata','Il supporto cambia posa; pannello e fermo seguono la stessa ricetta.')
for i,(objs,title,azim,elev) in enumerate([(closed,'Parete verticale · chiuso',18,12),(opened,'Parete verticale · aperto',18,12),(tilted,'Supporto inclinato · aperto',18,30)]):
    panel(fig,[.02+i*.33,.19,.32,.61],geometry(objs),title,azim=azim,elev=elev,cs=colors)
footer(fig,[('Supporto e guide',colors[0]),('Pannello',colors[1]),('Fermo',colors[2])]);fig.savefig(folder/'hatch.png');plt.close(fig)
reports={'hatch_closed':export('hatch-closed',closed,p),'hatch_open':export('hatch-open',opened,p),'hatch_tilted':export('hatch-tilted',tilted,p)}
print('hatch exported',flush=True)

b,cad,p=scene('Lavorazioni orientate')
a=cad.box(30,25,12,location=(0,0,6),name='Sede magnete sulla parete');cad.face_fastener(a,point=(15,0,6),normal=(1,0,0),diameter=5,depth=2)
second=cad.parametric(profile={'kind':'polygon','points':[[-20,-20],[20,-20],[20,0],[0,20],[-20,20]]},height=20,location=(65,0,0),name='Tasca su piano inclinato')
cad.face_opening(second,point=(75,10,10),normal=(2**-.5,2**-.5,0),x_dir=(0,0,1),width=10,length=12,depth=3,through=False)
third=cad.parametric(profile={'kind':'rectangle','width':40,'length':48},height=32,features=[{'kind':'box_cut','width':32,'length':40,'height':30,'z':4}],location=(130,0,0),name='Scatola con passaggio laterale')
cad.face_opening(third,point=(150,0,16),normal=(1,0,0),x_dir=(0,1,0),width=20,length=14,depth=4)
objs=deepcopy(b.export()['objects']);ss=geometry(objs)
fig=header('Sedi e aperture su facce piane','Superfici laterali, oblique e pareti di contenitori esistenti.')
for i,(s,title,azim,elev) in enumerate(zip(ss,['Sede magnete · lato +X','Scasso · piano obliquo','Apertura · parete 4 mm'],[22,45,22],[22,28,30])):
    panel(fig,[.02+i*.33,.19,.32,.61],[s],title,azim=azim,elev=elev,cs=[colors[i]])
footer(fig,[]);fig.savefig(folder/'machining.png');plt.close(fig)
reports['machining']=export('machining',objs,p)
(folder/'report.json').write_text(json.dumps(reports,indent=2,ensure_ascii=False));print('machining exported',flush=True)
# Real enclosure rather than an isolated wall: mount on a pre-existing hollow shell.
b,cad,p=scene('Scatola con sportello laterale');shell=cad.parametric(profile={'kind':'rectangle','width':55,'length':100},height=80,features=[{'kind':'box_cut','width':47,'length':92,'height':78,'z':4}],name='Scatola esistente')
cad.face_hatch(shell,point=(27.5,0,40),normal=(1,0,0),x_dir=(0,0,1));fid=cad.face_features(shell)[0]['id'];closed=deepcopy(b.export()['objects']);cad.update_face_feature(shell,fid,layout='open');opened=deepcopy(b.export()['objects'])
reports['box_closed']=export('box-closed',closed,p);reports['box_open']=export('box-open',opened,p)
(folder/'report.json').write_text(json.dumps(reports,indent=2,ensure_ascii=False));print('box hatch exported',flush=True)
