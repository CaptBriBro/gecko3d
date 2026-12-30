import json,io,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
import pytest
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.production import ProductionRequest,DCRecipe,DCElement
from forma.domain.hybrid import HybridRecipe
from forma.domain.prototyping import PrototypeRecipe
from forma.services.dc_simulation import simulate_dc
from forma.services.production import production_report,export_production,board_svg,csv_text
from forma.services.hybrid import route_hybrid
from test_hybrid import fixture


def divider():
    p=Project(name='Partitore',components=[Component(id='b',name='Bipolo ideale',width=3,length=3,height=2,pins=[Pin(number='1',name='+'),Pin(number='2',name='-')])],instances=[Instance(id=i,label=i,component_id='b') for i in ('V','R1','R2')],nets=[Net(id=n,name=n,endpoints=[Endpoint(instance_id=i,pin=k) for i,k in ends]) for n,ends in [('supply',[('V','1'),('R1','1')]),('mid',[('R1','2'),('R2','1')]),('gnd',[('V','2'),('R2','2')])]])
    r=DCRecipe(ground_net_id='gnd',elements=[DCElement(instance_id=i,kind=k,positive_pin='1',negative_pin='2',value=v) for i,k,v in [('V','voltage',10),('R1','resistor',1000),('R2','resistor',1000)]])
    return p,r

def volts(r):return {n['net_id']:n['voltage_v'] for n in r['nodes']}
def test_divider_and_power_balance():
    p,r=divider();old=p.model_dump_json(),r.model_dump_json();out=simulate_dc(p,r);assert volts(out)==pytest.approx(dict(gnd=0,supply=10,mid=5));assert out['power_balance_w']==pytest.approx(0,abs=1e-12);assert out['residual']<1e-10;assert (p.model_dump_json(),r.model_dump_json())==old
    assert {e['instance_id']:e['current_a'] for e in out['elements']}==pytest.approx(dict(R1=.005,R2=.005,V=-.005))
    assert out==simulate_dc(p,r)

def test_current_source_direction():
    p,r=divider();r.elements[0].kind='current';r.elements[0].value=-.002;out=simulate_dc(p,r);assert volts(out)==pytest.approx(dict(gnd=0,supply=4,mid=2))

def test_reverse_source():
    p,r=divider();r.elements[0].value=-6;assert volts(simulate_dc(p,r))['mid']==pytest.approx(-3)

def test_reject_ideal_source_loop():
    p,r=divider();r.elements[1].kind='voltage';r.elements[2].kind='voltage';
    with pytest.raises(ValueError,match='singolare'):simulate_dc(p,r)

def test_floating_nodes():
    p,r=divider();r.elements[1].kind=r.elements[2].kind='current';
    with pytest.raises(ValueError,match='flottanti'):simulate_dc(p,r)

def test_require_explicit_all_instances():
    p,r=divider();r.elements.pop()
    with pytest.raises(ValueError,match='tutte'):simulate_dc(p,r)

def test_invalid_ground_and_pin():
    p,r=divider();r.ground_net_id='absent'
    with pytest.raises(ValueError,match='riferimento'):simulate_dc(p,r)
    r.ground_net_id='gnd';r.elements[0].positive_pin='3'
    with pytest.raises(ValueError,match='due pin'):simulate_dc(p,r)

def test_spice_no_untrusted_labels():
    p,r=divider();p.nets[0].name='\n.control\nshell evil';p.instances[0].label='\n.include /etc/passwd';out=simulate_dc(p,r)
    assert '.control' not in out['spice'] and '.include' not in out['spice'];assert out['spice'].endswith('.op\n.end\n')
    assert len(out['spice'].splitlines())==6

def test_resistance_validation():
    p,r=divider();r.elements[1].value=0
    with pytest.raises(ValueError,match='Resistenza'):simulate_dc(p,r)

def approved():
    p,r=fixture();return p,HybridRecipe.model_validate(route_hybrid(p,r)['recipe'])

