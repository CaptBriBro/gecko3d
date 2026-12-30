from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from ..core.errors import Conflict, NotFound, InvalidInput
from ..cad.progress import Cancelled


# Italian text for the most common pydantic validation errors; the response keeps FastAPI's
# shape ({'detail': [{loc, msg, type, ...}]}), only ``msg`` is translated (unknown types keep
# the original English text). ``value_error`` messages (our own validators) are already Italian.
_TYPE_TYPES = {'int_type': 'un numero intero', 'int_parsing': 'un numero intero', 'int_from_float': 'un numero intero',
               'float_type': 'un numero', 'float_parsing': 'un numero', 'bool_type': 'vero o falso',
               'bool_parsing': 'vero o falso', 'string_type': 'un testo', 'dict_type': 'un oggetto',
               'model_type': 'un oggetto', 'list_type': 'un elenco'}


def _num(v):
    return f'{v:g}' if isinstance(v, (int, float)) else str(v)


def italian_message(err: dict) -> str:
    t, ctx = err.get('type', ''), err.get('ctx') or {}
    if t == 'greater_than_equal':
        text = f'deve essere almeno {_num(ctx.get("ge"))}'
    elif t == 'greater_than':
        text = f'deve essere maggiore di {_num(ctx.get("gt"))}'
    elif t == 'less_than_equal':
        text = f'deve essere al massimo {_num(ctx.get("le"))}'
    elif t == 'less_than':
        text = f'deve essere minore di {_num(ctx.get("lt"))}'
    elif t == 'missing':
        text = 'campo obbligatorio mancante'
    elif t in _TYPE_TYPES:
        text = f'deve essere {_TYPE_TYPES[t]}'
    elif t == 'string_too_long':
        text = f'testo troppo lungo (al massimo {_num(ctx.get("max_length"))} caratteri)'
    elif t == 'string_too_short':
        text = f'testo troppo corto (almeno {_num(ctx.get("min_length"))} caratteri)'
    elif t in ('too_long', 'too_short'):
        text = (f'troppi elementi (al massimo {_num(ctx.get("max_length"))})' if t == 'too_long'
                else f'elementi insufficienti (almeno {_num(ctx.get("min_length"))})')
    elif t in ('literal_error', 'enum'):
        text = f'valore non ammesso (ammessi: {ctx.get("expected", "?")})'
    elif t == 'extra_forbidden':
        text = 'campo non previsto'
    elif t == 'value_error':
        msg = str(err.get('msg', ''))
        return msg[len('Value error, '):] if msg.startswith('Value error, ') else msg
    else:
        return str(err.get('msg', ''))
    loc = [str(x) for x in err.get('loc', ()) if x not in ('body', 'query', 'path')]
    return f'{".".join(loc)}: {text}' if loc else text[:1].upper() + text[1:]


def install_error_handlers(app: FastAPI):
    async def validation(request: Request, exc: RequestValidationError):
        errs = jsonable_encoder(exc.errors())
        for e in errs:
            try:
                e['msg'] = italian_message(e)
            except Exception:        # never let a translation break the error response
                pass
        return JSONResponse({'detail': errs}, status_code=422)

    app.add_exception_handler(RequestValidationError, validation)

    async def invalid(request: Request, exc: Exception):
        return JSONResponse({'detail': str(exc)}, status_code=400)

    async def missing(request: Request, exc: Exception):
        return JSONResponse({'detail': str(exc)}, status_code=404)

    async def conflict(request: Request, exc: Exception):
        return JSONResponse({'detail': str(exc)}, status_code=409)

    app.add_exception_handler(ValueError, invalid)
    app.add_exception_handler(InvalidInput, invalid)
    app.add_exception_handler(NotFound, missing)
    app.add_exception_handler(Conflict, conflict)

    async def cancelled(request: Request, exc: Exception):
        return JSONResponse({'detail': str(exc) or 'Calcolo annullato', 'cancelled': True}, status_code=409)

    app.add_exception_handler(Cancelled, cancelled)
