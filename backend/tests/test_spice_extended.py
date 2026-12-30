import math
import pytest
from forma.domain.spice import SpiceRecipe
from forma.services.spice_simulation import simulate_spice,export_spice
from forma.services.ngspice_adapter import run_ngspice
from test_production_dc import divider


def rc(analysis='ac',**kw):
    p,r=divider();r=SpiceRecipe.model_validate({**r.model_dump(),'analysis':analysis,**kw});r.elements[0].ac_magnitude=1;r.elements[1].value=1000;r.elements[2].kind='capacitor';r.elements[2].value=1e-6
    return p,r

def v(s,net='mid'):
    a=next(x['voltage_v'] for x in s['voltages'] if x['net_id']==net)
    return complex(a['real'],a['imag']) if isinstance(a,dict) else a

def test_rc_ac_analytic():
    p,r=rc(f_start=10,f_stop=10000,steps=17);out=simulate_spice(p,r)
    for s in out['samples']:assert v(s)==pytest.approx(1/(1+1j*2*math.pi*s['x']*.001))
    assert '.ac lin 17' in out['spice'] and out['axis_unit']=='Hz'

def test_rc_transient_exact_backward_euler():
    p,r=rc('transient',dt=.00001,steps=200);out=simulate_spice(p,r)
    for j,s in enumerate(out['samples'],1):assert v(s)==pytest.approx(10*(1-(1+r.dt/.001)**(-j)))
    assert v(out['samples'][-1])==pytest.approx(10*(1-math.exp(-2)),abs=.02)

def test_rl_ac_and_transient():
    p,r=rc(f_start=10,f_stop=1000,steps=12);r.elements[2].kind='inductor';r.elements[2].value=1
    for s in simulate_spice(p,r)['samples']:
        z=1j*2*math.pi*s['x'];assert v(s)==pytest.approx(z/(1000+z))
    r.analysis='transient';r.dt=.0001;r.steps=20
    for j,s in enumerate(simulate_spice(p,r)['samples'],1):assert v(s)==pytest.approx(10/(1+.1)**j)

def test_dc_cap_open_inductor_short():
    p,r=rc('dc');assert v(simulate_spice(p,r)['samples'][0])==pytest.approx(10)
    r.elements[2].kind='inductor';r.elements[2].value=1;assert v(simulate_spice(p,r)['samples'][0])==pytest.approx(0)

def test_phase_and_current_polarity():
    p,r=rc();r.elements[0].ac_phase_deg=90
    s=simulate_spice(p,r)['samples'][0];assert v(s,'supply')==pytest.approx(1j)
    r.elements[0].kind='current';r.elements[0].ac_magnitude=.001;r.elements[0].ac_phase_deg=0;s=simulate_spice(p,r)['samples'][0];assert v(s)==pytest.approx(-.001/(1j*2*math.pi*s['x']*1e-6))

def test_diode_export_only_no_injection():
    p,r=rc('dc');r.elements[2].kind='diode';r.elements[2].value=1e-12;p.instances[0].label='\n.control\nshell evil';out=export_spice(p,r)
    assert '.model M2 D(' in out and '.control' not in out
    with pytest.raises(ValueError,match='esterno'):simulate_spice(p,r)

def test_bjt_explicit_mapping():
    from forma.domain.models import Pin,Endpoint,Component,Net,Instance
    p,r=rc('dc');p.components.append(Component(id='q',name='Q',width=3,length=3,height=3,pins=[Pin(number=x,name=x) for x in '123']));p.instances[2].component_id='q';p.nets[0].endpoints.append(Endpoint(instance_id='R2',pin='3'));r.elements[2].kind='npn';r.elements[2].base_pin='3';r.elements[2].value=1e-14
    out=export_spice(p,r);assert 'Q2 n1 n2 0 M2' in out and '.model M2 NPN' in out
    with pytest.raises(ValueError):simulate_spice(p,r)

def test_floating_dc_refused():
    p,r=rc('dc');r.elements[0].kind='current';r.elements[0].value=.001
    with pytest.raises(ValueError,match='singolare'):simulate_spice(p,r)

@pytest.mark.parametrize('bad',[dict(steps=513),dict(f_start=100,f_stop=10),dict(dt=0)])
def test_bad_bounds(bad):
    with pytest.raises(ValueError):rc(**bad)

def test_ngspice_missing(monkeypatch):
    import forma.services.ngspice_adapter as a
    monkeypatch.setattr(a.shutil,'which',lambda _:None)
    p,r=rc();with_error=False
    with pytest.raises(RuntimeError,match='non installato'):run_ngspice(p,r)

def test_recipe_immutable():
    p,r=rc();old=p.model_dump_json(),r.model_dump_json();assert simulate_spice(p,r)==simulate_spice(p,r);assert old==(p.model_dump_json(),r.model_dump_json())
