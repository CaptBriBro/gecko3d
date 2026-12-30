from pathlib import Path
import json, math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).parent
fig,ax=plt.subplots(2,2,figsize=(11,6.8),layout='constrained')
fig.suptitle('Forma Maker Studio · Simulazione lineare RLC\nRisultati numerici effettivi e riferimenti analitici',fontsize=15)
for i,typ in enumerate(['rc','rl']):
 for j,mode in enumerate(['ac','transient']):
    report=json.loads((root/f'{typ}-{mode}-report.json').read_text());xs=[s['x'] for s in report['samples']];v=[next(n['voltage_v'] for n in s['voltages'] if n['net_id']=='OUT') for s in report['samples']]
    if mode=='ac':
        ys=[abs(complex(z['real'],z['imag'])) for z in v];exact=[abs((1 if typ=='rc' else 1j*2*math.pi*f*.001)/(1+1j*2*math.pi*f*.001)) for f in xs]
        label='Frequenza (Hz)';ylabel='Ampiezza |V| (V)'
    else:
        ys=v;exact=[10*((1-math.exp(-t/.001)) if typ=='rc' else math.exp(-t/.001)) for t in xs];xs=[t*1000 for t in xs];label='Tempo (ms)';ylabel='Tensione (V)'
    a=ax[i,j];a.plot(xs,ys,label='Solver Forma');a.plot(xs,exact,'--',label='Analitico',alpha=.8);a.set_title(f'{typ.upper()} · {mode.upper()}');a.set_xlabel(label);a.set_ylabel(ylabel);a.grid(alpha=.22);a.legend(fontsize=8)
fig.savefig(root/'rlc-results.png',dpi=150)
