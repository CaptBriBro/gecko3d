"""ESP32 programs: circuit, parts, wiring, sketches really compiled and run on virtual time."""
import shutil

import pytest
from fastapi.testclient import TestClient

from forma.domain.firmware import DeviceBinding, FirmwareProject, SourceFile
from forma.domain.models import Endpoint, Instance, Net, Project
from forma.firmware import examples
from forma.firmware.circuit import solve
from forma.firmware.devices import MODELS, component, describe
from forma.firmware.simulator import Bench, Simulator, defines
from forma.firmware.toolchain import CompileError, Toolchain, translation
from forma.firmware.wiring import Wiring, resistor_for

needs_cxx = pytest.mark.skipif(not shutil.which('clang++') and not shutil.which('g++'), reason='serve un compilatore C++')


@pytest.fixture(scope='module')
def tool(tmp_path_factory):
    return Toolchain(tmp_path_factory.mktemp('fw'))


def circuit(parts, nets, code='', params=None, board='esp32c3_supermini'):
    """parts: name -> model; nets: 'esp.GPIO4 r.1' strings."""
    parts = dict(esp=board, **parts)
    return Project(components=[component(m) for m in dict.fromkeys(parts.values())], instances=[Instance(id=k, component_id='sim-' + m, label=k) for k, m in parts.items()],
                   nets=[Net(name=f'n{i}', endpoints=[Endpoint(instance_id=a, pin=b) for a, b in (e.split('.') for e in n.split())]) for i, n in enumerate(nets)],
                   firmware=FirmwareProject(board='esp', files=[SourceFile(name='s.ino', content=code)], devices={k: DeviceBinding(params=v) for k, v in (params or {}).items()}))


@pytest.fixture
def run(tool):
    live = []

    def go(project):
        b = Bench(project)
        binary, _ = tool.build(project.firmware.files, defines(type(b.board)))
        live.append(Simulator(project, binary))
        return live[-1]
    yield go
    for s in live:
        s.close()


def step(s, ms, inputs=None, env=None, serial=''):
    return s.step(ms, inputs or {}, env or {}, serial)


def said(r):
    return ' '.join(w['message'] for w in r['warnings'])


# ---------------------------------------------------------------- circuit
def test_solver_divider_diode_switch_and_floating_node():
    s = solve({'v': ('V', 'a', '0', 5., .001), 'r1': ('R', 'a', 'b', 1000), 'r2': ('R', 'b', '0', 2000), 'x': ('R', 'q', 'p', 10)}, '0')
    assert s.v['b'] == pytest.approx(10 / 3, rel=1e-3) and s.i['r1'] == pytest.approx(5 / 3000, rel=1e-3) and s.v['q'] == 0
    s = solve({'v': ('V', 'a', '0', 5., .001), 'r': ('R', 'a', 'b', 300), 'd': ('D', 'b', '0', 1.9, 10)}, '0')
    assert s.i['d'] == pytest.approx(3.1 / 310, rel=1e-3) and s.i['d'] == pytest.approx(s.i['r'], rel=1e-4)
    assert solve({'v': ('V', 'a', '0', 5., .001), 'r': ('R', 'a', 'b', 300), 'd': ('D', '0', 'b', 1.9, 10)}, '0').i['d'] == 0
    for gate, amps in ((3.3, 1.2), (0, 0)):
        s = solve({'v': ('V', 'a', '0', 12., .001), 'g': ('V', 'g', '0', gate, 20), 'load': ('R', 'a', 'd', 10), 'q': ('S', 'd', '0', 'g', '0', 1.45, .05)}, '0')
        assert s.i['load'] == pytest.approx(amps, abs=.01)


def test_every_library_part_has_component_pins_and_declared_origin():
    for m in MODELS:
        d = describe(m)
        c = d['component']
        assert len({q.number for q in c.pins}) == len(c.pins) and not c.verified
        assert d['sources'] or d['notes'], m
        assert ('indicativo' in c.source) or MODELS[m].size_known
        for q in MODELS[m].params:
            q.clean(q.default)


