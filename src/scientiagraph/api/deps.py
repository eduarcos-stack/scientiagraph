"""Dependências compartilhadas da API FastAPI (conexão Dual Backend + autenticação Modo B)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Generator, Optional

from fastapi import Depends, Header, HTTPException, status

from scientiagraph.config import load_config
from scientiagraph.db.backend import is_postgres_url, table_exists
from scientiagraph.db.connection import connect_db, init_db, resolve_db_target

# Chave efêmera de assinatura HMAC (pode ser fixada via env em produção multi-worker)
_SIGNING_SECRET = os.environ.get("SCIENTIAGRAPH_AUTH_SECRET") or secrets.token_hex(32)


def get_expected_app_password() -> str:
    return os.environ.get("SCIENTIAGRAPH_APP_PASSWORD", "").strip().strip('"').strip("'").strip()


def is_auth_required() -> bool:
    return bool(get_expected_app_password())


def get_backend_label() -> str:
    target = resolve_db_target()
    return "postgres" if is_postgres_url(target) else "sqlite"


def create_session_token(reviewer: str, ttl_seconds: int = 86400) -> str:
    payload = {
        "reviewer": reviewer.strip(),
        "exp": int(time.time()) + ttl_seconds,
    }
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_SIGNING_SECRET.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: str) -> Optional[str]:
    if not token or "." not in token:
        return None
    b64, sig = token.rsplit(".", 1)
    expected = hmac.new(_SIGNING_SECRET.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    pad = "=" * (-len(b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(b64 + pad).decode("utf-8"))
    except Exception:
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    reviewer = str(payload.get("reviewer") or "").strip()
    return reviewer or None


def get_db() -> Generator[Any, None, None]:
    """Fornece conexão SQLite ou PostgreSQL (Supabase) por requisição, garantindo fechamento limpo."""
    conn = connect_db()
    try:
        if not table_exists(conn, "periodico"):
            init_db(conn, load_config())
        yield conn
    finally:
        conn.close()


def get_active_reviewer(
    authorization: Optional[str] = Header(default=None),
    x_scientiagraph_reviewer: Optional[str] = Header(default=None, alias="X-ScientiaGraph-Reviewer"),
) -> str:
    """Resolve o revisor autenticado; no Modo B (`SCIENTIAGRAPH_APP_PASSWORD` ativo), exige token Bearer válido."""
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()

    if is_auth_required():
        reviewer = verify_session_token(token)
        if not reviewer:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Autenticação obrigatória no Modo B. Faça login com seu nome de revisor e senha do grupo.",
            )
        return reviewer

    if token:
        verified = verify_session_token(token)
        if verified:
            return verified
    if x_scientiagraph_reviewer and x_scientiagraph_reviewer.strip():
        return x_scientiagraph_reviewer.strip()
    return "pesquisador"
