"""Endpoints de saúde e autenticação Modo B (`/api/v1/health`, `/api/v1/auth/login`, `/api/v1/auth/me`)."""

from __future__ import annotations

import hmac
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from scientiagraph import __version__
from scientiagraph.api.deps import (
    create_session_token,
    get_active_reviewer,
    get_backend_label,
    get_db,
    get_expected_app_password,
    is_auth_required,
)
from scientiagraph.api.schemas import HealthResponse, LoginRequest, LoginResponse, MeResponse

router = APIRouter(tags=["health-auth"])


@router.get("/livez")
def livez() -> dict[str, Any]:
    """Sonda leve de liveness para Render/Docker (não abre conexão no PostgreSQL)."""
    return {
        "status": "ok",
        "version": __version__,
        "backend": get_backend_label(),
        "auth_required": is_auth_required(),
    }


@router.get("/health", response_model=HealthResponse)
def health(conn: Any = Depends(get_db)) -> HealthResponse:
    row = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM artigo) AS n_art,
            (SELECT COUNT(DISTINCT per_id) FROM artigo) AS n_per
        """
    ).fetchone()
    return HealthResponse(
        status="ok",
        version=__version__,
        backend=get_backend_label(),  # type: ignore[arg-type]
        auth_required=is_auth_required(),
        articles_count=int(row["n_art"] or 0),
        journals_active=int(row["n_per"] or 0),
    )


@router.post("/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest) -> LoginResponse:
    expected = get_expected_app_password()
    if expected and not hmac.compare_digest(payload.password.strip(), expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Senha incorreta para acesso colaborativo ao ScientiaGraph.",
        )
    token = create_session_token(payload.reviewer)
    return LoginResponse(
        token=token,
        reviewer=payload.reviewer.strip(),
        backend=get_backend_label(),  # type: ignore[arg-type]
        auth_required=is_auth_required(),
    )


@router.get("/auth/me", response_model=MeResponse)
def me(reviewer: str = Depends(get_active_reviewer)) -> MeResponse:
    return MeResponse(
        reviewer=reviewer,
        backend=get_backend_label(),  # type: ignore[arg-type]
        auth_required=is_auth_required(),
    )