# ---------------------------------------------------------------- wiring
def test_wiring_extends_nets_picks_harmless_pins_and_refuses_conflicts():
    w = Wiring(Project())
    _, a = w.add('led_red')
    _, b = w.add('led_red')
    _, c = w.add('potentiometer')
    p = w.done()
    assert a['A'] != b['A'] and not {a['A'], b['A'], c['W']} & {2, 8, 9, 20, 21} and c['W'] in (0, 1, 3, 4)
    assert sum(n.name == 'GND' for n in p.nets) == 1
    assert all(not bad for _, bad in Bench(p).problems())
    for want, text in (({'A': '40'}, 'non c’è'), ({'A': str(a['A'])}, 'già collegato')):
        with pytest.raises(ValueError, match=text):
            Wiring(p).add('led_red', gpio=want)
    with pytest.raises(ValueError, match='non legge tensioni'):
        Wiring(p).add('ldr', gpio={'2': '7'})
    assert resistor_for(1.9) == 180 and resistor_for(3.3) == 47


@pytest.mark.parametrize('board', ['esp32c3_supermini', 'esp32_devkit_v1'])
def test_every_part_can_be_added_and_is_wired_right(board):
    for m, cls in MODELS.items():
        w = Wiring(Project())
        w.add(board)
        w.add(m)
        p = w.done()
        assert p.firmware.board == p.instances[0].id
        if cls.category != 'Schede' and m not in ('resistor', 'diode', 'relay_module', 'mosfet'):      # these wait for a load
            assert not [x for _, bad in Bench(p).problems() for x in bad], m


def test_first_demo_project_accepts_parts_and_every_example():
    from forma.services.catalog import ComponentCatalog
    demo = ComponentCatalog().demo()
    w = Wiring(demo)
    w.add('led_red')
    p = w.done()
    board = p.components[0]
    assert len(board.pins) == 16 and len({(q.x, q.y) for q in board.pins}) == 16 and len(demo.components[0].pins) == 6
    assert [n.model_dump() for n in p.nets[2:4]] == [n.model_dump() for n in demo.nets[2:4]]
    for e in examples.EXAMPLES:
        q, _ = examples.apply(demo, e['id'])
        assert '{' + e['parts'][0][0] + '.' not in q.firmware.files[0].content


def test_i2c_parts_share_the_bus():
    w = Wiring(Project())
    pins = [w.add(m)[1] for m in ('ssd1306', 'bh1750', 'sht31')]
    assert pins[0] == pins[1] == pins[2] == {'SDA': 8, 'SCL': 9}


def test_wiring_check_sees_usual_mistakes():
    bad = Bench(circuit(dict(led='led_red', u='hc_sr04'), ['esp.GPIO4 led.A', 'esp.GND led.K u.GND', 'esp.5V u.VCC', 'esp.GPIO5 u.TRIG', 'esp.GPIO6 u.ECHO'])).problems()
    text = ' '.join(x for _, b in bad for x in b)
    assert 'resistenza in serie' in text and 'ECHO è a 5 V' in text


# ---------------------------------------------------------------- sketches
def test_functions_may_be_used_before_they_are_written():
    t = translation([SourceFile(name='a.ino', content='struct P { int x; };\n// void no() {\nvoid setup() { P p = make(3); go(p); }\nvoid loop() {}\nP make(int x) { return {x}; }\nvoid go(P &p, int k = 1) { if (p.x) { } }\n')])
    assert 'P make(int x);' in t and 'void go' in t and 'go(P &p, int k' not in t.split('#line')[1].split('void setup')[0] and 'no()' not in t.split('#line 3')[0].replace('// void no()', '')


@needs_cxx
def test_errors_are_on_the_right_line_and_in_italian(tool):
    with pytest.raises(CompileError) as e:
        tool.build([SourceFile(name='s.ino', content='void setup() {}\nvoid loop() {\n  digitalWrit(4, HIGH);\n}\n')], defines(MODELS['esp32c3_supermini']))
    d = e.value.items[0]
    assert (d['file'], d['line'], d['severity']) == ('s.ino', 3, 'error') and 'non esiste' in d['message']
    with pytest.raises(CompileError) as e:
        tool.build([SourceFile(name='s.ino', content='#include <Nulla.h>\nvoid setup() {}\nvoid loop() {}')], defines(MODELS['esp32c3_supermini']))
    assert 'Nulla.h' in e.value.items[0]['message']
    with pytest.raises(CompileError) as e:
        tool.build([SourceFile(name='s.ino', content='void setup() {}')], defines(MODELS['esp32c3_supermini']))
    assert 'loop' in e.value.items[0]['message']


BLINK = 'void setup(){pinMode(4,OUTPUT);Serial.begin(115200);}\nvoid loop(){digitalWrite(4,HIGH);delay(500);digitalWrite(4,LOW);delay(500);Serial.println(millis());}'
ONE_LED = ['esp.GPIO4 r.1', 'r.2 led.A', 'led.K esp.GND']


