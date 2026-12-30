"""Tripo3D endpoints: thin wiring to mimir ``tripo3d`` through ``TripoProgetto``. Local-only like all /api routes
(host check + session token for writes). Errors never echo provider messages: they may hold signed URLs."""
from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from tripo3d import HostNonAmmesso, ImpostazioniTripo
from ...services.tripo_progetto import TripoProgetto

router = APIRouter(tags=['tripo'])
MAX_FOTO = 20 * 1024 * 1024


def tripo(request: Request) -> TripoProgetto:
    state = request.app.state
    if getattr(state, 'tripo', None) is None:
        root = state.settings.organic_data
        if root is None: raise ValueError('Archivio organico non configurato')
        state.tripo = TripoProgetto(root.parent, root)
    return state.tripo


async def guarded(call):
    """Known validation messages pass through; anything else becomes the exception class name only."""
    try:
        return await call()
    except HostNonAmmesso as e:
        return JSONResponse({'detail': str(e), 'host': e.host, 'code': 'host_storage'}, status_code=409)
    except ValidationError as e:
        return JSONResponse({'detail': 'Argomenti non accettati dallo schema Tripo: ' + '; '.join(x['msg'] for x in e.errors()[:3])}, status_code=400)
    except ValueError as e:
        msg = str(e)
        if 'http' in msg.lower() or len(msg) > 300: msg = 'Operazione non riuscita (' + type(e).__name__ + ')'
        return JSONResponse({'detail': msg}, status_code=400)
    except Exception as e:
        return JSONResponse({'detail': 'Operazione Tripo non conclusa (' + type(e).__name__ + '). Controllare la libreria prima di ripetere.'}, status_code=502)


@router.get('/tripo/status')
async def status(request: Request):
    t = tripo(request)
    return {**t.gestore.stato_pubblico(), 'settings': t.impostazioni.leggi().model_dump()}


@router.post('/tripo/connect')
async def connect(request: Request):
    return await guarded(lambda: tripo(request).gestore.collega(attendi_s=3))


@router.post('/tripo/logout')
async def logout(request: Request):
    return await tripo(request).gestore.scollega(dimentica=True)


@router.get('/tripo/settings')
def get_settings(request: Request):
    return tripo(request).impostazioni.leggi()


@router.put('/tripo/settings')
def put_settings(request: Request, settings: ImpostazioniTripo):
    return tripo(request).impostazioni.salva(settings)


@router.post('/tripo/storage-hosts/approve')
def approve_host(request: Request, host: str = Form(...)):
    return tripo(request).impostazioni.ammetti_host(host)


@router.post('/tripo/generate/propose')
async def propose_generation(request: Request, front: UploadFile = File(...), left: UploadFile | None = File(None),
                             back: UploadFile | None = File(None), right: UploadFile | None = File(None)):
    viste = {}
    for nome, f in (('front', front), ('left', left), ('back', back), ('right', right)):
        if f is None: continue
        data = await f.read(MAX_FOTO + 1)
        if data: viste[nome] = data
    return await guarded(lambda: tripo(request).flusso.prepara_generazione(viste))


@router.post('/tripo/generate/approve')
async def approve_generation(request: Request, plan_id: str = Form(...), confirmed: bool = Form(False)):
    return await guarded(lambda: tripo(request).flusso.esegui_generazione(plan_id, confermato=confirmed))


@router.post('/tripo/texture/propose')
async def propose_texture(request: Request, ref: str = Form(...), pbr: bool = Form(False)):
    return await guarded(lambda: tripo(request).flusso.prepara_texture(ref, pbr=pbr))


@router.post('/tripo/texture/approve')
async def approve_texture(request: Request, plan_id: str = Form(...), confirmed: bool = Form(False)):
    return await guarded(lambda: tripo(request).flusso.esegui_texture(plan_id, confermato=confirmed))


@router.post('/tripo/plans/cancel')
def cancel_plan(request: Request, plan_id: str = Form(...)):
    tripo(request).flusso.annulla(plan_id); return {'ok': True}


@router.get('/tripo/tasks/{ref}')
async def task_status(request: Request, ref: str):
    return await guarded(lambda: tripo(request).flusso.stato(ref))


@router.get('/tripo/library')
async def library(request: Request, project_id: str | None = None, cursor: str | None = None):
    t = tripo(request)
    async def run():
        out = await t.flusso.elenca(cursor)
        imported = set(t.imported_refs(project_id)) if project_id else set()
        return {**out, 'voci': [{**v, 'importato': v['id'] in imported} for v in out['voci']]}
    return await guarded(run)


@router.get('/tripo/library/{ref}/preview')
async def preview(request: Request, ref: str):
    async def run():
        data, mime = await tripo(request).flusso.anteprima(ref)
        return Response(data, media_type=mime, headers={'Cache-Control': 'no-store'})
    return await guarded(run)


@router.post('/tripo/import/propose')
async def propose_import(request: Request, ref: str = Form(...)):
    return await guarded(lambda: tripo(request).flusso.prepara_import(ref))


@router.post('/tripo/import/approve')
async def approve_import(request: Request, project_id: str = Form(...), plan_id: str = Form(...), size_mm: float = Form(...),
                         name: str | None = Form(None), confirmed: bool = Form(False)):
    request.app.state.services.projects.get(project_id)
    return await guarded(lambda: tripo(request).importa(project_id, plan_id, lato_mm=size_mm, nome=name, confermato=confirmed))
