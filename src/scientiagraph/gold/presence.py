"""Cálculo da tabela de presença de autores por periódico e período + contagens bibliográficas de artigos."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import defaultdict
from typing import Any

from scientiagraph.contracts import BaseModel


class PeriodSpec(BaseModel):
    code: str
    label: str
    start_year: int
    end_year: int


class SchemeSpec(BaseModel):
    esquema_id: str
    nome: str
    periods: list[PeriodSpec]
    jaccard_year_range: tuple[int, int]


def load_periodization_scheme(conn: sqlite3.Connection, esquema_id: str) -> SchemeSpec:
    """Carrega esquema de periodização configurável diretamente do SQLite."""
    row = conn.execute(
        "SELECT esquema_id, nome, periodos_json, jaccard_range_json FROM esquema_periodizacao WHERE esquema_id = ?",
        (esquema_id,),
    ).fetchone()
    if not row:
        raise ValueError(f"Esquema de periodização '{esquema_id}' não encontrado em esquema_periodizacao.")
    periods = [PeriodSpec(**p) for p in json.loads(row["periodos_json"])]
    jrange = json.loads(row["jaccard_range_json"])
    return SchemeSpec(
        esquema_id=row["esquema_id"],
        nome=row["nome"],
        periods=periods,
        jaccard_year_range=(int(jrange[0]), int(jrange[1])),
    )


def map_year_to_period(year: int | None, periods: list[PeriodSpec]) -> str | None:
    if year is None:
        return None
    for p in periods:
        if p.start_year <= year <= p.end_year:
            return p.code
    return None


def _pres_id(esquema_id: str, entidade_tipo: str, entidade_id: str, per_id: str, periodo: str) -> str:
    h = hashlib.sha256(
        f"{esquema_id}::{entidade_tipo}::{entidade_id}::{per_id}::{periodo}".encode("utf-8")
    ).hexdigest()[:14]
    return f"PRS-{h}"


def build_author_presence(
    conn: sqlite3.Connection,
    run_id: str,
    scheme: SchemeSpec,
    *,
    only_orcid_confirmed: bool = False,
    only_strict_6: bool = False,
) -> dict[str, Any]:
    """Constrói e persiste a tabela de presença de autores por (periódico, período) em gold_presenca."""
    # Limpa snapshot anterior do mesmo esquema para reprocessamento idempotente
    conn.execute(
        "DELETE FROM gold_presenca WHERE esquema_id = ? AND entidade_tipo = 'autor'",
        (scheme.esquema_id,),
    )

    where_clauses = [
        "a.elegivel_flag = 1",
        "o.aut_id IS NOT NULL",
        "p.in_corpus_17 = 1",
        "a.ano IS NOT NULL",
    ]
    if only_orcid_confirmed:
        where_clauses.append("au.desambiguacao_metodo = 'orcid'")
    if only_strict_6:
        where_clauses.append("p.in_strict_6_subset = 1")

    sql = f"""
        SELECT o.aut_id, a.per_id, a.art_id, a.ano
        FROM ocorrencia_autoria o
        JOIN artigo a ON a.art_id = o.art_id
        JOIN periodico p ON p.per_id = a.per_id
        JOIN autor au ON au.aut_id = o.aut_id
        WHERE {' AND '.join(where_clauses)}
    """
    rows = conn.execute(sql).fetchall()

    # Agrupa por (aut_id, per_id, periodo_codigo) -> conjuntos de artigos distintos e contagem de ocorrências
    art_sets: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    occ_counts: dict[tuple[str, str, str], int] = defaultdict(int)
    out_of_scheme_years = 0

    for r in rows:
        pcode = map_year_to_period(int(r["ano"]), scheme.periods)
        if pcode is None:
            out_of_scheme_years += 1
            continue
        key = (r["aut_id"], r["per_id"], pcode)
        art_sets[key].add(r["art_id"])
        occ_counts[key] += 1

    batch = []
    for (aut_id, per_id, pcode), aset in sorted(art_sets.items()):
        pid = _pres_id(scheme.esquema_id, "autor", aut_id, per_id, pcode)
        batch.append(
            (pid, run_id, scheme.esquema_id, "autor", aut_id, per_id, pcode, len(aset), occ_counts[(aut_id, per_id, pcode)], None)
        )

    conn.executemany(
        """
        INSERT INTO gold_presenca (
            presenca_id, run_id, esquema_id, entidade_tipo, entidade_id,
            per_id, periodo_codigo, n_artigos, n_ocorrencias, peso_fracionado
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        batch,
    )
    conn.commit()

    distinct_authors = len({k[0] for k in art_sets})
    distinct_journals = len({k[1] for k in art_sets})
    return {
        "esquema_id": scheme.esquema_id,
        "linhas_presenca": len(batch),
        "autores_distintos_no_esquema": distinct_authors,
        "periodicos_ativos_no_esquema": distinct_journals,
        "ocorrencias_fora_do_esquema_preservadas_na_silver": out_of_scheme_years,
    }


def distinct_articles_by_journal_period(
    conn: sqlite3.Connection,
    scheme: SchemeSpec,
    *,
    only_strict_6: bool = False,
) -> dict[tuple[str, str], int]:
    """Calcula nº de artigos distintos por (per_id, periodo_codigo) diretamente da base bibliográfica (`artigo`)."""
    where_clauses = ["a.elegivel_flag = 1", "p.in_corpus_17 = 1", "a.ano IS NOT NULL"]
    if only_strict_6:
        where_clauses.append("p.in_strict_6_subset = 1")

    rows = conn.execute(
        f"""
        SELECT a.per_id, a.art_id, a.ano
        FROM artigo a
        JOIN periodico p ON p.per_id = a.per_id
        WHERE {' AND '.join(where_clauses)}
        """
    ).fetchall()

    counts: dict[tuple[str, str], set[str]] = defaultdict(set)
    for r in rows:
        pcode = map_year_to_period(int(r["ano"]), scheme.periods)
        if pcode is not None:
            counts[(r["per_id"], pcode)].add(r["art_id"])

    return {k: len(v) for k, v in counts.items()}
