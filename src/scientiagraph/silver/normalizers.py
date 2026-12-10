"""Normalização determinística de instituições e palavras-chave (Sprint 2).

Princípios preservados:
- Nunca sobrescreve campos `_original`.
- Detecta vínculo discente (`eh_vinculo_discente = 1`) sem descartar o registro (aguarda decisão DIV-M8).
- Gera tabelas de autoridade provisórias (`instituicao`, `termo_autoridade`) e candidatos
  determinísticos de reconciliação para revisão humana / OpenRefine.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sqlite3
from collections import Counter, defaultdict
from typing import Any, Optional

from rapidfuzz import fuzz

from scientiagraph.config import normalize_token
from scientiagraph.db.connection import utc_now_iso


STUDENT_TIE_RE = re.compile(
    r"\b(doutorand[oa]|mestrand[oa]|discente|pos[-\s]?graduand[oa]|graduand[oa]|estudante|alun[oa]|bolsista)\b",
    re.IGNORECASE,
)
SIGLA_PARENS_RE = re.compile(r"\(([A-Z][A-Za-z0-9\-]{1,12})\)")
SIGLA_DASH_RE = re.compile(r"(?:[-–—/]\s*)([A-Z]{2,10})\b")
SIGLA_STANDALONE_RE = re.compile(r"^([A-Z]{2,10})$")
UF_STOP = {"AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO", "BR"}


def _ins_id(norm_key: str) -> str:
    return f"INS-{hashlib.sha256(norm_key.encode('utf-8')).hexdigest()[:12]}"


def _trm_id(norm_key: str) -> str:
    return f"TRM-{hashlib.sha256(norm_key.encode('utf-8')).hexdigest()[:12]}"


def _cand_id(tipo: str, a_id: str, b_id: str) -> str:
    lo, hi = sorted([a_id, b_id])
    return f"CND-{hashlib.sha256(f'{tipo}::{lo}::{hi}'.encode('utf-8')).hexdigest()[:14]}"


def extract_institution_acronym(text: str) -> Optional[str]:
    """Extrai sigla institucional determinística ignorando siglas de UF."""
    raw = html.unescape(text or "").strip()
    m_st = SIGLA_STANDALONE_RE.match(raw)
    if m_st and m_st.group(1) not in UF_STOP:
        return m_st.group(1).upper()
    for m in SIGLA_PARENS_RE.finditer(raw):
        cand = m.group(1).upper()
        if cand not in UF_STOP and len(cand) >= 2:
            return cand
    for m in SIGLA_DASH_RE.finditer(raw):
        cand = m.group(1).upper()
        if cand not in UF_STOP and len(cand) >= 2:
            return cand
    return None


def clean_institution_name(raw: str) -> str:
    s = html.unescape(raw or "").strip()
    s = re.sub(r"\s+", " ", s)
    s = s.strip(" .;,/-–—")
    return s


def normalize_institutions_deterministic(
    conn: sqlite3.Connection,
    run_id: str,
    similarity_threshold: float = 88.0,
) -> dict[str, Any]:
    """Normaliza segmentos de afiliação, popula autoridade provisória e gera candidatos."""
    now = utc_now_iso()

    # 1. Garante instituições editoras dos periódicos na tabela instituicao e vincula ins_editora_id
    publishers = conn.execute(
        "SELECT per_id, instituicao_editora_original FROM periodico WHERE instituicao_editora_original IS NOT NULL"
    ).fetchall()
    for pub in publishers:
        cleaned = clean_institution_name(pub["instituicao_editora_original"])
        norm_key = normalize_token(cleaned)
        ins_id = _ins_id(norm_key)
        sigla = extract_institution_acronym(cleaned)
        conn.execute(
            """
            INSERT INTO instituicao (
                ins_id, nome_canonico, sigla, variantes_json,
                status_curadoria, ativo, created_at, updated_at
            ) VALUES (?, ?, ?, '[]', 'pendente', 1, ?, ?)
            ON CONFLICT(ins_id) DO NOTHING
            """,
            (ins_id, cleaned, sigla, now, now),
        )
        conn.execute(
            "UPDATE periodico SET ins_editora_id = ? WHERE per_id = ? AND ins_editora_id IS NULL",
            (ins_id, pub["per_id"]),
        )

    # 2. Processa todas as linhas de ocorrencia_instituicao
    rows = conn.execute(
        "SELECT oco_ins_id, afiliacao_segmento_original FROM ocorrencia_instituicao ORDER BY oco_ins_id"
    ).fetchall()

    grouped_by_norm: dict[str, list[tuple[str, str]]] = defaultdict(list)
    student_ties = 0

    for r in rows:
        orig = r["afiliacao_segmento_original"] or ""
        cleaned = clean_institution_name(orig)
        norm_key = normalize_token(cleaned)
        is_student = 1 if STUDENT_TIE_RE.search(normalize_token(orig)) else 0
        if is_student:
            student_ties += 1
        grouped_by_norm[norm_key].append((r["oco_ins_id"], cleaned))
        conn.execute(
            """
            UPDATE ocorrencia_instituicao
            SET afiliacao_normalizada = ?, eh_vinculo_discente = ?
            WHERE oco_ins_id = ?
            """,
            (cleaned, is_student, r["oco_ins_id"]),
        )

    # 3. Cria registros provisórios em instituicao por forma normalizada distinta
    ins_profiles: list[dict[str, Any]] = []
    for norm_key, items in sorted(grouped_by_norm.items()):
        if not norm_key:
            continue
        ins_id = _ins_id(norm_key)
        most_common_name = Counter(x[1] for x in items).most_common(1)[0][0]
        sigla = extract_institution_acronym(most_common_name)
        conn.execute(
            """
            INSERT INTO instituicao (
                ins_id, nome_canonico, sigla, variantes_json,
                status_curadoria, ativo, created_at, updated_at
            ) VALUES (?, ?, ?, '[]', 'pendente', 1, ?, ?)
            ON CONFLICT(ins_id) DO UPDATE SET
                sigla = COALESCE(instituicao.sigla, excluded.sigla),
                updated_at = excluded.updated_at
            """,
            (ins_id, most_common_name, sigla, now, now),
        )
        conn.executemany(
            """
            UPDATE ocorrencia_instituicao
            SET ins_id = ?, metodo_reconciliacao = COALESCE(metodo_reconciliacao, 'normalizacao_deterministica_s2')
            WHERE oco_ins_id = ? AND ins_id IS NULL
            """,
            [(ins_id, x[0]) for x in items],
        )
        ins_profiles.append(
            {
                "ins_id": ins_id,
                "nome": most_common_name,
                "norm": norm_key,
                "sigla": sigla,
                "count": len(items),
            }
        )

    # 4. Candidatos determinísticos de reconciliação institucional (por sigla compartilhada ou RapidFuzz)
    candidates_written = 0
    by_sigla: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for prof in ins_profiles:
        if prof["sigla"]:
            by_sigla[prof["sigla"]].append(prof)

    seen_pairs: set[tuple[str, str]] = set()

    def _emit(pa: dict[str, Any], pb: dict[str, Any], score: float, regra: str) -> None:
        nonlocal candidates_written
        lo, hi = (pa, pb) if pa["ins_id"] < pb["ins_id"] else (pb, pa)
        key = (lo["ins_id"], hi["ins_id"])
        if key in seen_pairs:
            return
        seen_pairs.add(key)
        cid = _cand_id("reconciliacao_instituicao", lo["ins_id"], hi["ins_id"])
        ev = {
            "instituicao_a": {"ins_id": lo["ins_id"], "nome": lo["nome"], "sigla": lo["sigla"], "ocorrencias": lo["count"]},
            "instituicao_b": {"ins_id": hi["ins_id"], "nome": hi["nome"], "sigla": hi["sigla"], "ocorrencias": hi["count"]},
        }
        conn.execute(
            """
            INSERT INTO candidato_reconciliacao (
                cand_id, run_id, tipo_reconciliacao, entidade_a_id, entidade_b_id,
                score_deterministico, regra_disparo, evidencias_json, status,
                created_at, updated_at
            ) VALUES (?, ?, 'reconciliacao_instituicao', ?, ?, ?, ?, ?, 'pendente', ?, ?)
            ON CONFLICT(tipo_reconciliacao, entidade_a_id, entidade_b_id) DO UPDATE SET
                run_id = excluded.run_id,
                score_deterministico = excluded.score_deterministico,
                updated_at = excluded.updated_at
            """,
            (cid, run_id, lo["ins_id"], hi["ins_id"], round(score, 2), regra, json.dumps(ev, ensure_ascii=False), now, now),
        )
        candidates_written += 1

    # 4a. Star-linking por sigla compartilhada (liga cada variante à forma mais frequente daquela sigla)
    for sigla, grp in sorted(by_sigla.items()):
        if len(grp) < 2:
            continue
        grp_sorted = sorted(grp, key=lambda x: (-x["count"], len(x["nome"])))
        anchor = grp_sorted[0]
        for other in grp_sorted[1:60]:
            sim = float(fuzz.token_set_ratio(anchor["norm"], other["norm"]))
            _emit(anchor, other, max(sim, 85.0), "sigla_institucional_compartilhada")

    # 4b. Blocagem por prefixo de 2 tokens para variantes gráficas sem sigla
    by_prefix: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for prof in ins_profiles:
        toks = prof["norm"].split()
        if len(toks) >= 2 and len(prof["norm"]) >= 12:
            by_prefix[" ".join(toks[:2])].append(prof)

    for _, grp in sorted(by_prefix.items()):
        if len(grp) < 2:
            continue
        grp_sorted = sorted(grp, key=lambda x: -x["count"])[:30]
        anchor = grp_sorted[0]
        for other in grp_sorted[1:]:
            sim = float(fuzz.token_sort_ratio(anchor["norm"], other["norm"]))
            if sim >= similarity_threshold:
                _emit(anchor, other, sim, "similaridade_textual_instituicao")

    conn.commit()
    return {
        "run_id": run_id,
        "segmentos_afiliacao_processados": len(rows),
        "vinculos_discentes_sinalizados": student_ties,
        "instituicoes_distintas_provisorias": len(ins_profiles),
        "candidatos_reconciliacao_instituicao": candidates_written,
    }


def clean_keyword_term(raw: str) -> str:
    """Remove pontuação/espaços apenas nas extremidades, preservando termo_original intacto."""
    s = html.unescape(raw or "").strip()
    s = s.strip(" .;,:!?\"'()[]")
    s = re.sub(r"\s+", " ", s)
    return normalize_token(s)


def normalize_keywords_deterministic(
    conn: sqlite3.Connection,
    run_id: str,
    similarity_threshold: float = 92.0,
) -> dict[str, Any]:
    """Normaliza palavras-chave simples (preservando originais e compostos) e gera equivalências candidatas."""
    now = utc_now_iso()

    rows = conn.execute(
        "SELECT pal_id, termo_original, idioma_iso639_1, flag_termo_composto FROM palavra_chave ORDER BY pal_id"
    ).fetchall()

    term_groups: dict[str, list[tuple[str, str, Optional[str]]]] = defaultdict(list)
    compound_skipped = 0

    for r in rows:
        if r["flag_termo_composto"] == 1:
            compound_skipped += 1
            continue
        norm = clean_keyword_term(r["termo_original"])
        if not norm:
            continue
        term_groups[norm].append((r["pal_id"], r["termo_original"], r["idioma_iso639_1"]))

    term_profiles: list[dict[str, Any]] = []
    for norm, items in sorted(term_groups.items()):
        trm_id = _trm_id(norm)
        langs = [x[2] for x in items if x[2]]
        canon_lang = Counter(langs).most_common(1)[0][0] if langs else None
        variants = sorted({x[1] for x in items})
        conn.execute(
            """
            INSERT INTO termo_autoridade (
                termo_aut_id, termo_normalizado, idioma_canonico, variantes_json,
                status_curadoria, created_at
            ) VALUES (?, ?, ?, ?, 'pendente', ?)
            ON CONFLICT(termo_normalizado) DO UPDATE SET
                idioma_canonico = COALESCE(termo_autoridade.idioma_canonico, excluded.idioma_canonico),
                variantes_json = excluded.variantes_json
            """,
            (trm_id, norm, canon_lang, json.dumps(variants[:25], ensure_ascii=False), now),
        )
        conn.executemany(
            "UPDATE palavra_chave SET termo_normalizado = ?, termo_aut_id = ? WHERE pal_id = ?",
            [(norm, trm_id, x[0]) for x in items],
        )
        term_profiles.append({"termo_aut_id": trm_id, "norm": norm, "lang": canon_lang, "count": len(items)})

    # Detecta variantes determinísticas de grafia/hífen/plural (ex.: 'co-autoria' vs 'coautoria', 'redes' vs 'rede')
    candidates_written = 0
    by_skeleton: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for prof in term_profiles:
        if len(prof["norm"]) < 5:
            continue
        # Esqueleto: remove hífens/espaços e 's' final para agrupar variantes óbvias
        skel = re.sub(r"[\s\-]+", "", prof["norm"])
        if skel.endswith("s") and len(skel) >= 6:
            skel = skel[:-1]
        by_skeleton[skel].append(prof)

    for _, grp in sorted(by_skeleton.items()):
        if len(grp) < 2:
            continue
        grp_sorted = sorted(grp, key=lambda x: -x["count"])
        anchor = grp_sorted[0]
        for other in grp_sorted[1:15]:
            sim = float(fuzz.ratio(anchor["norm"], other["norm"]))
            if sim >= similarity_threshold or re.sub(r"[\s\-]+", "", anchor["norm"]) == re.sub(r"[\s\-]+", "", other["norm"]):
                lo, hi = (anchor, other) if anchor["termo_aut_id"] < other["termo_aut_id"] else (other, anchor)
                cid = _cand_id("equivalencia_termo", lo["termo_aut_id"], hi["termo_aut_id"])
                ev = {
                    "termo_a": {"termo_aut_id": lo["termo_aut_id"], "termo": lo["norm"], "freq": lo["count"]},
                    "termo_b": {"termo_aut_id": hi["termo_aut_id"], "termo": hi["norm"], "freq": hi["count"]},
                }
                conn.execute(
                    """
                    INSERT INTO candidato_reconciliacao (
                        cand_id, run_id, tipo_reconciliacao, entidade_a_id, entidade_b_id,
                        score_deterministico, regra_disparo, evidencias_json, status,
                        created_at, updated_at
                    ) VALUES (?, ?, 'equivalencia_termo', ?, ?, ?, 'variante_grafica_ou_plural', ?, 'pendente', ?, ?)
                    ON CONFLICT(tipo_reconciliacao, entidade_a_id, entidade_b_id) DO UPDATE SET
                        run_id = excluded.run_id,
                        score_deterministico = excluded.score_deterministico,
                        updated_at = excluded.updated_at
                    """,
                    (cid, run_id, lo["termo_aut_id"], hi["termo_aut_id"], round(sim, 2), json.dumps(ev, ensure_ascii=False), now, now),
                )
                candidates_written += 1

    conn.commit()
    return {
        "run_id": run_id,
        "palavras_chave_processadas": len(rows),
        "termos_compostos_preservados_sem_split": compound_skipped,
        "termos_autoridade_distintos": len(term_profiles),
        "candidatos_equivalencia_termo": candidates_written,
    }
