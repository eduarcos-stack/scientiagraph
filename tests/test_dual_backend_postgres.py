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


def test_postgres_executemany_multi_row_batching() -> None:
    """Garante que `PostgresCompatConnection.executemany` agrupa INSERTs em lotes multi-linha (WAN/Supabase)."""
    from scientiagraph.db.backend import PostgresCompatConnection

    executed: list[tuple[str, tuple]] = []

    class _FakeCur:
        description = None

        def execute(self, sql: str, params: tuple = ()) -> None:
            executed.append((sql, params))

        def executemany(self, sql: str, params_seq) -> None:
            executed.append((f"FALLBACK:{sql}", tuple(params_seq)))

    class _FakeRawConn:
        def cursor(self) -> _FakeCur:
            return _FakeCur()

    pg = PostgresCompatConnection(_FakeRawConn(), driver_name="pg8000")
    rows = [(f"ID-{i}", f"val-{i}") for i in range(605)]
    pg.executemany("INSERT OR IGNORE INTO foo (id, val) VALUES (?, ?)", rows)

    # 605 linhas em chunks de 300 -> 3 chamadas (300 + 300 + 5), não 605 round-trips!
    assert len(executed) == 3
    assert len(executed[0][1]) == 600
    assert len(executed[1][1]) == 600
    assert len(executed[2][1]) == 10
    assert "ON CONFLICT DO NOTHING" in executed[0][0]
    assert not executed[0][0].startswith("FALLBACK:")


def test_export_gold_products_from_db_and_sprint5_db_fallback(tmp_path: Path) -> None:
    """Garante exportação Gold+Gephi e leitura de Sprint 5 / Quadro Abdutivo direto do banco (sem disco prévio)."""
    import json
    from scientiagraph.config import load_config
    from scientiagraph.db.connection import connect_db, finish_run, init_db, start_run, utc_now_iso
    from scientiagraph.gold.abductive import build_abductive_markdown, seed_bloco1_candidate_hypotheses
    from scientiagraph.gold.gephi_exporter import export_gold_products_from_db
    from scientiagraph.gold.jaccard import build_jaccard_matrix
    from scientiagraph.gold.movements import build_movement_networks
    from scientiagraph.gold.presence import build_author_presence, load_periodization_scheme
    from scientiagraph.ui.pages_analysis import _load_sprint5_analytics

    db_path = tmp_path / "cloud_gold.db"
    cfg = load_config()
    conn = connect_db(db_path)
    init_db(conn, cfg)
    now = utc_now_iso()
    run_id = start_run(conn, stage="gold_build", config_hash=cfg.config_hash)

    # Cria 1 arquivo Bronze + 2 artigos em P1 (2017) e P2 (2019) para o mesmo autor (PER-01 -> PER-02)
    conn.execute(
        "INSERT INTO bronze_arquivo (arquivo_id, run_id, caminho_relativo, caminho_absoluto, nome_arquivo, extensao, tamanho_bytes, sha256, papel_detectado, ingested_at) "
        "VALUES ('ARQ-1', ?, 'a.xlsx', '/tmp/a.xlsx', 'a.xlsx', '.xlsx', 10, 'abc', 'planilha_principal', ?)",
        (run_id, now),
    )
    conn.execute(
        "INSERT INTO autor (aut_id, nome_canonico, desambiguacao_metodo, ativo, created_at, updated_at) "
        "VALUES ('AUT-1', 'Maria Silva', 'orcid', 1, ?, ?)",
        (now, now),
    )
    for idx, (art_id, per_id, ano) in enumerate([("ART-1", "PER-01", 2017), ("ART-2", "PER-02", 2019)], start=1):
        conn.execute(
            "INSERT INTO bronze_registro_bruto (bruto_id, arquivo_id, aba_ou_tabela, numero_linha, payload_json, row_sha256, ingested_at) "
            "VALUES (?, 'ARQ-1', 'Artigos', ?, '{}', ?, ?)",
            (f"BRT-{idx}", idx, f"sha-{idx}", now),
        )
        conn.execute(
            "INSERT INTO artigo (art_id, per_id, id_editorial_principal, ano, titulo_original, titulo_normalizado, elegivel_flag, status_validacao, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, 'T', 't', 1, 'confirmado', ?, ?)",
            (art_id, per_id, art_id, ano, now, now),
        )
        conn.execute(
            "INSERT INTO registro_editorial_original (reg_ed_id, art_id, arquivo_id, bruto_id, per_id, id_editorial_original, titulo_original, ingested_at) "
            "VALUES (?, ?, 'ARQ-1', ?, ?, ?, 'T', ?)",
            (f"REG-{art_id}", art_id, f"BRT-{idx}", per_id, art_id, now),
        )
        conn.execute(
            "INSERT INTO ocorrencia_autoria (oco_id, id_autoria_original, art_id, reg_ed_id, aut_id, ordem, nome_original, nome_normalizado, arquivo_id, bruto_id) "
            "VALUES (?, ?, ?, ?, 'AUT-1', 1, 'Maria Silva', 'maria silva', 'ARQ-1', ?)",
            (f"OCO-{art_id}", f"OA-{art_id}", art_id, f"REG-{art_id}", f"BRT-{idx}"),
        )
    conn.commit()

    scheme = load_periodization_scheme(conn, "bienal_2016_2025")
    build_author_presence(conn, run_id, scheme)
    build_movement_networks(conn, run_id, scheme)
    build_jaccard_matrix(conn, run_id, scheme)

    # Exporta direto do banco para diretório totalmente novo (simula disco efêmero no Streamlit Cloud)
    out_dir = tmp_path / "fresh_gold"
    res = export_gold_products_from_db(conn, "bienal_2016_2025", out_dir)
    assert (out_dir / "bienal_2016_2025" / "gephi" / "rede_movimentacao_P1_P2.gexf").exists()
    assert (out_dir / "bienal_2016_2025" / "gephi" / "rede_movimentacao_P1_P2.graphml").exists()
    assert (out_dir / "bienal_2016_2025" / "tabelas" / "presenca_autores_periodico_periodo.csv").exists()
    assert (out_dir / "bienal_2016_2025" / "tabelas" / "movimentacoes_autores.csv").exists()
    assert (out_dir / "bienal_2016_2025" / "tabelas" / "jaccard_17x17_matriz.csv").exists()
    assert (out_dir / "bienal_2016_2025" / "parquet" / "gold_movimentacao.parquet").exists()
    assert len(res["networks_gephi"]) == 4

    # Testa Quadro Abdutivo direto do banco
    seed_bloco1_candidate_hypotheses(conn)
    md = build_abductive_markdown(conn)
    assert "HIP-B1-01" in md and "Quadro de Interpretação Abdutiva" in md

    # Testa fallback Sprint 5 via `execucao_pipeline.summary_json`
    s5_run = start_run(conn, stage="gold_build", config_hash=cfg.config_hash, notes="analytics_s5:esquema_inexistente_no_disco")
    finish_run(
        conn,
        s5_run,
        status="completed",
        summary={"run_id": s5_run, "trajetorias_e_indicadores": {"trajetorias_por_transicao": []}},
    )
    loaded, src = _load_sprint5_analytics(conn, "esquema_inexistente_no_disco")
    assert loaded is not None
    assert loaded["run_id"] == s5_run
    assert "execucao_pipeline" in src
    conn.close()
