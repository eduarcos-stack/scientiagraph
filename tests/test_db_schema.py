"""Testes do modelo relacional físico SQLite (integridade referencial, constraints e seeding)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from scientiagraph.config import AppConfig
from scientiagraph.db.connection import connect_db, init_db, start_run


def test_schema_creates_all_tables_and_seeds_references(tmp_path: Path, app_config: AppConfig) -> None:
    db = tmp_path / "schema_test.db"
    conn = connect_db(db)
    init_db(conn, app_config)

    tables = {
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }
    expected_tables = {
        "execucao_pipeline",
        "divergencia_metodologica",
        "bronze_arquivo",
        "bronze_esquema_aba",
        "bronze_registro_bruto",
        "instituicao",
        "periodico",
        "fasciculo",
        "artigo",
        "registro_editorial_original",
        "autor",
        "ocorrencia_autoria",
        "ocorrencia_instituicao",
        "categoria_tematica",
        "termo_autoridade",
        "palavra_chave",
        "termo_titulo",
        "achado_validacao",
        "candidato_reconciliacao",
        "decisao_curadoria",
        "historico_openrefine",
        "cache_semantico_llm",
        "esquema_periodizacao",
        "gold_presenca",
        "gold_movimentacao",
        "gold_jaccard",
        "gold_layout_no",
        "gold_hipotese_abdutiva",
    }
    assert expected_tables.issubset(tables)

    # 20 periódicos do funil (17 no corpus, 6 no subconjunto estrito)
    assert conn.execute("SELECT COUNT(*) FROM periodico").fetchone()[0] == 20
    assert conn.execute("SELECT COUNT(*) FROM periodico WHERE in_corpus_17 = 1").fetchone()[0] == 17
    assert conn.execute("SELECT COUNT(*) FROM periodico WHERE in_strict_6_subset = 1").fetchone()[0] == 6

    # 3 esquemas de periodização configuráveis (DIV-M1)
    assert conn.execute("SELECT COUNT(*) FROM esquema_periodizacao").fetchone()[0] == 3
    assert conn.execute("SELECT esquema_id FROM esquema_periodizacao WHERE eh_padrao = 1").fetchone()[0] == "bienal_2016_2025"

    # Divergências registradas formalmente
    assert conn.execute("SELECT COUNT(*) FROM divergencia_metodologica").fetchone()[0] >= 8

    # Re-execução idempotente de init_db
    init_db(conn, app_config)
    assert conn.execute("SELECT COUNT(*) FROM periodico").fetchone()[0] == 20
    conn.close()


def test_gold_movimentacao_rejects_self_loops_and_fk_enforced(tmp_path: Path, app_config: AppConfig) -> None:
    conn = connect_db(tmp_path / "fk_test.db")
    init_db(conn, app_config)
    run_id = start_run(conn, stage="gold_build", config_hash=app_config.config_hash)

    # Autolaço (per_origem_id == per_destino_id) deve falhar por CHECK constraint
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO gold_movimentacao (
                mov_id, run_id, esquema_id, entidade_tipo, entidade_id,
                periodo_origem, periodo_destino, per_origem_id, per_destino_id, eh_circulacao_nova
            ) VALUES ('MOV-1', ?, 'bienal_2016_2025', 'autor', 'AUT-1', 'P1', 'P2', 'PER-01', 'PER-01', 1)
            """,
            (run_id,),
        )

    # Foreign key inválida deve falhar
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO artigo (
                art_id, per_id, id_editorial_principal, titulo_original, created_at, updated_at
            ) VALUES ('ART-X', 'PER-999', 'X-1', 'Teste', '2026-01-01', '2026-01-01')
            """
        )
    conn.close()
