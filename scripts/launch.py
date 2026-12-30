"""Local launcher shared by Windows, Linux and macOS. No LAN exposure."""
from pathlib import Path
import argparse
import os
import shutil
import socket
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
HOST='127.0.0.1'
DEFAULT_PORT=8765

def port_number(value):
    if not isinstance(value,str) or not value.isascii() or not value.isdecimal() or len(value)>5:
        raise argparse.ArgumentTypeError('La porta deve essere un numero intero da 1024 a 65535.')
    n=int(value)
    if not 1024<=n<=65535:raise argparse.ArgumentTypeError('Scegli una porta da 1024 a 65535.')
    return n

def options(args=None,env=None):
    env=os.environ if env is None else env
    p=argparse.ArgumentParser(description='Avvia Forma Maker Studio in locale (127.0.0.1).')
    p.add_argument('porta',nargs='?',type=port_number,help='Porta HTTP, per esempio 8080')
    p.add_argument('--port','--porta',dest='flag',type=port_number,help='Porta HTTP (default 8765 o FORMA_PORT)')
    p.add_argument('--ask',action='store_true',help='Chiedi la porta prima di avviare')
    p.add_argument('--no-install',action='store_true',help='Usa ambiente e frontend già compilati; non installa nulla')
    p.add_argument('--check',action='store_true',help='Controlla porta e prerequisiti senza modificare file')
    p.add_argument('--recover-restores',action='store_true',help='Recupera ripristini interrotti (server fermo, non avvia il server)')
    a=p.parse_args(args)
    if a.recover_restores:
        if a.check or a.ask or a.no_install or a.porta is not None or a.flag is not None:p.error('Usa --recover-restores da solo, con il server fermo.')
        return a
    if a.porta is not None and a.flag is not None:p.error('Specifica la porta una sola volta.')
    if a.ask and (a.porta is not None or a.flag is not None):p.error('Usa --ask oppure una porta esplicita.')
    try:a.port=a.flag or a.porta or port_number(env.get('FORMA_PORT',str(DEFAULT_PORT)))
    except argparse.ArgumentTypeError as e:p.error(str(e))
    if a.ask:
        try:chosen=input(f'Porta locale [{a.port}]: ').strip()
        except (EOFError,KeyboardInterrupt):p.error('Scelta della porta annullata.')
        if chosen:
            try:a.port=port_number(chosen)
            except argparse.ArgumentTypeError as e:p.error(str(e))
    return a

def check_port(port):
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
        if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        try:s.bind((HOST,port))
        except OSError as e:raise RuntimeError(f'Porta {port} non disponibile su {HOST}. Scegline un’altra, per esempio --port 8081.') from e

def venv_python(root=ROOT,windows=None):
    windows=os.name=='nt' if windows is None else windows
    return root/'backend'/'.venv'/('Scripts/python.exe' if windows else 'bin/python')

def server_command(python,port):
    return [str(python),'-m','uvicorn','forma.main:app','--host',HOST,'--port',str(port)]

def run(args,cwd):
    subprocess.run([str(x) for x in args],cwd=cwd,check=True)

MIMIR_MODULES=('connettori','modelli_3d','mcp_remoto','tripo3d')

def mimir_root():
    """Moduli mimir riusati da Forma (Tripo, client MCP, GLB): MIMIR_PATH, checkout compai2/mimir o vendor/mimir."""
    for c in [os.environ.get('MIMIR_PATH'),ROOT.parents[1]/'mimir',ROOT/'vendor'/'mimir']:
        if c and all((Path(c)/m/'pyproject.toml').is_file() for m in MIMIR_MODULES):return Path(c)
    raise RuntimeError('Moduli mimir non trovati (connettori, modelli_3d, mcp_remoto, tripo3d): imposta MIMIR_PATH alla cartella mimir.')

def main(argv=None):
    a=options(argv);py=venv_python();backend=ROOT/'backend';front=ROOT/'frontend';build=front/'build'/'index.html'
    try:
        if a.recover_restores:
            if not py.is_file():raise RuntimeError('Ambiente virtuale assente. Prepara prima la piattaforma.')
            run([py,'-m','forma.services.restore_journal'],backend)
            return 0
        check_port(a.port)
        print(f'Indirizzo locale: http://{HOST}:{a.port}/',flush=True)
        if a.check:
            # Diagnostic of the intended interpreter, never install or create files.
            if not py.is_file():print('Ambiente backend/.venv non ancora creato; controllo Python corrente.',flush=True)
            run([py if py.is_file() else sys.executable,ROOT/'scripts/check-local.py'],ROOT)
            if not build.is_file():raise RuntimeError('Frontend non compilato.')
            if not py.is_file():raise RuntimeError('Ambiente virtuale assente. Esegui lo script senza --no-install.')
            return 0
        os.environ['FORMA_PORT']=str(a.port)
        if not a.no_install:
            npm=shutil.which('npm.cmd' if os.name=='nt' else 'npm')
            if not npm:raise RuntimeError('npm non trovato: installa Node.js prima di avviare.')
            if not py.is_file():run([sys.executable,'-m','venv',backend/'.venv'],ROOT)
            run([py,'-m','pip','install','-r',backend/'requirements.txt'],ROOT)
            root=mimir_root();run([py,'-m','pip','install',*[x for m in MIMIR_MODULES for x in ('-e',root/m)]],ROOT)
            run([npm,'ci' if (front/'package-lock.json').is_file() else 'install'],front)
            run([npm,'run','build'],front)
        if not py.is_file() or not build.is_file():raise RuntimeError('Ambiente virtuale o frontend compilato mancante. Avvia senza --no-install per prepararli.')
        check_port(a.port)
        print(f'Apri nel browser http://{HOST}:{a.port}/ (Ctrl+C per terminare).',flush=True)
        run(server_command(py,a.port),backend)
        return 0
    except KeyboardInterrupt:
        print('\nAvvio interrotto.');return 130
    except (OSError,RuntimeError,subprocess.CalledProcessError) as e:
        print(f'Avvio non riuscito: {e}',file=sys.stderr);return 1

if __name__=='__main__':sys.exit(main())
