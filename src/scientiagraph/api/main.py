"""Ponto de entrada FastAPI do ScientiaGraph (`/api/v1/...`).

Segurança e governança:
- CORS restrito a origens locais configuradas (ou `SCIENTIAGRAPH_CORS_ORIGINS`);
- Handler global de exceções que sanitiza erros internos (jamais expõe stacktraces ou credenciais);
- Delegação integral para o motor determinístico existente em `src/scientiagraph/`.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from scientiagraph import __version__
from scientiagraph.api.routes import (
    bronze_ojs,
    curation,
    curation_entities,
    dashboard_forensic,
    gold,
    governance_exports,
    health_auth,
)

logger = logging.getLogger("scientiagraph.api")


def _allowed_origins() -> list[str]:
    env_raw = os.environ.get("SCIENTIAGRAPH_CORS_ORIGINS", "").strip()
    if env_raw:
        return [o.strip() for o in env_raw.split(",") if o.strip()]
    return [
        "http://127.0.0.1:3000",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]


def create_app() -> FastAPI:
    app = FastAPI(
        title="ScientiaGraph API",
        version=__version__,
        description=(
            "Camada REST fina `/api/v1/...` sobre o motor determinístico e auditável do ScientiaGraph "
            "(PBL 3 — PPGCI/UFES)."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_allowed_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-ScientiaGraph-Reviewer"],
    )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": str(exc.detail), "code": f"HTTP_{exc.status_code}"},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        msgs = [f"{'.'.join(str(x) for x in e.get('loc', []))}: {e.get('msg', '')}" for e in exc.errors()[:5]]
        return JSONResponse(
            status_code=422,
            content={"error": "Parâmetros inválidos na requisição.", "details": msgs, "code": "VALIDATION_ERROR"},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Erro interno não tratado na API ScientiaGraph: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": "Ocorreu um erro interno ao processar a solicitação. Nenhum dado canônico foi alterado.",
                "code": "INTERNAL_SERVER_ERROR",
            },
        )

    prefix = "/api/v1"
    app.include_router(health_auth.router, prefix=prefix)
    app.include_router(dashboard_forensic.router, prefix=prefix)
    app.include_router(bronze_ojs.router, prefix=prefix)
    app.include_router(curation.router, prefix=prefix)
    app.include_router(curation_entities.router, prefix=prefix)
    app.include_router(gold.router, prefix=prefix)
    app.include_router(governance_exports.router, prefix=prefix)

    # Em produção (container único Docker / Render), serve o build estático `frontend/dist/`
    # na mesma origem HTTPS (zero CORS, zero exposição de segredos no bundle).
    dist_env = os.environ.get("SCIENTIAGRAPH_FRONTEND_DIST", "").strip()
    if dist_env:
        dist_dir = Path(dist_env)
    else:
        dist_dir = Path(__file__).resolve().parents[3] / "frontend" / "dist"

    index_html = dist_dir / "index.html"
    if index_html.is_file():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        dist_root_resolved = dist_dir.resolve()

        @app.get("/", include_in_schema=False)
        async def serve_spa_root() -> FileResponse:
            return FileResponse(str(index_html))

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa_fallback(full_path: str) -> FileResponse:
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="Endpoint da API não encontrado.")
            candidate = (dist_dir / full_path).resolve()
            if candidate.is_file() and str(candidate).startswith(str(dist_root_resolved)):
                return FileResponse(str(candidate))
            return FileResponse(str(index_html))

    return app


app = create_app()
