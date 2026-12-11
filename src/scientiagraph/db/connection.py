"""Gerenciamento de conexão Dual Backend (SQLite + PostgreSQL/Supabase), DDL idempotente e governança."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from scientiagraph import __version__
from scientiagraph.config import AppConfig
from scientiagraph.db.backend import (
    PostgresCompatConnection,
    connect_postgres,
    is_postgres_url,
    table_exists,
)


SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_POSTGRES_PATH = Path(__file__).with_name("schema_postgres.sql")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_db_target(db_target: Path | str | None = None) -> Path | str:
    """Resolve o alvo de banco priorizando argumento explícito ou variável `SCIENTIAGRAPH_DATABASE_URL`."""
    if db_target is not None:
        s = str(db_target).strip()
        if is_postgres_url(s):
            return s
        return Path(s)
    env_pg = os.environ.get("SCIENTIAGRAPH_DATABASE_URL", "").strip().strip('"').strip("'").strip()
    if is_postgres_url(env_pg):
        return env_pg
    return Path(os.environ.get("SCIENTIAGRAPH_DB", "data/scientiagraph.db"))


def connect_db(db_path: Path | str | None = None) -> sqlite3.Connection | PostgresCompatConnection:
    target = resolve_db_target(db_path)
    if is_postgres_url(target):
        return connect_postgres(str(target))
    p = Path(target)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(conn: Any, config: Optional[AppConfig] = None, *, force_ddl: bool = False) -> None:
    """Inicializa todas as tabelas do esquema físico de forma idempotente (SQLite ou PostgreSQL)."""
    if getattr(conn, "backend_name", "sqlite") == "postgres":
        if force_ddl or not (table_exists(conn, "periodico") and table_exists(conn, "cache_reconciliacao_externa")):
            ddl = SCHEMA_POSTGRES_PATH.read_text(encoding="utf-8")
            conn.executescript(ddl)
    else:
        ddl = SCHEMA_PATH.read_text(encoding="utf-8")
        conn.executescript(ddl)
        conn.execute("PRAGMA foreign_keys = ON;")
    if config is not None:
        seed_reference_tables(conn, config)
    conn.commit()


def seed_reference_tables(conn: sqlite3.Connection, config: AppConfig) -> None:
    """Popula/atualiza tabelas de referência (periodico, esquema_periodizacao, divergencias) de modo idempotente."""
    now = utc_now_iso()
    for j in config.journals.journals:
        conn.execute(
            """
            INSERT INTO periodico (
                per_id, sigla, prefixo_id, titulo, issn_impresso, issn_eletronico,
                instituicao_editora_original, qualis_2017_2020, qualis_2021_2024,
                url_portal, endpoint_oai, in_corpus_17, in_strict_6_subset,
                c5_tolerancia_flag, nota_cobertura, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(per_id) DO UPDATE SET
                titulo = excluded.titulo,
                issn_impresso = excluded.issn_impresso,
                issn_eletronico = excluded.issn_eletronico,
                instituicao_editora_original = excluded.instituicao_editora_original,
                qualis_2017_2020 = excluded.qualis_2017_2020,
                qualis_2021_2024 = excluded.qualis_2021_2024,
                url_portal = excluded.url_portal,
                endpoint_oai = excluded.endpoint_oai,
                in_corpus_17 = excluded.in_corpus_17,
                in_strict_6_subset = excluded.in_strict_6_subset,
                c5_tolerancia_flag = excluded.c5_tolerancia_flag,
                nota_cobertura = excluded.nota_cobertura,
                updated_at = excluded.updated_at
            """,
            (
                j.per_id,
                j.sigla,
                j.prefixo_id,
                j.titulo,
                j.issn_impresso,
                j.issn_eletronico,
                j.instituicao_editora,
                j.qualis_2017_2020,
                j.qualis_2021_2024,
                j.url_portal,
                j.endpoint_oai,
                1 if j.in_corpus_17 else 0,
                1 if j.in_strict_6_subset else 0,
                1 if j.c5_tolerancia_flag else 0,
                j.nota_cobertura,
                now,
                now,
            ),
        )

    for esquema_id, sch in config.periodizations.schemes.items():
        conn.execute(
            """
            INSERT INTO esquema_periodizacao (
                esquema_id, nome, descricao, source_reference, eh_padrao,
                periodos_json, jaccard_range_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(esquema_id) DO UPDATE SET
                nome = excluded.nome,
                descricao = excluded.descricao,
                source_reference = excluded.source_reference,
                eh_padrao = excluded.eh_padrao,
                periodos_json = excluded.periodos_json,
                jaccard_range_json = excluded.jaccard_range_json
            """,
            (
                esquema_id,
                sch.nome,
                sch.descricao,
                sch.source_reference,
                1 if esquema_id == config.periodizations.default_scheme else 0,
                json.dumps([p.model_dump() for p in sch.periods], ensure_ascii=False),
                json.dumps(list(sch.jaccard_year_range)),
                now,
            ),
        )

    _seed_known_divergences(conn, now)


def _seed_known_divergences(conn: sqlite3.Connection, now: str) -> None:
    divergences = [
        (
            "DIV-001", "metodologica", "DIV-M1",
            "Periodização analítica: 5 biênios 2016-2025 vs 4 períodos Qualis 2015-2025 vs 4 estratos piloto",
            "Especificação §9-10 adota P1..P5 bienais (2016-2025); Bloco I/II adotam P0/Q1/Q2/P3 (2015-2025); Piloto Etapa 5 usa 2015-17/2018-20/2021-23/2024-25.",
            "Especificação §9-10 vs Bloco I §5.1 / Bloco II vs Bloco III Etapa 5",
            "configuravel_em_sistema",
        ),
        (
            "DIV-002", "metodologica", "DIV-M2",
            "Peso das arestas na circulação dirigida: contagem absoluta vs Observado/Esperado",
            "Especificação §10 usa contagem absoluta de autores distintos sem autolaços; Bloco I/II usam razão Observado/Esperado separando circulação nova de permanência.",
            "Especificação §10 vs Bloco I §4-5.1 / Bloco II",
            "configuravel_em_sistema",
        ),
        (
            "DIV-003", "metodologica", "DIV-M3",
            "Versões conflitantes de Ciência da Informação (ChatGPT 360 vs Claude 299 vs Auditoria 310)",
            "Diferença decorre do tratamento de versões traduzidas (pt/en/es) publicadas como registros distintos em 2023-2025.",
            "Planilhas/Ciencia da Informacao_*.xlsx vs Auditoria/PBL3_ciinf_*",
            "aberta",
        ),
        (
            "DIV-004", "metodologica", "DIV-M4",
            "Pasta de auditoria contém 15 de 17 periódicos (faltam Em Questão e PCI)",
            "Em Questão (605 art, Dialnet+SciELO) e PCI (450 art, coleta 27/10) residem na pasta PBL - Redes e não passaram pela auditoria de 30/11.",
            "Auditoria dos 15 periódicos vs Corpus de 17 títulos (Bloco I)",
            "aberta",
        ),
        (
            "DIV-005", "metodologica", "DIV-M5",
            "Contradição empírica na tolerância C5 (MI em 2016 e I&S em 2022)",
            "Bloco I cita ausência de fascículo de MI em 2016 e de registros/DOI da I&S em 2022; dados reais trazem 35 artigos em MI (2016) e 9 artigos em I&S (2022).",
            "Bloco I §1.1/§5 vs planilhas PBL3_mi e PBL3_ies",
            "aberta",
        ),
        (
            "DIV-006", "metodologica", "DIV-M7",
            "Recorte Qualis C3 ampliado (17 títulos) vs critério estrito do enunciado (6 títulos)",
            "Ampliação do C3 aguarda aval formal do professor; recorte estrito de 6 títulos mantido como análise de sensibilidade.",
            "Enunciado PBL 3 vs Bloco I §1.1",
            "configuravel_em_sistema",
        ),
        (
            "DIV-007", "metodologica", "DIV-M8",
            "Decisões em aberto dos Blocos II e III (coautoria, afiliação múltipla, vínculo discente, PDF vs OJS, seções fronteiriças)",
            "Parâmetros analíticos e de elegibilidade editorial que requerem decisão explícita do grupo de pesquisa.",
            "Bloco II p.8 / Bloco III Escopo p.9",
            "aberta",
        ),
        (
            "DIV-008", "estrutural", "DIV-S1",
            "Heterogeneidade de cabeçalhos, formatos de ORCID/DOI, delimitadores de afiliação e redundância XLSX/ZIP",
            "Resolvida deterministicamente via mapeamento configurável (YAML), preservação de originais, normalização em colunas separadas e deduplicação Bronze por SHA-256.",
            "17 planilhas XLSX, pacotes ZIP e CSVs do corpus",
            "configuravel_em_sistema",
        ),
    ]
    for row in divergences:
        conn.execute(
            """
            INSERT OR IGNORE INTO divergencia_metodologica (
                div_id, categoria, codigo, titulo, descricao,
                fontes_conflitantes, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (*row, now),
        )


def start_run(
    conn: sqlite3.Connection,
    stage: str,
    config_hash: str,
    source_folder: Optional[str] = None,
    notes: Optional[str] = None,
) -> str:
    run_id = f"RUN-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
    conn.execute(
        """
        INSERT INTO execucao_pipeline (
            run_id, started_at, stage, status, source_folder,
            config_hash, code_version, notes
        ) VALUES (?, ?, ?, 'running', ?, ?, ?, ?)
        """,
        (run_id, utc_now_iso(), stage, source_folder, config_hash, __version__, notes),
    )
    conn.commit()
    return run_id


def finish_run(
    conn: sqlite3.Connection,
    run_id: str,
    status: str = "completed",
    summary: Optional[dict] = None,
    notes: Optional[str] = None,
) -> None:
    conn.execute(
        """
        UPDATE execucao_pipeline
        SET finished_at = ?, status = ?, summary_json = ?, notes = COALESCE(?, notes)
        WHERE run_id = ?
        """,
        (
            utc_now_iso(),
            status,
            json.dumps(summary, ensure_ascii=False) if summary is not None else None,
            notes,
            run_id,
        ),
    )
    conn.commit()