@needs_cxx
def test_blink_timing_current_and_reset(run):
    s = run(circuit(dict(r='resistor', led='led_red'), ONE_LED, BLINK))
    r = step(s, 400)
    assert r['devices']['led']['on'] and r['devices']['led']['current_ma'] == pytest.approx((3.3 - 1.8) / (220 + 10 + 16.5) * 1000, rel=.02)
    assert not step(s, 400)['devices']['led']['on']
    r = step(s, 1300)
    assert r['serial'] == '1000\r\n2000\r\n' and r['time_ms'] == pytest.approx(2101, abs=2)
    states = [f['devices']['led']['on'] for f in r['frames'] if 'led' in f['devices']]
    assert True in states and False in states and not r['warnings']
    assert s.reset()['devices']['led']['on']


@needs_cxx
def test_pwm_dims_and_fast_blinking_averages(run):
    s = run(circuit(dict(r='resistor', led='led_red'), ONE_LED, 'void setup(){}\nvoid loop(){static int k=0; analogWrite(4,k?64:255); k=!k; delay(1000);}'))
    full = step(s, 900)['devices']['led']['current_ma']
    step(s, 200)
    assert step(s, 700)['devices']['led']['current_ma'] == pytest.approx(full * 64 / 255, rel=.02)
    s = run(circuit(dict(r='resistor', led='led_red'), ONE_LED, 'void setup(){pinMode(4,OUTPUT);}\nvoid loop(){digitalWrite(4,1);delayMicroseconds(200);digitalWrite(4,0);delayMicroseconds(800);}'))
    assert step(s, 500)['devices']['led']['current_ma'] == pytest.approx(full * .2, rel=.05)


@needs_cxx
def test_led_without_resistor_burns_and_reset_repairs(run):
    s = run(circuit(dict(led='led_red'), ['esp.GPIO4 led.A', 'led.K esp.GND'], 'void setup(){pinMode(4,OUTPUT);digitalWrite(4,1);}\nvoid loop(){delay(10);}'))
    r = step(s, 5000)
    assert r['devices']['led']['damaged'] and 'bruciato' in said(r) and 'GPIO4' in said(r)
    assert not s.reset()['devices']['led']['damaged']


@needs_cxx
def test_inputs_button_pot_interrupt_and_missing_pinmode(run):
    code = 'volatile int n=0; void IRAM_ATTR hit(){n++;}\nvoid setup(){pinMode(5,INPUT_PULLUP);attachInterrupt(digitalPinToInterrupt(5),hit,FALLING);}\nvoid loop(){Serial.printf("%d %d %d\\n",digitalRead(5),analogRead(3),n);delay(100);digitalWrite(7,1);}'
    s = run(circuit(dict(b='button', p='potentiometer'), ['esp.GPIO5 b.1', 'esp.GND b.2 p.B', 'esp.3V3 p.A', 'esp.GPIO3 p.W'], code))
    assert step(s, 90)['serial'] == '1 2048 0\n'
    r = step(s, 200, {'b': {'pressed': True}, 'p': {'position': 100}})
    assert r['serial'].splitlines()[-1].split()[::2] == ['0', '1'] and int(r['serial'].split()[-2]) > 4000
    assert 'pinMode(7, OUTPUT)' in said(r)
    with pytest.raises(ValueError, match='fra 0 e 100'):
        step(s, 10, {'p': {'position': 400}})
    s = run(circuit(dict(r='resistor', led='led_red'), ONE_LED, 'void setup(){pinMode(4,INPUT);digitalWrite(4,1);pinMode(4,OUTPUT);} void loop(){delay(9);}'))
    assert step(s, 100)['devices']['led']['on']            # the output register keeps the level


@needs_cxx
def test_pixels_follow_wiring_colour_order_and_supply(run):
    code = '#include <Adafruit_NeoPixel.h>\nAdafruit_NeoPixel s(3,4,%s); void setup(){s.begin();s.setPixelColor(0,s.Color(255,0,0));s.setPixelColor(2,s.Color(0,0,255));s.show();} void loop(){delay(100);}'
    nets = ['esp.5V s.5V', 'esp.GND s.GND', 'esp.GPIO4 s.DIN', 's.DOUT t.DIN', 't.5V x.+', 't.GND x.-']
    for order, first in (('NEO_GRB', 'ff0000'), ('NEO_RGB', '00ff00')):
        s = run(circuit(dict(s='ws2812b'), nets[:3], code % order, dict(s=dict(count=3))))
        assert step(s, 100)['devices']['s']['pixels'] == [first, '000000', '0000ff']
    s = run(circuit(dict(s='ws2812b'), ['esp.3V3 s.5V', *nets[1:3]], code % 'NEO_GRB', dict(s=dict(count=3))))
    r = step(s, 100)
    assert not r['devices']['s']['on'] and '3,7' in said(r)
    two = circuit(dict(s='ws2812b', t='ws2812b'), ['esp.5V s.5V t.5V', 'esp.GND s.GND t.GND', *nets[2:4]], code % 'NEO_GRB', dict(s=dict(count=2), t=dict(count=4)))
    d = step(run(two), 100)['devices']
    assert d['s']['pixels'] == ['ff0000', '000000'] and d['t']['pixels'] == ['0000ff'] + ['000000'] * 3


