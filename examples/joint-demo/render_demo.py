from pathlib import Path
import json, math, sys
import cadquery as cq
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.colors import to_rgb
from forma.domain.models import Project
from forma.services.cad import CadService
from forma.cad.parametric import TimelineKernel

folder=Path('examples/joint-demo');p=Project(name='Smart Joint · printable examples')
run=CadService().script([], '', (folder/'printable_joints.py').read_text(), p)
p=Project.model_validate(run.get('project') or {**p.model_dump(mode='json'),'cad_objects':run['objects']})
if len(p.cad_objects)!=8: raise RuntimeError(f'unexpected objects {len(p.cad_objects)}')
report=[]
for i,kind in enumerate(('peg','screw','tongue','trapezoid')):
    a,b=p.cad_objects[2*i:2*i+2];a['color']='#399c8b';b['color']='#729ac3'
    sa,sb=[TimelineKernel.build(o['timeline']) for o in (a,b)]
    assert sa.isValid() and sb.isValid() and len(sa.Solids())==len(sb.Solids())==1
    vol=sa.intersect(sb.translate((0,0,8))).Volume();assert vol<1e-5
    for part,shape in [('lower',sa),('upper',sb)]:
        for ext in ('stl','step'):cq.exporters.export(shape,str(folder/f'{kind}-{part}.{ext}'))
    report.append(dict(kind=kind,interference_mm3=vol,lower_volume_mm3=sa.Volume(),upper_volume_mm3=sb.Volume(),joint_id=next(iter(a['joint_recipes']))))
(folder/'project.json').write_text(p.model_dump_json(indent=2))
(folder/'report.json').write_text(json.dumps(report,indent=2))

# Actual tessellated B-reps; upper piece is flipped for inspection of its underside.
def mesh(ax,shape,colour):
    vertices, triangles=shape.tessellate(.09,.15)
    v=np.array([p.toTuple() for p in vertices]);t=np.array(triangles);faces=v[t]
    normals=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0]);n=np.linalg.norm(normals,axis=1);normals=normals/np.maximum(n[:,None],1e-10)
    sun=np.array([-.45,-.65,.85]);sun/=np.linalg.norm(sun)
    light=.48+.52*np.clip(normals@sun,0,1)
    colors=np.clip(np.array(to_rgb(colour))[None,:]*light[:,None]+.07,0,1)
    collection=Poly3DCollection(faces,facecolors=colors,edgecolors='none',linewidths=0,antialiased=False)
    ax.add_collection3d(collection)

def pair(ax,a,b):
    mesh(ax,a,'#61c4b1');mesh(ax,b.rotate((0,0,0),(1,0,0),180).translate((42,0,8)),'#9cb9de')
    ax.set_xlim(-19,61);ax.set_ylim(-17,17);ax.set_zlim(-1,15);ax.set_box_aspect((80,34,25),zoom=1.24);ax.view_init(elev=41,azim=-66);ax.set_proj_type('ortho');ax.set_axis_off()

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'text.color':'#e6edf2','axes.facecolor':'#192631','figure.facecolor':'#192631'})
fig=plt.figure(figsize=(12,8),dpi=150)
fig.text(.045,.94,'Smart Joint Studio',size=25,weight='bold',color='#e9f1f5');fig.text(.046,.89,'Quattro coppie geometriche · parte B capovolta per mostrare la sede',size=12,color='#a5baca')
for i,(kind,label,sub) in enumerate([('peg','01  Perno e sede','Ø 5 mm · profondità 4 mm'),('screw','02  Vite','Foro pilota + passante · Ø nominale 4 mm'),('tongue','03  Incastro rettangolare','13 × 7 mm · profondità 4 mm'),('trapezoid','04  Incastro trapezoidale','13 × 8 mm · rapporto 0,55 · rotazione 20°')]):
    col=i%2; row=i//2; ax=fig.add_axes([.045+col*.48,.44-row*.39,.43,.32],projection='3d');a,b=[TimelineKernel.build(o['timeline']) for o in p.cad_objects[2*i:2*i+2]];pair(ax,a,b)
    fig.text(.06+col*.48,.82-row*.39,label,size=15,weight='bold');fig.text(.06+col*.48,.789-row*.39,sub,size=10,color='#a5baca')
fig.text(.045,.033,'A  Corpo inferiore',color='#61c4b1',size=11,weight='bold');fig.text(.23,.033,'B  Corpo superiore (vista dal fondo)',color='#9cb9de',size=11,weight='bold');fig.text(.95,.033,'Geometrie B-rep · gioco 0,25 mm/lato',ha='right',color='#a5baca',size=10)
fig.savefig(folder/'preview.png',facecolor=fig.get_facecolor());plt.close(fig)
# A cutaway for actual nominal assembled keyed joint. Cut both parts at y=0 to show internal cavity.
a,b=[TimelineKernel.build(o['timeline']) for o in p.cad_objects[4:6]]
fig=plt.figure(figsize=(11,4.7),dpi=150);fig.subplots_adjust(left=.02,right=.98,bottom=.07,top=.77,wspace=.05)
fig.text(.05,.91,'Incastro rettangolare: prima e dopo il montaggio',size=20,weight='bold');fig.text(.05,.85,'Sezione B-rep reale · nessuna compenetrazione nel montaggio nominale',size=11,color='#a5baca')
clip=cq.Workplane('XY').box(100,50,100).translate((0,25,0)).val()
for i,z in enumerate([14,8]):
    ax=fig.add_subplot(1,2,i+1,projection='3d');mesh(ax,a.intersect(clip),'#61c4b1');mesh(ax,b.translate((0,0,z)).intersect(clip),'#9cb9de');ax.set_xlim(-19,19);ax.set_ylim(-3,15);ax.set_zlim(-1,24);ax.set_box_aspect((38,18,25));ax.view_init(elev=17,azim=-70);ax.set_proj_type('ortho');ax.set_axis_off();ax.set_title('Separati' if i==0 else 'Accoppiati',fontsize=13,color='#e6edf2',pad=8)
fig.savefig(folder/'section.png',facecolor=fig.get_facecolor());plt.close(fig)
print(json.dumps(report,indent=2));print('rendered and exported',len(p.cad_objects))
