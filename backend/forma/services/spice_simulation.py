"""Linear MNA in SI units. AC phasors and backward Euler from zero energy.
Nonlinear devices: explicit deck export, never claim a numerical result.
"""
from math import pi
import numpy as np
from scipy.linalg import lu_factor,lu_solve
from ..domain.models import Project
from ..domain.spice import SpiceRecipe

NONLINEAR={'diode','npn','pnp'}
PREFIX={'resistor':'R','capacitor':'C','inductor':'L','voltage':'V','current':'I','diode':'D','npn':'Q','pnp':'Q'}


def compile_model(project,recipe):
    p=Project.model_validate(project.model_dump());r=SpiceRecipe.model_validate(recipe.model_dump())
    instances={i.id:i for i in p.instances};comps={c.id:c for c in p.components};nets={n.id:n for n in p.nets}
    if r.ground_net_id not in nets:raise ValueError('Rete di riferimento inesistente')
    if set(instances)!={e.instance_id for e in r.elements}:raise ValueError('Modellare tutte le istanze')
    ids=sorted(set(nets)-{r.ground_net_id});node={n:i for i,n in enumerate(ids)}
    if len(ids)>200:raise ValueError('Massimo 200 nodi')
    names={r.ground_net_id:'0',**{n:f'n{i+1}' for i,n in enumerate(ids)}}
    pin_net={(e.instance_id,e.pin):n.id for n in p.nets for e in n.endpoints}
    entries=[];deck=['Forma Maker Studio - explicit circuit model'];models=[]
    for i,e in enumerate(sorted(r.elements,key=lambda e:e.instance_id),1):
        pins=[e.positive_pin,e.negative_pin]+([e.base_pin] if e.base_pin is not None else [])
        if set(pins)!={q.number for q in comps[instances[e.instance_id].component_id].pins}:raise ValueError('Mappatura pin non completa')
        try: ends=[pin_net[e.instance_id,k] for k in pins]
        except KeyError:raise ValueError('Pin del modello non collegato') from None
        if len(set(ends))!=len(ends):raise ValueError('Terminali sulla stessa rete: modello non supportato')
        name=PREFIX[e.kind]+str(i);a,b=ends[:2];line=f'{name} {names[a]} {names[b]}'
        if e.kind=='diode':
            line+=f' M{i}';models.append(f'.model M{i} D(IS={e.value:.17g} N={e.emission:.17g})')
        elif e.kind in ('npn','pnp'):
            line=f'{name} {names[a]} {names[ends[2]]} {names[b]} M{i}';models.append(f'.model M{i} {e.kind.upper()}(IS={e.value:.17g} BF={e.beta:.17g})')
        elif e.kind in ('voltage','current'):
            line+=f' DC {e.value:.17g} AC {e.ac_magnitude:.17g} {e.ac_phase_deg:.17g}'
        else:line+=f' {e.value:.17g}'
        deck.append(line);q=np.zeros(len(ids))
        if a in node:q[node[a]]=1
        if b in node:q[node[b]]=-1
        entries.append((e,a,b,q,name))
    # Use linear sweep exactly matching local samples. Transient external uses UIC.
    directive={'dc':'.op','ac':f'.ac lin {r.steps} {r.f_start:.17g} {r.f_stop:.17g}','transient':f'.tran {r.dt:.17g} {r.dt*r.steps:.17g} 0 {r.dt:.17g} uic'}[r.analysis]
    return p,r,ids,names,entries,'\n'.join(deck+models+[directive,'.end',''])


def export_spice(project: Project, recipe: SpiceRecipe):
    return compile_model(project,recipe)[-1]


