"""Local-only HTTP boundary. Not an authentication system for cloud deployment."""
import secrets
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from .session import router as session_router


def install_local_security(app: FastAPI, allowed_hosts: tuple[str, ...]):
    app.state.session_token = secrets.token_urlsafe(32)

    @app.middleware('http')
    async def local_only(req: Request, call_next):
        host = req.headers.get('host', '').split(':')[0]
        if host not in allowed_hosts:
            return JSONResponse({'detail': 'Local host only'}, status_code=403)
        if req.url.path.startswith('/api') and req.method not in ('GET', 'HEAD', 'OPTIONS'):
            candidate = req.headers.get('x-forma-token', '')
            if not secrets.compare_digest(candidate, app.state.session_token) or req.headers.get('sec-fetch-site') == 'cross-site':
                return JSONResponse({'detail': 'Invalid local session'}, status_code=403)
        response = await call_next(req)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        if req.url.path.startswith('/_app/immutable/'):
            response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
        else:
            response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
            response.headers['Pragma'] = 'no-cache'
        return response

    app.include_router(session_router)
