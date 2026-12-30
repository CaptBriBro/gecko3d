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
folder=Path('examples/access-demo');folder.mkdir(exist_ok=True)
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
report=[]
for slug,cmd in [('hatch',HatchSettings()),('portal',PortalSettings())]:
    parts,notes=(K.hatch(cmd) if slug=='hatch' else K.portal(cmd));shapes=list(map(K.shape,parts));opened=shapes.copy()
    if slug=='hatch':
        fig=header('Sportellino scorrevole','Apertura 36 × 24  ·  corsa 30,25  ·  guide con doppio labbro')
        opened[1]=opened[1].translate((0,30.25,0))
        panel(fig,[.03,.15,.46,.66],opened,'Aperto · accesso al vano',azim=-65,elev=56);panel(fig,[.51,.15,.46,.66],shapes,'Chiuso · fermo avvitabile',azim=-65,elev=56)
        footer(fig,[('Telaio e guide',colors[0]),('Sportello',colors[1]),('Fermo',colors[2])])
    else:
        fig=header('Portale tra due scatole','Passaggio 24 × 15  ·  cornice cava  ·  innesto 6,75')
        opened[1]=opened[1].translate((20,0,0))
        panel(fig,[.03,.15,.46,.66],opened,'Separato · maschio e femmina',azim=-65,elev=37);panel(fig,[.51,.15,.46,.66],shapes,'Innestato · passaggio interno',azim=-65,elev=50)
        footer(fig,[('Scatola A',colors[0]),('Scatola B',colors[1])])
    fig.savefig(folder/f'{slug}.png');plt.close(fig)
    for p in parts:
        local=TimelineKernel.build(p['timeline']);assert local.isValid()
        for ext in ('stl','step'):cq.exporters.export(local,str(folder/f'{slug}-{p["mechanical_role"]}.{ext}'))
    p=Project(name=slug);r=MechanicalService().execute(p,cmd);p.cad_objects=r.objects;(folder/f'{slug}-project.json').write_text(p.model_dump_json(indent=2))
    report.append(dict(kind=slug,parts=len(parts),interference_mm3=sum(a.intersect(b).Volume() for i,a in enumerate(shapes) for b in shapes[i+1:]),notes=notes))
    print(slug,flush=True)
p=Project(name='Sedi per ferramenta');b=Bridge([], '',p.model_dump(mode='json'));cad=b.install()['cad']
styles=['magnet_round','magnet_rect','pilot','heat_insert','counterbore','nut_trap'];names=['Magnete cilindrico','Magnete rettangolare','Foro pilota','Inserto termico su boss','Lamatura vite','Tasca esagonale dado']
fig=header('Sedi per magneti e ferramenta','Lavorazioni parametriche direttamente su solidi esistenti')
for i,(style,name) in enumerate(zip(styles,names)):
    body=cad.box(24,22,6,location=((i%3)*32,(i//3)*32,3),name=name)
    cad.fastener(body,style=style,diameter=6,length=9,depth=2,boss_height=4 if style=='heat_insert' else 0,boss_diameter=10)
    o=next(v for v in b.export()['objects'] if v['id']==body.id);local=TimelineKernel.build(o['timeline']);assert local.isValid()
    panel(fig,[.04+(i%3)*.31,.48-(i//3)*.36,.27,.34],[local],name,azim=-55,elev=55,cs=[colors[i%3]])
    for ext in ('stl','step'):cq.exporters.export(local,str(folder/f'fastener-{style}.{ext}'))
footer(fig,[]);fig.savefig(folder/'fasteners.png');plt.close(fig)
p.cad_objects=b.export()['objects'];(folder/'fasteners-project.json').write_text(p.model_dump_json(indent=2));(folder/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
print('fasteners',flush=True)
