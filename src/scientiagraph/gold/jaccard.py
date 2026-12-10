"""Matriz de similaridade de Jaccard 17 × 17 entre conjuntos de autores distintos (2016–2025).

Regras obrigatórias (§10):
- Calcular matriz 17 × 17 utilizando os conjuntos de autores distintos de cada periódico no
  intervalo configurado do esquema (padrão: 2016–2025).
- Preservar interseção, união e quantidade de autores de cada periódico (n_a, n_b).
- Incluir também o coeficiente de sobreposição (Szymkiewicz–Simpson, Bloco I/II).
- Periódicos sem dados auditados (ex.: aguardando auditoria prévia) permanecem na matriz
  com n_a = 0 e sem fabricação de valores.
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections import defaultdict
from typing import Any

from scientiagraph.gold.presence import SchemeSpec


def _jac_id(esquema_id: str, escopo: str, per_a: str, per_b: str) -> str:
    h = hashlib.sha256(f"{esquema_id}::autor::{escopo}::{per_a}::{per_b}".encode("utf-8")).hexdigest()[:14]
    return f"JAC-{h}"


def build_jaccard_matrix(
    conn: sqlite3.Connection,
    run_id: str,
    scheme: SchemeSpec,
    *,
    only_orcid_confirmed: bool = False,
    only_strict_6: bool = False,
) -> dict[str, Any]:
    """Calcula e persiste a matriz de similaridade de Jaccard 17 × 17 em gold_jaccard."""
    y_start, y_end = scheme.jaccard_year_range
    escopo = f"{y_start}-{y_end}"

    conn.execute(
        "DELETE FROM gold_jaccard WHERE esquema_id = ? AND entidade_tipo = 'autor' AND periodo_escopo = ?",
        (scheme.esquema_id, escopo),
    )

    journals = conn.execute(
        """
        SELECT per_id, sigla, titulo, in_strict_6_subset
        FROM periodico
        WHERE in_corpus_17 = 1
        ORDER BY per_id
        """
    ).fetchall()
    if only_strict_6:
        journals = [j for j in journals if j["in_strict_6_subset"] == 1]

    where_clauses = [
        "a.elegivel_flag = 1",
        "o.aut_id IS NOT NULL",
        "p.in_corpus_17 = 1",
        "a.ano BETWEEN ? AND ?",
    ]
    params: list[Any] = [y_start, y_end]
    if only_orcid_confirmed:
        where_clauses.append("au.desambiguacao_metodo = 'orcid'")
    if only_strict_6:
        where_clauses.append("p.in_strict_6_subset = 1")

    rows = conn.execute(
        f"""
        SELECT DISTINCT a.per_id, o.aut_id
        FROM ocorrencia_autoria o
        JOIN artigo a ON a.art_id = o.art_id
        JOIN periodico p ON p.per_id = a.per_id
        JOIN autor au ON au.aut_id = o.aut_id
        WHERE {' AND '.join(where_clauses)}
        """,
        params,
    ).fetchall()

    authors_by_journal: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        authors_by_journal[r["per_id"]].add(r["aut_id"])

    batch = []
    pairs_out: list[dict[str, Any]] = []
    per_meta = {j["per_id"]: {"sigla": j["sigla"], "titulo": j["titulo"]} for j in journals}

    for ja in journals:
        pa = ja["per_id"]
        set_a = authors_by_journal.get(pa, set())
        n_a = len(set_a)
        for jb in journals:
            pb = jb["per_id"]
            set_b = authors_by_journal.get(pb, set())
            n_b = len(set_b)

            inter = len(set_a & set_b)
            union = len(set_a | set_b)
            jac = (inter / union) if union > 0 else 0.0
            min_ab = min(n_a, n_b)
            overlap = (inter / min_ab) if min_ab > 0 else 0.0

            jid = _jac_id(scheme.esquema_id, escopo, pa, pb)
            batch.append(
                (
                    jid,
                    run_id,
                    scheme.esquema_id,
                    "autor",
                    escopo,
                    pa,
                    pb,
                    n_a,
                    n_b,
                    inter,
                    union,
                    round(jac, 6),
                    round(overlap, 6),
                )
            )
            pairs_out.append(
                {
                    "per_a_id": pa,
                    "sigla_a": per_meta[pa]["sigla"],
                    "titulo_a": per_meta[pa]["titulo"],
                    "per_b_id": pb,
                    "sigla_b": per_meta[pb]["sigla"],
                    "titulo_b": per_meta[pb]["titulo"],
                    "n_a": n_a,
                    "n_b": n_b,
                    "intersecao": inter,
                    "uniao": union,
                    "jaccard": round(jac, 6),
                    "jaccard_pct": round(jac * 100.0, 2),
                    "coeficiente_sobreposicao": round(overlap, 6),
                }
            )

    conn.executemany(
        """
        INSERT INTO gold_jaccard (
            jac_id, run_id, esquema_id, entidade_tipo, periodo_escopo,
            per_a_id, per_b_id, n_a, n_b, intersecao, uniao,
            jaccard, coeficiente_sobreposicao
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        batch,
    )
    conn.commit()

    # Top pares fora da diagonal (para resumo)
    off_diag = [
        p
        for p in pairs_out
        if p["per_a_id"] < p["per_b_id"] and p["intersecao"] > 0
    ]
    off_diag.sort(key=lambda x: (-x["jaccard"], -x["intersecao"]))

    return {
        "esquema_id": scheme.esquema_id,
        "periodo_escopo": escopo,
        "dimensao_matriz": f"{len(journals)}x{len(journals)}",
        "periodicos_com_dados": sum(1 for j in journals if len(authors_by_journal.get(j["per_id"], set())) > 0),
        "periodicos_sem_dados_auditados": [
            j["sigla"] for j in journals if len(authors_by_journal.get(j["per_id"], set())) == 0
        ],
        "total_celulas": len(batch),
        "autores_por_periodico": {j["sigla"]: len(authors_by_journal.get(j["per_id"], set())) for j in journals},
        "top_10_pares_jaccard": off_diag[:10],
        "pairs": pairs_out,
        "journals_order": [{"per_id": j["per_id"], "sigla": j["sigla"], "titulo": j["titulo"]} for j in journals],
    }