@needs_cxx
def test_fastled_order_and_brightness(run):
    code = '#include <FastLED.h>\nCRGB l[2]; void setup(){FastLED.addLeds<WS2812B,4,GRB>(l,2); l[0]=CRGB::Red; l[1]=CRGB(0,0,200); FastLED.setBrightness(%d); FastLED.show();} void loop(){delay(50);}'
    nets = ['esp.5V s.5V', 'esp.GND s.GND', 'esp.GPIO4 s.DIN']
    assert step(run(circuit(dict(s='ws2812b'), nets, code % 255, dict(s=dict(count=2)))), 100)['devices']['s']['pixels'] == ['ff0000', '0000c8']
    dim = step(run(circuit(dict(s='ws2812b'), nets, code % 128, dict(s=dict(count=2)))), 100)['devices']['s']['pixels'][0]
    assert dim[2:] == '0000' and 125 <= int(dim[:2], 16) <= 130


@needs_cxx
def test_distance_through_the_divider_and_servo_speed(run):
    code = '#include <ESP32Servo.h>\nServo s; void setup(){pinMode(5,OUTPUT);pinMode(6,INPUT);s.attach(7,500,2400);s.write(0);}\nvoid loop(){digitalWrite(5,1);delayMicroseconds(10);digitalWrite(5,0);Serial.println(pulseIn(6,HIGH,30000)/58.0);delay(500);if(millis()>2000)s.write(180);}'
    p = circuit(dict(u='hc_sr04', a='resistor', b='resistor', s='servo_sg90'), ['esp.5V u.VCC s.VCC', 'esp.GND u.GND b.2 s.GND', 'esp.GPIO5 u.TRIG', 'u.ECHO a.1', 'a.2 b.1 esp.GPIO6', 'esp.GPIO7 s.PWM'], code, dict(u=dict(distance=42)))
    s = run(p)
    r = step(s, 1900)
    assert r['serial'].split()[0] == '42.00' and r['devices']['s']['angle'] == 0
    r = step(s, 500, {'u': {'distance': 450}})
    angles = [f['devices']['s']['angle'] for f in r['frames'] if 's' in f['devices']]
    assert r['serial'].split()[-1] == '0.00' and sum(5 < a < 175 for a in angles) > 5        # it takes its time
    assert step(s, 1000)['devices']['s']['angle'] == pytest.approx(180, abs=.5)


@needs_cxx
def test_thermostat_example_warms_and_holds(run):
    p, notes = examples.apply(Project(), 'terrarium')
    assert any('alimentatore' in n for n in notes)
    s = run(p)
    heat = next(i.id for i in p.instances if 'Tappetino' in i.label)
    oled = next(i.id for i in p.instances if 'OLED' in i.label)
    r = step(s, 10_000)
    assert r['devices'][oled]['volts'] == pytest.approx(3.3, abs=.1) and r['devices'][heat]['on'] and r['devices'][oled]['display']['width'] == 128 and 'scalda' in r['serial']
    for _ in range(40):
        r = step(s, 60_000)
    assert 27 < r['environment']['temperature_c'] < 29 and not [w for w in r['warnings'] if w['severity'] == 'error']
    dht = next(i.id for i in p.instances if 'DHT' in i.label)
    assert not step(s, 5000, {dht: {'fault': True}})['devices'][heat]['on']           # broken sensor: heat off


@needs_cxx
@pytest.mark.parametrize('id', [e['id'] for e in examples.EXAMPLES])
def test_examples_run_without_errors(run, id):
    for board in ('esp32c3_supermini', 'esp32_devkit_v1'):
        w = Wiring(Project())
        w.add(board)
        p, _ = examples.apply(w.done(), id)
        r = step(run(p), 3000)
        assert r['running'] and not [w for w in r['warnings'] if w['severity'] != 'info'], (board, said(r))


