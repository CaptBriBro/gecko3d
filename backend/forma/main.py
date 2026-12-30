"""FastAPI application factory; wiring only."""
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from .core.config import Settings
from .core.container import Services
from .api.routes import router
from .api.security import install_local_security
from .api.errors import install_error_handlers


def create_app(db_url=None, frontend=None, services=None):
    settings = Settings.load(db_url, frontend)
    app = FastAPI(title='Forma Maker Studio', version='2.23.0-dev.16')
    app.state.settings = settings
    app.state.services = services or Services.build(settings)
    install_local_security(app, settings.allowed_hosts)
    install_error_handlers(app)
    app.include_router(router)
    if settings.frontend.is_dir():
        app.mount('/', StaticFiles(directory=settings.frontend, html=True), name='frontend')
    return app


app = create_app()
