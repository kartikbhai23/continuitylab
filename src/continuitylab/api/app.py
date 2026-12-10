"""FastAPI application factory for the local ContinuityLab API.

Binds 127.0.0.1 by default (local-first; see SECURITY.md). Serves the built
dashboard as static output when present, otherwise the API-only mode is used
(the Vite dev server proxies to the API during development).
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Iterator

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import __version__
from ..config import Project
from ..core.errors import ConfigError, ContinuityLabError
from ..services import ProjectServices
from .jobs import JobManager
from .routes import router, set_app_state


def create_app(project_dir: Path, *, dashboard_dist: Path | None = None) -> FastAPI:
    """Build the API app for a project directory."""
    try:
        project = Project(project_dir)
    except ConfigError as exc:
        raise ConfigError(f"cannot serve API: {exc}") from exc

    services = ProjectServices(project)
    jobs = JobManager(max_workers=2)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Iterator[None]:
        try:
            yield
        finally:
            jobs.shutdown()
            services.close()

    app = FastAPI(
        title="ContinuityLab API",
        version=__version__,
        description="Local-first cross-version gameplay compatibility laboratory.",
        lifespan=lifespan,
    )
    set_app_state(services, jobs)
    app.include_router(router)

    # Exception handler: map domain errors to JSON with stable codes.
    from fastapi import Request
    from fastapi.responses import JSONResponse as _JSON

    @app.exception_handler(ContinuityLabError)
    async def cl_error_handler(request: Request, exc: ContinuityLabError) -> _JSON:
        return _JSON(status_code=400, content={"code": exc.code, "message": exc.message})

    # Serve the built dashboard if present (SPA fallback to index.html).
    dist = Path(dashboard_dist) if dashboard_dist else Path(__file__).parents[3] / "dashboard" / "dist"
    if (dist / "index.html").is_file():
        app.mount(
            "/",
            StaticFiles(directory=str(dist), html=True),
            name="dashboard",
        )
    else:

        @app.get("/")
        def root() -> JSONResponse:
            return JSONResponse({
                "name": "ContinuityLab API",
                "version": __version__,
                "dashboard": "not built (run `npm run build` in dashboard/)",
                "api_docs": "/docs",
            })

    return app