@needs_cxx
def test_web_page_and_saved_preferences_survive_reset(run):
    p, _ = examples.apply(Project(), 'web')
    s = run(p)
    step(s, 3000)
    assert 'spento' in s.request('GET', '/', '')['body'] and 'acceso' in s.request('GET', '/cambia', '')['body']
    led = next(i.id for i in p.instances if 'LED' in i.label)
    assert step(s, 100)['devices'][led]['on'] and s.request('GET', '/boh', '')['status'] == 404
    s = run(circuit({}, [], '#include <Preferences.h>\nPreferences p; void setup(){p.begin("a");int n=p.getInt("n",0)+1;p.putInt("n",n);Serial.println(n);p.end();if(n==2)ESP.restart();} void loop(){delay(5);}'))
    assert step(s, 100)['serial'] == '1\r\n'
    r = s.reset()
    r = step(s, 100)
    assert s.nvs and '3\r\n' in r['serial']          # 2, restart asked by the sketch, 3


@needs_cxx
def test_request_headers_reach_the_sketch_only_when_collected(run):
    code = '''#include <WebServer.h>
WebServer server(80); const char *keys[]={"X-Key"};
void setup(){ server.collectHeaders(keys,1); server.on("/",[]{ server.send(server.header("x-key")=="abc: 1"?200:401,"text/plain",server.header("X-Other")+"."); }); server.begin(); }
void loop(){ server.handleClient(); delay(2); }'''
    s = run(circuit({}, [], code))
    step(s, 50)
    assert s.request('GET', '/', '')['status'] == 401
    r = s.request('GET', '/', '', {'X-Key': 'abc: 1', 'X-Other': 'no'})
    assert r['status'] == 200 and r['body'] == '.'
    from pydantic import ValidationError

    from forma.domain.firmware import HttpProbe
    for bad in ({'A': 'x\ny'}, {'A b': 'x'}):
        with pytest.raises(ValidationError):
            HttpProbe(headers=bad)


@needs_cxx
def test_files_survive_reset_and_crypto_matches_the_standards(run):
    import hashlib
    code = '''#include <LittleFS.h>
#include <WiFi.h>
#include <mbedtls/aes.h>
#include <mbedtls/sha1.h>
#include <mbedtls/sha256.h>
void hexs(const uint8_t *p,int n){for(int i=0;i<n;i++)Serial.printf("%02x",p[i]);Serial.println();}
void setup(){ if(!LittleFS.begin(true))return; File f=LittleFS.open("/log/a.txt","a"); f.println("riga"); f.close(); f=LittleFS.open("/log/a.txt"); Serial.println(f.size()); f.close();
 LittleFS.open("/b.txt","w").print("x"); LittleFS.rename("/b.txt","/c.txt"); Serial.printf("%d%d%d\\n",LittleFS.exists("/b.txt"),LittleFS.exists("/c.txt"),(bool)LittleFS.open("/no"));
 uint8_t o[32]; char m[200]; memset(m,'q',200); mbedtls_sha1((uint8_t*)m,200,o); hexs(o,20); mbedtls_sha256((uint8_t*)m,119,o,0); hexs(o,32);
 uint8_t k[16],p[16],iv[16]={0},c[32],in[32]; for(int i=0;i<16;i++){k[i]=i;p[i]=i*17;} mbedtls_aes_context a; mbedtls_aes_init(&a); mbedtls_aes_setkey_enc(&a,k,128); mbedtls_aes_crypt_ecb(&a,1,p,c); hexs(c,16);
 for(int i=0;i<32;i++)in[i]=i*7; mbedtls_aes_crypt_cbc(&a,1,32,iv,in,c); memset(iv,0,16); mbedtls_aes_setkey_dec(&a,k,128); mbedtls_aes_crypt_cbc(&a,0,32,iv,c,c); Serial.println(memcmp(c,in,32));
 WiFi.onEvent([](WiFiEvent_t e,WiFiEventInfo_t i){Serial.println("ip");},ARDUINO_EVENT_WIFI_STA_GOT_IP); WiFi.begin("a","b"); }
void loop(){delay(10);}'''
    s = run(circuit({}, [], code))
    out = step(s, 2000)['serial'].split()
    assert out == ['6', '010', hashlib.sha1(b'q' * 200).hexdigest(), hashlib.sha256(b'q' * 119).hexdigest(), '69c4e0d86a7b0430d8cdb78070b4c55a', '0', 'ip']       # AES: FIPS 197, C.1
    assert s.reset()['serial'].split()[0] == '12'          # the second start appends to the file of the first


