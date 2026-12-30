"""Launcher contract tests: no packages installed and no persistent server started."""
from pathlib import Path
import importlib.util
import socket
import subprocess
import sys
import pytest
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('forma_launch',ROOT/'scripts/launch.py');L=importlib.util.module_from_spec(spec);spec.loader.exec_module(L)

def test_defaults_and_env_override():
    assert L.options([],{}).port==8765
    assert L.options([],{'FORMA_PORT':'9090'}).port==9090
    assert L.options(['--port','8080'],{'FORMA_PORT':'invalid'}).port==8080
    assert L.options(['8081'],{}).port==8081
    assert L.options(['--porta','8082','--no-install'],{}).no_install

@pytest.mark.parametrize('bad',['0','80','65536','-1','1.5','abc','123456','８０８０','8080;echo'])
def test_reject_bad_port(bad):
    with pytest.raises(SystemExit) as exc:L.options(['--port='+bad],{})
    assert exc.value.code==2

def test_conflicting_args():
    with pytest.raises(SystemExit):L.options(['8080','--port','8081'],{})
    with pytest.raises(SystemExit):L.options(['--ask','8080'],{})

def test_prompt(monkeypatch):
    monkeypatch.setattr('builtins.input',lambda _: '9092');assert L.options(['--ask'],{}).port==9092
    monkeypatch.setattr('builtins.input',lambda _: '');assert L.options(['--ask'],{'FORMA_PORT':'9093'}).port==9093

def test_port_occupied_and_free():
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
        s.bind((L.HOST,0));s.listen();p=s.getsockname()[1]
        with pytest.raises(RuntimeError,match='non disponibile'):L.check_port(p)
    L.check_port(p)

def test_platform_paths_and_loopback(tmp_path):
    assert L.venv_python(tmp_path,True)==tmp_path/'backend/.venv/Scripts/python.exe'
    assert L.venv_python(tmp_path,False)==tmp_path/'backend/.venv/bin/python'
    assert L.server_command('python',9087)==['python','-m','uvicorn','forma.main:app','--host','127.0.0.1','--port','9087']

def test_no_install_does_not_run_on_missing_build(monkeypatch,tmp_path):
    monkeypatch.setattr(L,'ROOT',tmp_path);monkeypatch.setattr(L,'venv_python',lambda:tmp_path/'missing');monkeypatch.setattr(L,'check_port',lambda _:None)
    monkeypatch.setattr(L,'run',lambda *a:pytest.fail('Unexpected installation'))
    assert L.main(['--no-install','8080'])==1

def test_no_install_passes_selected_port(monkeypatch,tmp_path):
    py=tmp_path/'python';py.touch();build=tmp_path/'frontend/build/index.html';build.parent.mkdir(parents=True);build.touch();calls=[];ports=[]
    monkeypatch.setattr(L,'ROOT',tmp_path);monkeypatch.setattr(L,'venv_python',lambda:py);monkeypatch.setattr(L,'check_port',ports.append);monkeypatch.setattr(L,'run',lambda a,cwd:calls.append((a,cwd)))
    assert L.main(['--no-install','--port','9090'])==0;assert ports==[9090,9090];assert calls==[(L.server_command(py,9090),tmp_path/'backend')]

def test_cli_help():
    r=subprocess.run([sys.executable,str(ROOT/'scripts/launch.py'),'--help'],capture_output=True,text=True);assert r.returncode==0 and '--port' in r.stdout and '--no-install' in r.stdout

def test_actual_uvicorn_loopback_port(tmp_path):
    """Smoke of actual Uvicorn on the selected port, NOT the full Forma app."""
    import time
    import urllib.request
    pytest.importorskip('uvicorn')
    module=tmp_path/'forma';module.mkdir();(module/'__init__.py').touch()
    (module/'main.py').write_text("async def app(scope,receive,send):\n if scope['type']=='http':\n  await send({'type':'http.response.start','status':200,'headers':[]})\n  await send({'type':'http.response.body','body':b'forma-port-test'})\n")
    with socket.socket() as sock:
        sock.bind((L.HOST,0));port=sock.getsockname()[1]
    proc=subprocess.Popen(L.server_command(sys.executable,port),cwd=tmp_path,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            if proc.poll() is not None:pytest.fail('Uvicorn exited before responding')
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/',timeout=.3) as r:assert r.read()==b'forma-port-test';break
            except OSError:time.sleep(.1)
        else:pytest.fail('No local HTTP response')
    finally:
        proc.terminate()
        try:proc.wait(timeout=5)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()

def test_recovery_does_not_check_port_or_install(monkeypatch,tmp_path):
    py=tmp_path/'python';py.touch();calls=[]
    monkeypatch.setattr(L,'ROOT',tmp_path);monkeypatch.setattr(L,'venv_python',lambda:py)
    monkeypatch.setattr(L,'check_port',lambda _:pytest.fail('Unexpected port check'))
    monkeypatch.setattr(L,'run',lambda a,cwd:calls.append((a,cwd)))
    assert L.main(['--recover-restores'])==0
    assert calls==[([py,'-m','forma.services.restore_journal'],tmp_path/'backend')]
    assert L.options(['--recover-restores'],{'FORMA_PORT':'invalid'}).recover_restores
    with pytest.raises(SystemExit):L.options(['--recover-restores','--port','9090'],{})