def test_hybrid_package_includes_pcb_and_maps():
    p,r=approved();req=ProductionRequest(project=p,recipe=r);report=production_report(req)
    assert report['ready_for_review'] and len(report['boards'])==4 and len(report['wires'])==3
    assert all(w['cut_estimate_mm'] is None and len(w['net_ids'])==1 for w in report['wires']);assert sum(b['quantity'] for b in report['purchase_bom'])==len(p.instances)
    with zipfile.ZipFile(io.BytesIO(export_production(req))) as z:
        assert z.testzip() is None and 'pcb/PCB.zip' in z.namelist();assert {'purchase-bom.csv','materials.csv','pinmap.csv'}<=set(z.namelist());assert len([n for n in z.namelist() if n.endswith('.svg')])==8
        for name in z.namelist():
            if name.endswith('.svg'):ET.fromstring(z.read(name))
        with zipfile.ZipFile(io.BytesIO(z.read('pcb/PCB.zip'))) as pcb:assert pcb.testzip() is None and 'board-PTH.drl' in pcb.namelist()

def test_blocked_variant_no_gerber():
    p,r=fixture();req=ProductionRequest(project=p,recipe=r);report=production_report(req);assert not report['ready_for_review']
    with zipfile.ZipFile(io.BytesIO(export_production(req))) as z:assert not any(n.startswith('pcb/') for n in z.namelist()) and z.read('README.txt').startswith(b'INCOMPLETO')

def test_spatial_cut_lengths_actual_paths():
    root=Path(__file__).parents[2]/'examples/hybrid-spatial-demo';req=ProductionRequest(project=json.loads((root/'project.json').read_text()),recipe=json.loads((root/'recipe.json').read_text()),spatial=json.loads((root/'settings.json').read_text()),slack=.1,allowance_mm=3)
    report=production_report(req);assert report['ready_for_review'] and report['spatial_status']=='complete'
    assert all(w['path_mm']>=w['straight_mm']-.001 and w['cut_estimate_mm']>=w['path_mm']*1.1+6-.001 for w in report['wires'])
    req.spatial.max_length=1;report=production_report(req);assert not report['ready_for_review'] and all(w['cut_estimate_mm'] is None for w in report['wires'])

def test_stripboard_cut_map_and_escape():
    from test_prototyping_erc import project,board,placement
    p=project();p.instances[0].label='<script>&';r=PrototypeRecipe(boards=[board('s','stripboard',cuts=[(0,1),(3,2)])],placements=[placement(i,'s',0,c) for i,c in zip('abcd',range(4))]);report=production_report(ProductionRequest(project=p,recipe=r));assert len(report['cuts'])==2
    import csv
    with zipfile.ZipFile(io.BytesIO(export_production(ProductionRequest(project=p,recipe=r)))) as z:
        assert [(d['row'],d['column']) for d in csv.DictReader(z.read('cuts.csv').decode().splitlines())]==[('0','1'),('3','2')]
        assert len({d['instance_id'] for d in csv.DictReader(z.read('pinmap.csv').decode().splitlines())})==4
    b=report['boards'][0];top=board_svg(b,[],'top');bottom=board_svg(b,[],'bottom');assert '<script>' not in bottom and '&lt;script&gt;' in bottom and '#b52d36' in bottom and '#b52d36' not in top;ET.fromstring(bottom)
    assert "'=1+1" in csv_text(['label'],[['=1+1']])

def test_prototype_only_and_no_spatial():
    from test_prototyping_erc import project,board,placement
    p=project();r=PrototypeRecipe(boards=[board()],placements=[placement('a','b',0,0),placement('b','b',0,1),placement('c','b',1,0),placement('d','b',1,1)]);req=ProductionRequest(project=p,recipe=r);assert production_report(req)['ready_for_review'];assert not production_report(req)['pcb']
    with pytest.raises(ValueError,match='ibrida'):ProductionRequest(project=p,recipe=r,spatial={})
