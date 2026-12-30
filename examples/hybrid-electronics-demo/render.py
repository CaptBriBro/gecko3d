"""Render actual nominal geometry and routed copper. Dotted wires are NOT paths."""
import json, math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
root=Path(__file__).parent
q=json.loads((root/'proposal.json').read_text());r=q['recipe'];g=q['after']['geometry'];p=json.loads((root/'project.json').read_text())
fig,ax=plt.subplots(figsize=(13,5.3),layout='constrained');fig.suptitle('FORMA MAKER STUDIO  /  HYBRID ELECTRONICS\nPCB, breadboard, millefori e modulo · geometria e connessioni calcolate',fontsize=15,fontweight='bold')
points={};specs={b['id']:b for b in r['boards']};specs.update({b['id']:b for b in r['carriers']});cs={b['id']:b for b in q['carriers']}
colors={'breadboard':'#e3e7e9','perfboard':'#bca174','stripboard':'#bca174','pcb':'#34785b','module':'#477ba2'}
def xy(b,x,y):
    a=math.radians(b['rotation']);o=b['origin'];return o[0]+x*math.cos(a)-y*math.sin(a),o[1]+x*math.sin(a)+y*math.cos(a)
for b in g['boards']:
    id=b['id'];kind=specs[id]['kind'];x,y,_,x1,y1,_=b['bounds'];ax.add_patch(Rectangle((x,y),x1-x,y1-y,fc=colors[kind],ec='#465762',lw=1.2,zorder=1));ax.text((x+x1)/2,y1+2,f'{id} · {kind}',ha='center',fontsize=10,fontweight='bold')
    if 'terminals' in b:
        for t in b['terminals']:
            tx,ty,_=t['position'];points[id,0,t['column']]=(tx,ty);ax.scatter(tx,ty,s=40,marker='o' if t['mode']!='internal' else 's',facecolor='#f6c55b' if t['mode']!='internal' else '#dce4e6',edgecolor='#333',zorder=5);ax.text(tx,ty-1.6,str(t['column']),ha='center',va='top',fontsize=8)
        plan=cs[id]['layout']
        if plan:
            for edge in plan['connections']:
                for seg in edge['copper']:
                    pp=[xy(b,*v) for v in seg['points']];ax.plot(*zip(*pp),c='#e7c96b' if seg['layer']=='F.Cu' else '#88bddd',lw=3,zorder=2)
                for vx,vy in edge['vias']:ax.scatter(*xy(b,vx,vy),s=18,fc='#e7c96b',ec='#333',zorder=4)
    else:
        for row,yy in enumerate(b['y_positions']):
            for col,xx in enumerate(b['x_positions']):
                point=xy(b,xx,yy);points[id,row,col]=point;ax.scatter(*point,s=10,c='#52636d',zorder=2)
for pin in g['pins']:
    point=points[pin['board'],pin['row'],pin['column']];ax.scatter(*point,s=25,fc='#f5cb6b',ec='#5e4929',zorder=6);ax.annotate(pin['instance_id'],point,xytext=(0,5),textcoords='offset points',ha='center',fontsize=7,zorder=7)
for a in q['added']:
    w=a['wire'];ends=[points[h['board'],h['row'],h['column']] for h in (w['first'],w['second'])];ax.plot(*zip(*ends),c='#c55340' if a['net_id']=='n1' else '#4c86b8',lw=1.7,ls='--',zorder=3)
ax.set_aspect('equal');ax.autoscale_view();ax.margins(.08,.38);ax.set_xlabel('X (mm)');ax.set_ylabel('Y (mm)');ax.spines[['top','right']].set_visible(False);ax.grid(alpha=.12);ax.legend(handles=[Line2D([0],[0],color='#e7c96b',lw=3,label='Rame PCB F.Cu'),Line2D([0],[0],color='#c55340',ls='--',label='Fili nominali SIG'),Line2D([0],[0],color='#4c86b8',ls='--',label='Fili nominali GND')],loc='upper center',bbox_to_anchor=(.5,-.2),ncol=3,frameon=False)
fig.text(.5,.015,'Esempio sintetico · i segmenti tratteggiati indicano connessioni, non percorsi fisici dei cavi.',ha='center',fontsize=9);fig.savefig(root/'hybrid-routing.png',dpi=155)