def simulate_spice(project: Project, recipe: SpiceRecipe):
    p,r,ids,names,entries,deck=compile_model(project,recipe)
    if any(e.kind in NONLINEAR for e,*_ in entries):
        raise ValueError('Diodi e BJT richiedono simulatore esterno; esportare il deck SPICE')
    n=len(ids); branches=[i for i,(e,*_) in enumerate(entries) if e.kind in ('voltage','inductor')];bi={i:n+j for j,i in enumerate(branches)};size=n+len(branches)
    if r.steps*size**3>600_000_000 and r.analysis=='ac':raise ValueError('Budget calcolo AC superato: ridurre campioni o nodi')
    # G*x + C*dx/dt = z. Inductor branch equation v - L*di/dt = 0.
    G=np.zeros((size,size));C=np.zeros_like(G);dc=np.zeros(size);ac=np.zeros(size,dtype=complex)
    for i,(e,a,b,q,name) in enumerate(entries):
        if e.kind=='resistor':G[:n,:n]+=np.outer(q,q)/e.value
        elif e.kind=='capacitor':C[:n,:n]+=np.outer(q,q)*e.value
        elif e.kind in ('voltage','inductor'):
            j=bi[i];G[:n,j]=q;G[j,:n]=q
            if e.kind=='inductor':C[j,j]=-e.value
            else:dc[j]=e.value;ac[j]=e.ac_magnitude*np.exp(1j*e.ac_phase_deg*pi/180)
        else:dc[:n]-=q*e.value;ac[:n]-=q*e.ac_magnitude*np.exp(1j*e.ac_phase_deg*pi/180)
    def factor(A):
        scales=np.max(np.abs(A),axis=1)
        if np.any(scales==0):raise ValueError('Sistema singolare o nodo flottante')
        scaled=A/scales[:,None];condition=float(np.linalg.cond(scaled))
        if not np.isfinite(condition) or condition>1e12:raise ValueError('Sistema singolare o mal condizionato')
        return lu_factor(scaled),scales,scaled,condition
    def solve(f,z):
        lu,s,A,cond=f;x=lu_solve(lu,z/s);res=float(np.max(np.abs(A@x-z/s)))
        if not np.all(np.isfinite(x)) or res>1e-8*max(1.,float(np.max(np.abs(z/s)))):raise ValueError('Residuo numerico eccessivo')
        return x,res,cond
    axis=[0.] if r.analysis=='dc' else np.linspace(r.f_start,r.f_stop,r.steps).tolist() if r.analysis=='ac' else [r.dt*(j+1) for j in range(r.steps)]
    samples=[];previous=np.zeros(size);max_res=0.;max_cond=0.;net_ids=[r.ground_net_id,*ids]
    # Reuse factorization for transient fixed time step.
    f=factor(G+C/r.dt) if r.analysis=='transient' else factor(G) if r.analysis=='dc' else None
    def scalar(z):
        if not np.isfinite(z):raise ValueError('Valore non finito')
        return dict(real=float(z.real),imag=float(z.imag)) if r.analysis=='ac' else float(z)
    for t in axis:
        if r.analysis=='ac':x,res,cond=solve(factor(G+1j*2*pi*t*C),ac)
        elif r.analysis=='transient':x,res,cond=solve(f,dc+C@previous/r.dt)
        else:x,res,cond=solve(f,dc)
        max_res=max(max_res,res);max_cond=max(max_cond,cond)
        volt={r.ground_net_id:0.,**{k:x[j] for j,k in enumerate(ids)}};curr=[]
        for i,(e,a,b,q,name) in enumerate(entries):
            v=volt[a]-volt[b]
            if e.kind=='resistor':amp=v/e.value
            elif e.kind=='capacitor':amp=1j*2*pi*t*e.value*v if r.analysis=='ac' else e.value*(v-q@previous[:n])/r.dt if r.analysis=='transient' else 0.
            elif e.kind=='current':amp=e.ac_magnitude*np.exp(1j*e.ac_phase_deg*pi/180) if r.analysis=='ac' else e.value
            else:amp=x[bi[i]]
            curr.append(dict(instance_id=e.instance_id,current_a=scalar(amp)))
        samples.append(dict(x=t,voltages=[dict(net_id=k,voltage_v=scalar(volt[k])) for k in net_ids],currents=curr));previous=x
    return dict(engine='scipy-numpy-mna-linear',analysis=r.analysis,axis_unit={'dc':'operating_point','ac':'Hz','transient':'s'}[r.analysis],samples=samples,node_names=names,residual=max_res,condition=max_cond,spice=deck,note='RLC e sorgenti ideali. AC fasori complessi con ampiezza picco; transitorio Euler implicito a passo fisso, energia iniziale zero, sorgenti costanti applicate da t=0. Nessuna simulazione semiconduttori, tolleranze o verifica hardware. Il deck esterno può usare integrazione e passi diversi.')
