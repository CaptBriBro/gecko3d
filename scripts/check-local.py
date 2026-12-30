"""Local, read-only preflight. Run with the Python interpreter intended for the backend."""
from pathlib import Path
import importlib.util
import shutil
import sys
import subprocess
import json
ROOT=Path(__file__).resolve().parents[1]
PYTHON=('fastapi','uvicorn','pydantic','sqlmodel','sqlalchemy','fitz','multipart','cadquery','shapely','numpy','scipy','jsonschema','trimesh','skimage','PIL','mcp','connettori','modelli_3d','mcp_remoto','tripo3d')

def check():
    report={'python':sys.version.split()[0],'interpreter':sys.executable,'missing_python':[], 'commands':{},'missing_frontend':[],'build_present':False}
    for module in PYTHON:
        if importlib.util.find_spec(module) is None:report['missing_python'].append(module)
    for name in ('node','npm'):
        exe=shutil.which(name)
        if not exe:report['commands'][name]=None;continue
        try:report['commands'][name]=subprocess.run([exe,'--version'],capture_output=True,text=True,timeout=10,check=True).stdout.strip()
        except (OSError,subprocess.SubprocessError):report['commands'][name]=None
    package=json.loads((ROOT/'frontend/package.json').read_text())
    for name in sorted(set(package['dependencies'])|set(package['devDependencies'])):
        if not (ROOT/'frontend/node_modules'/name/'package.json').is_file():report['missing_frontend'].append(name)
    report['build_present']=(ROOT/'frontend/build/index.html').is_file()
    report['ready_for_verification']=not(report['missing_python'] or report['missing_frontend'] or None in report['commands'].values())
    return report

if __name__=='__main__':
    r=check();print(json.dumps(r,indent=2));sys.exit(0 if r['ready_for_verification'] else 1)
