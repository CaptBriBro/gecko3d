"""Draw computed connection endpoints and strip cuts; not physical wire trajectories."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.lines import Line2D
from forma.domain.prototyping import PrototypeRecipe
from forma.services.prototype_geometry import axes,world
ROOT=Path(__file__).parent
report=json.loads((ROOT/'routing-report.json').read_text())
fig,axs=plt.subplots(2,1,figsize=(13,9),layout='constrained')
colors={'breadboard':'#e5e9ec','perfboard':'#d0b680','stripboard':'#c6a16c'}
for ax,stage in zip(axs,['before','after']):
    rec=PrototypeRecipe.model_validate_json((ROOT/f'{stage}.json').read_text()); boards={b.id:b for b in rec.boards}
    for b in boards.values():
        xs,ys=axes(b); m=b.margin
        rect=[(-m,-m),(xs[-1]+m,-m),(xs[-1]+m,ys[-1]+m),(-m,ys[-1]+m)]
        ax.add_patch(Polygon([world(b,*p)[:2] for p in rect],facecolor=colors[b.kind],edgecolor='#62717b',lw=1.2,zorder=1))
        if b.kind=='stripboard':
            for i,y in enumerate(ys):
                for j in range(len(xs)-1):
                    if (i,j) not in b.cuts:
                        pts=[world(b,xs[j],y),world(b,xs[j+1],y)];ax.plot([p[0] for p in pts],[p[1] for p in pts],color='#af7d38',lw=3,zorder=2)
        pts=[world(b,x,y) for x in xs for y in ys];ax.scatter([p[0] for p in pts],[p[1] for p in pts],s=7,c='#4a5560',zorder=3)
        center=world(b,xs[-1]/2,ys[-1]/2); ax.text(center[0],max(p[1] for p in pts)+4,b.id+' · '+b.kind,ha='center',fontsize=10,weight='bold')
        for r,c in b.cuts:
            x=(xs[c]+xs[c+1])/2;y=ys[r];p=world(b,x,y);ax.scatter(p[0],p[1],marker='x',s=90,c='#bc343e',zorder=8,linewidths=2)
    for body in report[stage]['geometry']['bodies']:
        b=boards[body['board']];x0,y0,x1,y1=body['rect'];ax.add_patch(Polygon([world(b,x,y)[:2] for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]],facecolor='#53768c',alpha=.6,edgecolor='#314f63',zorder=4))
    for pin in report[stage]['geometry']['pins']:
        b=boards[pin['board']];xs,ys=axes(b);p=world(b,xs[pin['column']],ys[pin['row']]);ax.scatter(*p[:2],s=30,c='#eaa941',edgecolors='#503916',zorder=6)
    for idx,w in enumerate(rec.wires):
        pts=[]
        for h in [w.first,w.second]:
            b=boards[h.board];xs,ys=axes(b);pts.append(world(b,xs[h.column],ys[h.row]))
        color='#59616d' if idx==0 else {'hybrid_wire':'#2b8a78','solder_bridge':'#b54464','soldered_wire':'#416ba7','jumper':'#2b8a78'}[w.kind]
        ax.plot([p[0] for p in pts],[p[1] for p in pts],ls='-' if w.kind=='solder_bridge' else '--',lw=2.2,c=color,zorder=5)
        ax.scatter([p[0] for p in pts],[p[1] for p in pts],s=23,c=color,zorder=7)
    connected=sum(n['connected'] for n in report[stage]['nets']); errors=len(report[stage]['issues'])
    ax.set_title(f'{"PRIMA" if stage=="before" else "DOPO"}  |  {len(rec.wires)} collegamenti · {connected}/8 reti senza interruzioni · {errors} diagnostiche',loc='left',fontsize=12,weight='bold')
    ax.autoscale();ax.margins(.12);ax.set_aspect('equal');ax.set_xlabel('X (mm)');ax.set_ylabel('Y (mm)');ax.spines[['top','right']].set_visible(False)
fig.legend(handles=[Line2D([0],[0],color=c,linestyle=s,label=l,lw=2) for c,s,l in [('#59616d','--','Collegamento conservato'),('#2b8a78','--','Filo ibrido'),('#b54464','-','Ponte stagno'),('#416ba7','--','Filo saldato')]]+[Line2D([0],[0],color='#bc343e',marker='x',linestyle='none',label='Taglio proposto')],loc='outside lower center',ncol=5,fontsize=9)
fig.suptitle('FORMA MAKER STUDIO  /  Routing multi-basetta\nProiezione XY dei terminali — segmenti indicativi, non percorsi fisici',fontsize=15,weight='bold')
fig.savefig(ROOT/'routing.png',dpi=150,bbox_inches='tight');plt.close(fig)
