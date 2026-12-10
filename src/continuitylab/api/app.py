"""FastAPI application factory for the local ContinuityLab API.

Binds 127.0.0.1 by default (local-first; see SECURITY.md). Serves the built
dashboard as static output when present, otherwise the API-only mode is used
(the Vite dev server proxies to the API during development).
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import Sequence
from pathlib import Path
from typing import Iterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .. import __version__
from ..config import Project
from ..core.errors import ConfigError, ContinuityLabError
from ..services import ProjectServices
from .jobs import JobManager
from .routes import router, set_app_state

#: Hosts accepted by the API's Host-header validation (DNS-rebinding defence).
DEFAULT_ALLOWED_HOSTS = ("localhost", "127.0.0.1", "[::1]")

#: Request bodies above this size are rejected with 413 (RELEASE_AUDIT F-29).
#: Control-plane JSON (scenarios, contracts, runs) is far below this; the cap
#: exists to bound memory on a local, trusted-user API.
MAX_REQUEST_BODY_BYTES = 4 * 1024 * 1024


class _RequestBodyLimit:
    """ASGI middleware capping request bodies (Content-Length and streamed)."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {key: value for key, value in scope.get("headers") or []}
        declared = headers.get(b"content-length")
        if declared:
            try:
                if int(declared) > MAX_REQUEST_BODY_BYTES:
                    await _send_payload_too_large(send)
                    return
            except ValueError:
                pass
        seen = 0

        async def limited_receive():
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > MAX_REQUEST_BODY_BYTES:
                    raise HTTPException(
                        status_code=413, detail="request body too large"
                    )
            return message

        await self.app(scope, limited_receive, send)


async def _send_payload_too_large(send) -> None:
    body = b'{"detail":"request body too large"}'
    await send({
        "type": "http.response.start",
        "status": 413,
        "headers": [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode()),
        ],
    })
    await send({"type": "http.response.body", "body": body})


def create_app(
    project_dir: Path,
    *,
    dashboard_dist: Path | None = None,
    allowed_hosts: Sequence[str] | None = None,
) -> FastAPI:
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
    # Body-size cap is registered first so the Host check stays outermost.
    app.add_middleware(_RequestBodyLimit)
    # Host-header validation: a remote page cannot DNS-rebind the victim's
    # browser into issuing requests to this localhost API with an
    # attacker-controlled Host header (SECURITY.md §2.2). Requests whose Host
    # is not an allowed local name are rejected with 400 before routing.
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=list(allowed_hosts) if allowed_hosts else list(DEFAULT_ALLOWED_HOSTS),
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
    # Resolution order: explicit argument → dashboard bundled inside the
    # installed package (wheel/sdist) → dashboard built in a source checkout.
    if dashboard_dist:
        dist = Path(dashboard_dist)
    else:
        bundled = Path(__file__).parents[1] / "dashboard" / "dist"
        repo = Path(__file__).parents[3] / "dashboard" / "dist"
        dist = bundled if (bundled / "index.html").is_file() else repo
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