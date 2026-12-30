"""Optional local operator CLI; never expose arbitrary decks or binaries over HTTP."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from ..domain.models import Project
from ..domain.spice import SpiceRecipe
from .spice_simulation import export_spice


def run_ngspice(project: Project, recipe: SpiceRecipe):
    deck=export_spice(project,recipe)
    exe=shutil.which('ngspice')
    if exe is None:raise RuntimeError('ngspice non installato; disponibile export .cir')
    with tempfile.TemporaryDirectory(prefix='forma-ngspice-') as tmp:
        d=Path(tmp);(d/'circuit.cir').write_text(deck,encoding='ascii')
        # -n skips user initialization; only internally generated netlist accepted.
        env={k:os.environ[k] for k in ('PATH','SystemRoot','WINDIR','LD_LIBRARY_PATH') if k in os.environ}
        env.update(HOME=tmp,USERPROFILE=tmp,LC_ALL='C')
        try:
            with (d/'process.log').open('wb') as log:
                proc=subprocess.run([exe,'-n','-b','-r','result.raw','circuit.cir'],cwd=d,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,timeout=30,check=False)
        except subprocess.TimeoutExpired:raise RuntimeError('Timeout ngspice (30 s)') from None
        raw=d/'result.raw';log=d/'process.log'
        if proc.returncode or not raw.is_file() or raw.stat().st_size==0:raise RuntimeError('ngspice non ha prodotto un risultato valido; verificare il deck localmente')
        if raw.stat().st_size>64_000_000 or log.stat().st_size>2_000_000:raise RuntimeError('Output ngspice oltre il limite di lettura')
        return {'raw':raw.read_bytes(),'log':log.read_bytes(),'spice':deck}


def main():
    ap=argparse.ArgumentParser(description='Esecuzione locale esplicita, solo ricette Forma')
    ap.add_argument('project',type=Path);ap.add_argument('recipe',type=Path);ap.add_argument('output',type=Path);args=ap.parse_args()
    r=run_ngspice(Project.model_validate_json(args.project.read_text()),SpiceRecipe.model_validate_json(args.recipe.read_text()))
    args.output.mkdir(parents=True,exist_ok=False)
    for name,value in [('result.raw',r['raw']),('ngspice.log',r['log']),('circuit.cir',r['spice'].encode('ascii'))]: (args.output/name).write_bytes(value)

if __name__=='__main__':main()
