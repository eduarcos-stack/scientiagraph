"""Deduplicação bibliográfica determinística conservadora.

Princípio obrigatório (§7): preservar integralmente todos os registros originais e
encaminhar conflitos/candidatos a duplicata ou versão para revisão humana via
candidato_reconciliacao. Nunca excluir ou fundir silenciosamente.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import defaultdict

from rapidfuzz import fuzz

from scientiagraph.config import AppConfig
from scientiagraph.contracts import DeduplicationReport
from scientiagraph.db.connection import utc_now_iso


def _cand_id(tipo: str, a_id: str, b_id: str) -> str:
    lo, hi = sorted([a_id, b_id])
    h = hashlib.sha256(f"{tipo}::{lo}::{hi}".encode("utf-8")).hexdigest()[:14]
    return f"CND-{h}"


def detect_bibliographic_duplicates(
    conn: sqlite3.Connection,
    run_id: str,
    config: AppConfig,
) -> DeduplicationReport:
    """Detecta candidatos a duplicatas bibliográficas por DOI, OAI e similaridade de título."""
    now = utc_now_iso()
    same_j_thr = config.validation_rules.deduplication.title_similarity_threshold
    cross_j_thr = config.validation_rules.deduplication.cross_journal_title_threshold

    rows = conn.execute(
        """
        SELECT art_id, per_id, id_editorial_principal, titulo_original,
               titulo_normalizado, ano, doi_normalizado, id_oai
        FROM artigo
        ORDER BY art_id
        """
    ).fetchall()

    by_doi: dict[str, list[sqlite3.Row]] = defaultdict(list)
    by_oai: dict[str, list[sqlite3.Row]] = defaultdict(list)
    by_per: dict[str, list[sqlite3.Row]] = defaultdict(list)
    by_exact_title: dict[str, list[sqlite3.Row]] = defaultdict(list)

    for r in rows:
        if r["doi_normalizado"]:
            by_doi[r["doi_normalizado"]].append(r)
        if r["id_oai"]:
            by_oai[r["id_oai"]].append(r)
        by_per[r["per_id"]].append(r)
        if r["titulo_normalizado"] and len(r["titulo_normalizado"]) >= 25:
            by_exact_title[r["titulo_normalizado"]].append(r)

    candidates: dict[tuple[str, str], tuple[float, str, dict]] = {}

    def register_pair(a: sqlite3.Row, b: sqlite3.Row, score: float, rule: str, extra: dict) -> None:
        lo, hi = (a, b) if a["art_id"] < b["art_id"] else (b, a)
        key = (lo["art_id"], hi["art_id"])
        existing = candidates.get(key)
        if existing is None or score > existing[0]:
            ev = {
                "art_a": {"art_id": lo["art_id"], "per_id": lo["per_id"], "id_ed": lo["id_editorial_principal"], "ano": lo["ano"], "titulo": lo["titulo_original"]},
                "art_b": {"art_id": hi["art_id"], "per_id": hi["per_id"], "id_ed": hi["id_editorial_principal"], "ano": hi["ano"], "titulo": hi["titulo_original"]},
                **extra,
            }
            candidates[key] = (score, rule, ev)

    exact_doi_pairs = 0
    for doi, group in by_doi.items():
        if len(group) > 1:
            for i in range(len(group)):
                for j in range(i + 1, len(group)):
                    register_pair(group[i], group[j], 100.0, "doi_exato", {"doi": doi})
                    exact_doi_pairs += 1

    exact_oai_pairs = 0
    for oai, group in by_oai.items():
        if len(group) > 1:
            for i in range(len(group)):
                for j in range(i + 1, len(group)):
                    register_pair(group[i], group[j], 100.0, "oai_exato", {"id_oai": oai})
                    exact_oai_pairs += 1

    similar_title_pairs = 0
    # 1. Título normalizado idêntico entre periódicos diferentes (comprimento >= 25)
    for tnorm, group in by_exact_title.items():
        if len(group) > 1:
            for i in range(len(group)):
                for j in range(i + 1, len(group)):
                    if group[i]["per_id"] != group[j]["per_id"] and cross_j_thr <= 100.0:
                        register_pair(
                            group[i], group[j], 100.0, "titulo_exato_interperiodico",
                            {"titulo_normalizado": tnorm},
                        )
                        similar_title_pairs += 1

    # 2. Títulos similares no mesmo periódico (blocado por 2 primeiros tokens + comprimento próximo)
    for per_id, group in by_per.items():
        blocks: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for r in group:
            tn = r["titulo_normalizado"] or ""
            if len(tn) < 20:
                continue
            toks = tn.split()
            key = " ".join(toks[:2]) if len(toks) >= 2 else toks[0]
            blocks[key].append(r)

        for _, b_rows in blocks.items():
            if len(b_rows) < 2:
                continue
            for i in range(len(b_rows)):
                ti = b_rows[i]["titulo_normalizado"] or ""
                for j in range(i + 1, len(b_rows)):
                    tj = b_rows[j]["titulo_normalizado"] or ""
                    if abs(len(ti) - len(tj)) > max(12, int(0.25 * max(len(ti), len(tj)))):
                        continue
                    score = float(fuzz.token_sort_ratio(ti, tj))
                    if score >= same_j_thr:
                        register_pair(
                            b_rows[i], b_rows[j], round(score, 2), "titulo_similar_mesmo_periodico",
                            {"similaridade_titulo": round(score, 2)},
                        )
                        similar_title_pairs += 1

    flagged_arts: set[str] = set()
    for (a_id, b_id), (score, rule, ev) in candidates.items():
        cid = _cand_id("duplicata_artigo", a_id, b_id)
        conn.execute(
            """
            INSERT INTO candidato_reconciliacao (
                cand_id, run_id, tipo_reconciliacao, entidade_a_id, entidade_b_id,
                score_deterministico, regra_disparo, evidencias_json, status,
                created_at, updated_at
            ) VALUES (?, ?, 'duplicata_artigo', ?, ?, ?, ?, ?, 'pendente', ?, ?)
            ON CONFLICT(tipo_reconciliacao, entidade_a_id, entidade_b_id) DO UPDATE SET
                run_id = excluded.run_id,
                score_deterministico = excluded.score_deterministico,
                regra_disparo = excluded.regra_disparo,
                evidencias_json = excluded.evidencias_json,
                updated_at = excluded.updated_at
            """,
            (cid, run_id, a_id, b_id, score, rule, json.dumps(ev, ensure_ascii=False), now, now),
        )
        flagged_arts.add(a_id)
        flagged_arts.add(b_id)

    for art_id in flagged_arts:
        conn.execute("UPDATE artigo SET em_revisao_duplicata = 1 WHERE art_id = ?", (art_id,))

    conn.commit()
    return DeduplicationReport(
        run_id=run_id,
        exact_doi_candidates=exact_doi_pairs,
        exact_oai_candidates=exact_oai_pairs,
        similar_title_candidates=similar_title_pairs,
        total_candidates_registered=len(candidates),
    )
