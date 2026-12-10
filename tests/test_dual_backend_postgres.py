"""Testes do Dual Backend (SQLite + tradução SQL para PostgreSQL, DualRow, migrador e Modo B)."""

from __future__ import annotations

from pathlib import Path

from scientiagraph.db.backend import (
    DualRow,
    is_postgres_url,
    parse_postgres_url_safe,
    table_exists,
    translate_sql_for_postgres,
)
from scientiagraph.db.connection import connect_db, init_db
from scientiagraph.db.migrator import MIGRATION_TABLE_ORDER
from scientiagraph.config import load_config


def test_postgres_sql_translation_handles_placeholders_and_upserts() -> None:
    assert is_postgres_url("postgresql://user:pass@host:5432/db")
    assert is_postgres_url("postgres://user:pass@host:5432/db")
    assert not is_postgres_url("data/scientiagraph.db")

    # PRAGMA vira no-op no Postgres
    assert translate_sql_for_postgres("PRAGMA foreign_keys = ON;") is None

    # Placeholders ? -> %s preservando '?' dentro de literais e escapando %
    q = "SELECT * FROM artigo WHERE titulo_original LIKE ? AND secao_original = 'O que?' AND nota = '100%'"
    pg = translate_sql_for_postgres(q)
    assert pg == "SELECT * FROM artigo WHERE titulo_original LIKE %s AND secao_original = 'O que?' AND nota = '100%%'"

    # INSERT OR IGNORE -> ON CONFLICT DO NOTHING
    ign = translate_sql_for_postgres("INSERT OR IGNORE INTO bronze_arquivo (arquivo_id, sha256) VALUES (?, ?)")
    assert ign is not None
    assert ign.startswith("INSERT INTO bronze_arquivo")
    assert "ON CONFLICT DO NOTHING" in ign
    assert "%s, %s" in ign

    # INSERT OR REPLACE -> ON CONFLICT (pk) DO UPDATE SET ...
    rep = translate_sql_for_postgres(
        "INSERT OR REPLACE INTO cache_reconciliacao_externa (cache_hash, provedor, resposta_json) VALUES (?, ?, ?)"
    )
    assert rep is not None
    assert "ON CONFLICT (cache_hash) DO UPDATE SET provedor = excluded.provedor, resposta_json = excluded.resposta_json" in rep

    # Parsing seguro de URL com '@' e acento na senha
    parsed = parse_postgres_url_safe("postgresql://postgres.ref:@SenhaComAcentoé123@aws-0-sa-east-1.pooler.supabase.com:5432/postgres")
    assert parsed["user"] == "postgres.ref"
    assert parsed["password"] == "@SenhaComAcentoé123"
    assert parsed["host"] == "aws-0-sa-east-1.pooler.supabase.com"
    assert parsed["port"] == 5432
    assert parsed["database"] == "postgres"
    assert parsed["ssl"] is True


def test_dual_row_matches_sqlite_row_interface() -> None:
    r = DualRow(["per_id", "sigla", "n"], ["PER-01", "ii", 754])
    assert r["per_id"] == "PER-01"
    assert r[1] == "ii"
    assert len(r) == 3
    assert dict(zip(r.keys(), r)) == {"per_id": "PER-01", "sigla": "ii", "n": 754}
    assert "sigla" in r


def test_all_29_tables_match_between_sqlite_postgres_and_migrator(tmp_path: Path) -> None:
    db_path = tmp_path / "check29.db"
    conn = connect_db(db_path)
    try:
        init_db(conn, load_config())
        assert table_exists(conn, "periodico")
        assert table_exists(conn, "cache_reconciliacao_externa")
        assert not table_exists(conn, "tabela_inexistente")
        for tbl in MIGRATION_TABLE_ORDER:
            assert table_exists(conn, tbl), f"Tabela ausente no SQLite: {tbl}"
    finally:
        conn.close()

    pg_ddl = (Path(__file__).resolve().parents[1] / "src" / "scientiagraph" / "db" / "schema_postgres.sql").read_text(encoding="utf-8")
    for tbl in MIGRATION_TABLE_ORDER:
        assert f"CREATE TABLE IF NOT EXISTS public.{tbl}" in pg_ddl, f"Tabela ausente no schema_postgres.sql: {tbl}"
        assert f"'{tbl}'" in pg_ddl, f"Tabela sem RLS no schema_postgres.sql: {tbl}"


def test_streamlit_modo_b_password_gate(tmp_path: Path, monkeypatch) -> None:
    from streamlit.testing.v1 import AppTest

    db_path = tmp_path / "cloud_gate.db"
    monkeypatch.setenv("SCIENTIAGRAPH_DB", str(db_path))
    monkeypatch.setenv("SCIENTIAGRAPH_APP_PASSWORD", "segredo_pbl3")
    app_file = Path(__file__).resolve().parents[1] / "src" / "scientiagraph" / "ui" / "app.py"

    at = AppTest.from_file(str(app_file), default_timeout=30)
    at.run()
    assert not at.exception
    # Antes de autenticar, exibe formulário de login e não carrega a barra lateral das 11 telas
    assert len(at.title) >= 1
    assert "Acesso do Grupo PBL 3" in at.title[0].value