@needs_cxx
def test_tasks_queue_and_serial_input(run):
    code = '''QueueHandle_t q; void a(void*){int i=0;for(;;){i++;xQueueSend(q,&i,portMAX_DELAY);vTaskDelay(pdMS_TO_TICKS(100));}}
void setup(){Serial.begin(9600);q=xQueueCreate(4,sizeof(int));xTaskCreate(a,"a",2048,NULL,1,NULL);}
void loop(){int v;if(xQueueReceive(q,&v,0))Serial.println(v);if(Serial.available())Serial.println("eco "+Serial.readStringUntil('\\n'));delay(1);}'''
    s = run(circuit({}, [], code))
    assert step(s, 350)['serial'].split() == ['1', '2', '3', '4']
    assert 'eco ciao' in step(s, 100, serial='ciao\n')['serial']


@needs_cxx
def test_stuck_crashing_and_prying_programs_are_contained(run, monkeypatch, tmp_path):
    from forma.firmware import simulator
    monkeypatch.setattr(simulator, 'SILENCE', .5)
    s = run(circuit({}, [], 'void setup(){} void loop(){volatile int x=0;while(true)x++;}'))
    r = step(s, 100)
    assert not r['running'] and 'ciclo senza fine' in r['error'] and s.program.proc.poll() is not None
    s = run(circuit({}, [], 'void setup(){Serial.println("prima");} void loop(){int *p=nullptr; *p=analogRead(0);}'))
    r = step(s, 100)
    assert 'memoria' in r['error'] and 'prima' in r['serial']
    import sys
    if sys.platform == 'darwin':
        code = f'#include <fstream>\n#include <unistd.h>\n#include <sys/socket.h>\nvoid setup(){{std::ofstream f("{tmp_path}/x");f<<1;Serial.println(f.good());std::ifstream g("{__file__}");Serial.println(g.good());Serial.println((int)fork());}} void loop(){{delay(5);}}'
        r = step(run(circuit({}, [], code)), 100)
        assert r['serial'].split() == ['0', '0', '-1'] and not (tmp_path / 'x').exists()


# ---------------------------------------------------------------- API
@needs_cxx
def test_api_from_empty_project_to_running_led(monkeypatch, tmp_path):
    monkeypatch.setenv('FORMA_DATA', str(tmp_path))
    from forma.main import create_app
    app = create_app(f'sqlite:///{tmp_path}/p.sqlite3')
    c = TestClient(app, headers={'x-forma-token': app.state.session_token})
    lib = c.get('/api/firmware/library').json()
    assert {d['model'] for d in lib['devices']} == set(MODELS) and lib['examples'][0]['id'] == 'blink'
    assert 'sim-led_red' in {x['id'] for x in c.get('/api/catalog').json()}
    got = c.post('/api/firmware/example', json=dict(project=Project().model_dump(mode='json'), example_id='blink')).json()
    p = got['project']
    check = c.post('/api/firmware/check', json=dict(project=p)).json()
    assert not check['warnings'] and all(d['wired'] for d in check['devices'])
    saved = c.post('/api/projects', json=p)
    if saved.status_code < 300:
        assert saved.json()['firmware']['files'] == p['firmware']['files']
    s = c.post('/api/firmware/sessions', json=dict(project=p)).json()
    assert s['ok'] and s['snapshot']['running']
    url = f'/api/firmware/sessions/{s["session_id"]}'
    r = c.post(url + '/step', json=dict(dt_ms=300)).json()
    assert any(d['kind'] == 'led' and d['on'] for d in r['devices'].values())
    assert c.post(url + '/step', json=dict(dt_ms=300, inputs={'boh': {'x': 1}})).status_code == 400
    assert c.post(url + '/reset').json()['running']
    assert c.delete(url).status_code == 200 and c.post(url + '/step', json={}).status_code == 404
    p['firmware']['files'][0]['content'] = 'void setup() { boh(); }\nvoid loop() {}'
    s = c.post('/api/firmware/sessions', json=dict(project=p)).json()
    assert not s['ok'] and s['diagnostics'][0]['line'] == 1
    assert c.post('/api/firmware/upload', json=dict(project=p, fqbn='--config-file', port='/dev/null')).status_code == 400
    p['firmware']['files'][0]['name'] = '../x.ino'
    assert c.post('/api/firmware/check', json=dict(project=p)).status_code == 422
