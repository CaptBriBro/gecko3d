from pathlib import Path
import json
import cadquery as cq
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.colors import to_rgb
from forma.cad.closures import ClosureKernel
from forma.cad.parametric import TimelineKernel
from forma.cad.geometry import transform
from forma.domain.mechanical import BoxClosureSettings
from forma.domain.models import Project
from forma.services.mechanical import MechanicalService
folder=Path('examples/closure-demo');folder.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':'#eaf1f5','axes.facecolor':'#182731','figure.facecolor':'#182731'})
colors=['#64c8b3','#9cbce3','#e5b870']
def mesh(ax,shape,colour):
    vertices, triangles=shape.tessellate(.12,.2)
    v=np.array([p.toTuple() for p in vertices]);faces=v[np.array(triangles)]
    normals=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0]);n=np.linalg.norm(normals,axis=1);normals=normals/np.maximum(n[:,None],1e-10)
    sun=np.array([-.45,-.65,.85]);sun/=np.linalg.norm(sun)
    light=.5+.5*np.clip(normals@sun,0,1)
    c=np.clip(np.array(to_rgb(colour))[None,:]*light[:,None]+.055,0,1)
    ax.add_collection3d(Poly3DCollection(faces,facecolors=c,edgecolors='none',linewidths=0,antialiased=False))
def panel(fig,rect,shapes,caption,azim=-56,elev=26):
    ax=fig.add_axes(rect,projection='3d');bbs=[s.BoundingBox() for s in shapes]
    lo=np.array([min(getattr(b,a+'min') for b in bbs) for a in 'xyz']);hi=np.array([max(getattr(b,a+'max') for b in bbs) for a in 'xyz']);dim=hi-lo;pad=3
    for s,c in zip(shapes,colors):mesh(ax,s,c)
    ax.set_xlim(lo[0]-pad,hi[0]+pad);ax.set_ylim(lo[1]-pad,hi[1]+pad);ax.set_zlim(lo[2]-pad,hi[2]+pad);ax.set_box_aspect(dim+2*pad,zoom=1.15);ax.view_init(elev=elev,azim=azim);ax.set_proj_type('ortho');ax.set_axis_off()
    fig.text(rect[0]+rect[2]/2,rect[1]-.015,caption,ha='center',size=12,weight='medium')
labels={'snap':('01  Chiusura a scatto','Due linguette con gancio a rampa e sedi laterali','Vista separata · linguette solidali al coperchio','Chiuso · ganci nelle sedi'), 'hinge':('02  Cerniera con perno','Tre nocche alternate e perno stampabile separato','Aperto a 75°','Chiuso · perno montato'), 'recess':('03  Coperchio incassato','Scasso per battuta perimetrale e presa per le dita','Coperchio sollevato · battuta visibile','Chiuso · coperchio a filo'), 'slide':('04  Coperchio scorrevole','Due guide laterali con labbri e arresto posteriore','Estrazione parziale lungo Y','Chiuso · coperchio nelle guide')}
report=[]
for style,(title,sub,left,right) in labels.items():
    settings=BoxClosureSettings(style=style,layout='assembly');parts,notes=ClosureKernel.generate(settings)
    shapes=[transform(TimelineKernel.build(p['timeline']),{**p,**p['assembly_pose']}) for p in parts]
    opened=shapes.copy()
    if style=='hinge':opened[1]=shapes[1].rotate((0,25.5,24),(1,25.5,24),-75)
    elif style=='slide':opened[1]=shapes[1].translate((0,-28,0))
    else:opened[1]=shapes[1].translate((0,0,18))
    fig=plt.figure(figsize=(11,5.5),dpi=140)
    fig.text(.045,.92,title,size=24,weight='bold');fig.text(.046,.86,sub,size=12,color='#b5c9d6')
    panel(fig,[.03,.15,.46,.66],opened,left,azim=-50 if style!='hinge' else 125,elev=31)
    panel(fig,[.51,.15,.46,.66],shapes,right,azim=-50 if style!='hinge' else 125,elev=31)
    fig.text(.046,.035,'Corpo',color=colors[0],weight='bold');fig.text(.135,.035,'Coperchio',color=colors[1],weight='bold')
    if style=='hinge':fig.text(.26,.035,'Perno',color=colors[2],weight='bold')
    fig.text(.95,.035,'Geometria CAD effettiva · 60 × 44 mm · gioco 0,25 mm',ha='right',color='#b5c9d6',size=9)
    fig.savefig(folder/f'{style}.png',facecolor=fig.get_facecolor());plt.close(fig)
    for p,s in zip(parts,shapes):
        role=p['mechanical_role'];local=TimelineKernel.build(p['timeline']);assert local.isValid()
        for ext in ('stl','step'):cq.exporters.export(local,str(folder/f'{style}-{role}.{ext}'))
    r=MechanicalService().execute(Project(name=title),settings)
    project=Project(name=title,cad_objects=r.objects);(folder/f'{style}-project.json').write_text(project.model_dump_json(indent=2))
    report.append(dict(style=style,parts=len(parts),interference_mm3=sum(a.intersect(b).Volume() for i,a in enumerate(shapes) for b in shapes[i+1:]),notes=notes))
    print(style,flush=True)
(folder/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
