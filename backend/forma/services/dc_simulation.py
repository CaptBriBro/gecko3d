"""Linear DC operating point (MNA); safe SPICE deck generation, no raw SPICE execution."""
from collections import defaultdict
import numpy as np
from ..domain.models import Project
from ..domain.production import DCRecipe


def simulate_dc(project: Project, recipe: DCRecipe):
    p=Project.model_validate(project.model_dump());r=DCRecipe.model_validate(recipe.model_dump())
    instances={i.id:i for i in p.instances};comps={c.id:c for c in p.components};nets={n.id:n for n in p.nets}
    if r.ground_net_id not in nets:raise ValueError('Rete di riferimento 0 inesistente')
    if set(instances)!={e.instance_id for e in r.elements}:raise ValueError('Modellare esplicitamente tutte le istanze: solo bipoli R, V, I')
    node_ids=sorted(set(nets)-{r.ground_net_id});node={n:i for i,n in enumerate(node_ids)}
    if len(node_ids)>400:raise ValueError('Massimo 400 nodi non di riferimento')
    names={r.ground_net_id:'0',**{n:f'n{i+1}' for i,n in enumerate(node_ids)}}
    pin_net={(e.instance_id,e.pin):n.id for n in p.nets for e in n.endpoints}
    entries=[];adj=defaultdict(set);vcount=0
    for e in sorted(r.elements,key=lambda e:e.instance_id):
        i=instances[e.instance_id];pins={q.number for q in comps[i.component_id].pins}
        if pins!={e.positive_pin,e.negative_pin}:raise ValueError('Bipolo: mappare esattamente i due pin dichiarati')
        try:a,b=(pin_net[e.instance_id,k] for k in (e.positive_pin,e.negative_pin))
        except KeyError:raise ValueError('Pin del modello DC non collegato') from None
        if a==b:raise ValueError('Bipolo cortocircuitato: entrambi i pin sulla stessa rete')
        if e.kind!='current':adj[a].add(b);adj[b].add(a)
        idx=vcount if e.kind=='voltage' else None
        if idx is not None:vcount+=1
        entries.append((e,a,b,idx))
    reached={r.ground_net_id};pending=list(reached)
    while pending:
        for n in adj[pending.pop()]-reached:reached.add(n);pending.append(n)
    if reached!=set(nets):raise ValueError('Nodi flottanti senza percorso resistivo o sorgente di tensione verso il riferimento')
    N=len(node_ids);A=np.zeros((N+vcount,N+vcount));z=np.zeros(N+vcount)
    def incidence(a,b):
        q=np.zeros(N)
        if a in node:q[node[a]]=1
        if b in node:q[node[b]]=-1
        return q
    deck=['Forma Maker Studio - linear DC model']
    for i,(e,a,b,idx) in enumerate(entries,1):
        q=incidence(a,b)
        if e.kind=='resistor':A[:N,:N]+=np.outer(q,q)/e.value;prefix='R'
        elif e.kind=='current':z[:N]-=q*e.value;prefix='I'
        else:A[:N,N+idx]=q;A[N+idx,:N]=q;z[N+idx]=e.value;prefix='V'
        deck.append(f'{prefix}{i} {names[a]} {names[b]} {e.value:.17g}')
    try:
        # Row equilibration avoids false conditioning failures from units alone.
        scales=np.max(np.abs(A),axis=1)
        if np.any(scales==0):raise np.linalg.LinAlgError('zero row')
        scaled=A/scales[:,None];condition=float(np.linalg.cond(scaled))
        if not np.isfinite(condition) or condition>1e12:raise np.linalg.LinAlgError('ill-conditioned')
        x=np.linalg.solve(scaled,z/scales)
    except np.linalg.LinAlgError:raise ValueError('Sistema DC singolare o mal condizionato: verificare sorgenti e connessioni') from None
    if not np.all(np.isfinite(x)):raise ValueError('Risultato non finito')
    residual=float(np.max(np.abs(scaled@x-z/scales)))
    if residual>1e-8*max(1.,float(np.max(np.abs(z/scales)))):raise ValueError('Residuo numerico eccessivo')
    volt={r.ground_net_id:0.,**{n:float(x[j]) for n,j in node.items()}}
    out=[]
    for i,(e,a,b,idx) in enumerate(entries,1):
        v=volt[a]-volt[b]
        current=v/e.value if e.kind=='resistor' else e.value if e.kind=='current' else float(x[N+idx])
        out.append(dict(instance_id=e.instance_id,label=instances[e.instance_id].label,spice_name={'resistor':'R','voltage':'V','current':'I'}[e.kind]+str(i),kind=e.kind,voltage_v=v,current_a=current,power_w=v*current))
    if any(not np.isfinite(v) for e in out for v in (e['voltage_v'],e['current_a'],e['power_w'])):raise ValueError('Potenza o corrente non finita')
    return dict(engine='numpy-mna-linear-dc',nodes=[dict(net_id=n,name=nets[n].name,spice_node=names[n],voltage_v=volt[n]) for n in [r.ground_net_id,*node_ids]],elements=out,residual=residual,condition=condition,power_balance_w=sum(e['power_w'] for e in out),spice='\n'.join(deck+['.op','.end','']),note='Modelli ideali R/V/I dichiarati, regime DC; nessun semiconduttore, transitorio o parassita. Correnti positive da + a −, potenza positiva assorbita. File SPICE esportabile; ngspice non eseguito.')
