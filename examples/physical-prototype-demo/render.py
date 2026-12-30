import json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from pathlib import Path
root=Path(__file__).parent
g=json.loads((root/'report.json').read_text())['geometry']
fig,axs=plt.subplots(2,3,figsize=(12,7),layout='constrained')
fig.suptitle('Forma Maker Studio · Physical Electronics Designer\nPosizionamento nominale ricavato dal report del backend',fontsize=15,fontweight='bold')
for j,b in enumerate(g['boards']):
    for i,side in enumerate(('top','bottom')):
        ax=axs[i,j];x0,y0,x1,y1=b['rect']; px=lambda x: x if side=='top' else x0+x1-x
        ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,facecolor=['#e4e9ec','#bba174','#c1ab84'][j],edgecolor='#647381',lw=1))
        if b['kind']=='stripboard' and side=='bottom':
            for y in b['y_positions']:ax.plot([x0+1,x1-1],[y,y],c='#c18739',lw=5,zorder=1)
        for y in b['y_positions']:
            ax.scatter([px(x) for x in b['x_positions']],[y]*len(b['x_positions']),s=9,c='#43505c',zorder=2)
        for body in g['bodies']:
            if body['board']!=b['id'] or body['side']!=side:continue
            a,c,d,e=body['rect'];ax.add_patch(Rectangle((min(px(a),px(d)),c),d-a,e-c,facecolor='#447da7',edgecolor='#305574',alpha=.8,zorder=3));ax.text(px((a+d)/2),(c+e)/2,body['label'],ha='center',va='center',color='white',fontsize=8,zorder=4)
        for p in g['pins']:
            if p['board']!=b['id']:continue
            x,y=px(b['x_positions'][p['column']]),b['y_positions'][p['row']];ax.scatter([x],[y],s=40,c='#f5b946',edgecolors='#825c2b',zorder=5);ax.text(x+.5,y+.65,p['pin'],fontsize=7,zorder=6)
        ax.set_title(f"{b['id']} · {['breadboard','millefori','stripboard'][j]}\n{'lato componenti' if side=='top' else 'lato inferiore specchiato'}",fontsize=10)
        ax.set_aspect('equal');ax.set_xlim(x0-1,x1+1);ax.set_ylim(y1+1,y0-1);ax.set_xlabel('mm');ax.set_ylabel('mm');ax.spines[['top','right']].set_visible(False)
fig.savefig(root/'placement.png',dpi=150)
