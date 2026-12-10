"""Desambiguação determinística multi-evidência de autores (Sprint 2).

Princípio obrigatório (§7):
- Combinar ORCID, nomes, coautores, instituições, cronologia e demais evidências.
- NUNCA fundir autores exclusivamente pela coincidência de nomes ou por recomendação de LLM.
- Preservar integralmente nomes originais e registrar todas as vinculações/candidatos
  com evidências transparentes em `autor`, `ocorrencia_autoria` e `candidato_reconciliacao`.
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


PARTICLES = {"da", "de", "do", "das", "dos", "e", "del", "la", "las", "los", "van", "von", "y"}
AFFIL_STOPWORDS = {
    "universidade", "federal", "estadual", "instituto", "programa", "pos", "graduacao",
    "departamento", "ciencia", "informacao", "faculdade", "escola", "centro", "brasil",
    "brazil", "rio", "sao", "paulo", "sul", "norte", "minas", "gerais", "santa", "catarina",
    "da", "de", "do", "das", "dos", "em", "e", "para", "com", "of", "and", "the", "in",
}
ACRONYM_RE = re.compile(r"\b([A-Z]{2,8})\b")


def canonicalize_person_name_for_matching(raw_name: str) -> tuple[str, list[str], str, str]:
    """Normaliza nome de pessoa tratando inversões 'Sobrenome, Nome' (ex.: P2P).

    Retorna: (nome_limpo, tokens_significativos, primeiro_nome, ultimo_sobrenome).
    """
    text = html.unescape(raw_name or "").strip()
    # Se vier no formato "Sobrenome , Nome" ou "Sobrenome, Nome", inverte para ordem natural
    if "," in text:
        parts = [p.strip() for p in text.split(",", 1)]
        if len(parts) == 2 and parts[0] and parts[1]:
            text = f"{parts[1]} {parts[0]}"

    norm = normalize_token(text)
    norm = re.sub(r"[^\w\s]", " ", norm)
    tokens = [t for t in norm.split() if t]
    sig_tokens = [t for t in tokens if t not in PARTICLES]
    if not sig_tokens:
        sig_tokens = tokens
    first = sig_tokens[0] if sig_tokens else ""
    last = sig_tokens[-1] if sig_tokens else ""
    return " ".join(tokens), sig_tokens, first, last


def _choose_canonical_display_name(names: list[str]) -> str:
    """Regra do Bloco II: forma mais completa e frequente (sem inversão com vírgula quando houver natural)."""
    cleaned = [html.unescape(n).strip() for n in names if n and n.strip()]
    if not cleaned:
        return "Autor sem nome"
    counts = Counter(cleaned)
    # Prefere forma sem vírgula, com mais palavras/caracteres e maior frequência
    best = max(
        counts.items(),
        key=lambda kv: (0 if "," in kv[0] else 1, len(kv[0].split()), len(kv[0]), kv[1]),
    )
    return best[0]


def _extract_affil_signature(affils: list[str]) -> set[str]:
    """Extrai tokens institucionais discriminativos e siglas para comparação determinística."""
    sigs: set[str] = set()
    for a in affils:
        if not a:
            continue
        raw = html.unescape(a)
        for acr in ACRONYM_RE.findall(raw):
            if acr not in {"BR", "SP", "RJ", "MG", "RS", "SC", "PR", "BA", "PE", "CE", "DF", "ES", "PB", "GO", "PA"}:
                sigs.add(acr.lower())
        norm = re.sub(r"[^\w\s]", " ", normalize_token(raw))
        for tok in norm.split():
            if len(tok) >= 4 and tok not in AFFIL_STOPWORDS:
                sigs.add(tok)
    return sigs


def _compatible_initials(tokens_a: list[str], tokens_b: list[str]) -> bool:
    """Verifica se nomes abreviados/intermediários são compatíveis (ex: 'Maria S Silva' vs 'Maria Souza Silva')."""
    if not tokens_a or not tokens_b:
        return False
    if tokens_a[-1] != tokens_b[-1]:
        return False
    if tokens_a[0][0] != tokens_b[0][0]:
        return False
    # Se ambos têm primeiro nome completo (>1 letra), devem ser muito similares
    if len(tokens_a[0]) > 1 and len(tokens_b[0]) > 1:
        if fuzz.ratio(tokens_a[0], tokens_b[0]) < 85:
            return False
    # Verifica iniciais intermediárias sem contradição direta
    mid_a = tokens_a[1:-1]
    mid_b = tokens_b[1:-1]
    if mid_a and mid_b:
        inits_a = {t[0] for t in mid_a}
        inits_b = {t[0] for t in mid_b}
        if not (inits_a & inits_b):
            return False
    return True


def _aut_id(key: str) -> str:
    return f"AUT-{hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]}"


def _cand_id(a_id: str, b_id: str) -> str:
    lo, hi = sorted([a_id, b_id])
    return f"CND-{hashlib.sha256(f'desambiguacao_autor::{lo}::{hi}'.encode('utf-8')).hexdigest()[:14]}"


def run_author_disambiguation(
    conn: sqlite3.Connection,
    run_id: str,
    max_candidates_per_block: int = 200,
) -> dict[str, Any]:
    """Executa desambiguação determinística multi-evidência sem fundir apenas por nome.

    1. Quarentena ORCIDs com colisão intra-artigo (VAL-008).
    2. Vincula deterministicamente apenas ocorrências com mesmo ORCID válido (não quarentenado)
       e nomes compatíveis; casos de mesmo ORCID com nomes divergentes vão para revisão humana.
    3. Ocorrências sem ORCID confirmado recebem `aut_id` provisório individual (sem fusão cega por nome).
    4. Gera candidatos multi-evidência (nome + coautores + afiliação + cronologia) em
       `candidato_reconciliacao` para curadoria humana / OpenRefine.
    """
    now = utc_now_iso()

    # 1. Identifica ORCIDs em quarentena (VAL-008: atribuídos a >= 2 autores no mesmo artigo)
    quarantined_orcids: set[str] = set()
    for r in conn.execute(
        """
        SELECT o.orcid_normalizado
        FROM ocorrencia_autoria o
        WHERE o.orcid_normalizado IS NOT NULL AND o.orcid_valido_iso7064 = 1
        GROUP BY o.art_id, o.orcid_normalizado
        HAVING COUNT(*) > 1
        """
    ).fetchall():
        quarantined_orcids.add(r["orcid_normalizado"])

    # 2. Carrega todas as ocorrências com contexto de artigo e coautores
    rows = conn.execute(
        """
        SELECT o.oco_id, o.art_id, o.ordem, o.nome_original, o.nome_oai_original,
               o.afiliacao_original, o.orcid_normalizado, o.orcid_valido_iso7064,
               a.per_id, a.ano
        FROM ocorrencia_autoria o
        JOIN artigo a ON a.art_id = o.art_id
        ORDER BY o.oco_id
        """
    ).fetchall()

    coauthors_by_art: dict[str, set[str]] = defaultdict(set)
    parsed_by_oco: dict[str, tuple[str, list[str], str, str]] = {}
    for r in rows:
        display = r["nome_original"] or r["nome_oai_original"] or ""
        p = canonicalize_person_name_for_matching(display)
        parsed_by_oco[r["oco_id"]] = p
        if p[3]:
            coauthors_by_art[r["art_id"]].add(f"{p[2][:1]}_{p[3]}")

    # 3. Agrupamento determinístico Tier 1: ORCID válido não quarentenado + compatibilidade nominal
    by_orcid: dict[str, list[sqlite3.Row]] = defaultdict(list)
    non_orcid_rows: list[sqlite3.Row] = []

    for r in rows:
        oc = r["orcid_normalizado"]
        if oc and r["orcid_valido_iso7064"] == 1 and oc not in quarantined_orcids:
            by_orcid[oc].append(r)
        else:
            non_orcid_rows.append(r)

    # Perfil de cada autor (âncora ou provisório) para geração de candidatos multi-evidência
    author_profiles: dict[str, dict[str, Any]] = {}
    orcid_groups_created = 0
    orcid_divergent_candidates = 0
    provisional_singletons = 0

    def _upsert_author(
        aut_id: str,
        names: list[str],
        orcid: Optional[str],
        metodo: str,
        status: str,
        oco_rows: list[sqlite3.Row],
    ) -> None:
        canon = _choose_canonical_display_name(names)
        variants = sorted({html.unescape(n).strip() for n in names if n and n.strip() and html.unescape(n).strip() != canon})
        conn.execute(
            """
            INSERT INTO autor (
                aut_id, nome_canonico, variantes_json, orcid,
                desambiguacao_metodo, status_curadoria, ativo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
            ON CONFLICT(aut_id) DO UPDATE SET
                nome_canonico = excluded.nome_canonico,
                variantes_json = excluded.variantes_json,
                orcid = COALESCE(excluded.orcid, autor.orcid),
                updated_at = excluded.updated_at
            """,
            (aut_id, canon, json.dumps(variants, ensure_ascii=False), orcid, metodo, status, now, now),
        )
        conn.executemany(
            "UPDATE ocorrencia_autoria SET aut_id = ?, nome_normalizado = ? WHERE oco_id = ?",
            [(aut_id, parsed_by_oco[r["oco_id"]][0], r["oco_id"]) for r in oco_rows],
        )

        # Constroi perfil para matching multi-evidência
        norm_name, sig_toks, first, last = canonicalize_person_name_for_matching(canon)
        coauths: set[str] = set()
        affils: list[str] = []
        years: list[int] = []
        journals: set[str] = set()
        self_tag = f"{first[:1]}_{last}" if last else ""
        for r in oco_rows:
            coauths |= (coauthors_by_art[r["art_id"]] - {self_tag})
            if r["afiliacao_original"]:
                affils.append(r["afiliacao_original"])
            if r["ano"] is not None:
                years.append(int(r["ano"]))
            journals.add(r["per_id"])

        author_profiles[aut_id] = {
            "aut_id": aut_id,
            "nome_canonico": canon,
            "norm_name": norm_name,
            "sig_tokens": sig_toks,
            "first": first,
            "last": last,
            "orcid": orcid,
            "metodo": metodo,
            "n_ocorrencias": len(oco_rows),
            "coauthors": coauths,
            "affil_sigs": _extract_affil_signature(affils),
            "affil_sample": affils[:3],
            "years": sorted(set(years)),
            "journals": sorted(journals),
        }

    # Processa grupos ORCID
    orcid_conflict_pairs: list[tuple[str, str, str]] = []
    for orcid, group in sorted(by_orcid.items()):
        # Verifica compatibilidade nominal dentro do grupo ORCID
        anchor_name = _choose_canonical_display_name([r["nome_original"] or "" for r in group])
        anchor_norm, anchor_toks, _, anchor_last = canonicalize_person_name_for_matching(anchor_name)

        compatible: list[sqlite3.Row] = []
        divergent: list[sqlite3.Row] = []
        for r in group:
            rn, rtoks, _, rlast = parsed_by_oco[r["oco_id"]]
            sim = fuzz.token_set_ratio(anchor_norm, rn)
            if sim >= 55 or (anchor_last and rlast == anchor_last) or (set(anchor_toks) & set(rtoks)):
                compatible.append(r)
            else:
                divergent.append(r)

        main_id = _aut_id(f"orcid::{orcid}")
        _upsert_author(
            main_id,
            [r["nome_original"] or r["nome_oai_original"] or "" for r in compatible],
            orcid,
            "orcid",
            "aprovado",
            compatible,
        )
        orcid_groups_created += 1

        # Casos raros em que o mesmo ORCID aparece com nomes totalmente diferentes -> não funde, vai p/ revisão
        for dr in divergent:
            div_id = _aut_id(f"oco::{dr['oco_id']}")
            _upsert_author(
                div_id,
                [dr["nome_original"] or dr["nome_oai_original"] or ""],
                None,
                "nao_desambiguado",
                "em_revisao",
                [dr],
            )
            orcid_conflict_pairs.append((main_id, div_id, orcid))

    # Processa ocorrências sem ORCID confirmado (NUNCA funde apenas por nome!)
    for r in non_orcid_rows:
        aid = _aut_id(f"oco::{r['oco_id']}")
        _upsert_author(
            aid,
            [r["nome_original"] or r["nome_oai_original"] or ""],
            None,
            "nao_desambiguado",
            "pendente",
            [r],
        )
        provisional_singletons += 1

    # 4. Geração determinística de candidatos multi-evidência em blocos (último sobrenome + inicial do primeiro nome)
    blocks: dict[tuple[str, str], list[str]] = defaultdict(list)
    for aid, prof in author_profiles.items():
        if prof["last"] and prof["first"]:
            blocks[(prof["last"], prof["first"][0])].append(aid)

    candidates_written = 0
    candidates_multi_evidence = 0
    candidates_name_only_flagged = 0
    homonym_orcid_blocks = 0

    def _insert_candidate(
        a_id: str,
        b_id: str,
        score: float,
        regra: str,
        evidencias: dict[str, Any],
    ) -> None:
        nonlocal candidates_written
        lo, hi = sorted([a_id, b_id])
        cid = _cand_id(lo, hi)
        conn.execute(
            """
            INSERT INTO candidato_reconciliacao (
                cand_id, run_id, tipo_reconciliacao, entidade_a_id, entidade_b_id,
                score_deterministico, regra_disparo, evidencias_json, status,
                created_at, updated_at
            ) VALUES (?, ?, 'desambiguacao_autor', ?, ?, ?, ?, ?, 'pendente', ?, ?)
            ON CONFLICT(tipo_reconciliacao, entidade_a_id, entidade_b_id) DO UPDATE SET
                run_id = excluded.run_id,
                score_deterministico = excluded.score_deterministico,
                regra_disparo = excluded.regra_disparo,
                evidencias_json = excluded.evidencias_json,
                updated_at = excluded.updated_at
            """,
            (cid, run_id, lo, hi, round(score, 2), regra, json.dumps(evidencias, ensure_ascii=False), now, now),
        )
        candidates_written += 1

    # Registra eventuais divergências ORCID igual + nome incompatível
    for main_id, div_id, orcid in orcid_conflict_pairs:
        pa, pb = author_profiles[main_id], author_profiles[div_id]
        _insert_candidate(
            main_id,
            div_id,
            50.0,
            "orcid_igual_nome_divergente",
            {
                "orcid_compartilhado": orcid,
                "autor_a": {"aut_id": main_id, "nome": pa["nome_canonico"], "anos": pa["years"], "afiliacoes": pa["affil_sample"]},
                "autor_b": {"aut_id": div_id, "nome": pb["nome_canonico"], "anos": pb["years"], "afiliacoes": pb["affil_sample"]},
                "alerta": "Mesmo ORCID vinculado a grafias incompatíveis; validar no registro público ORCID.",
            },
        )
        orcid_divergent_candidates += 1

    # Para cada bloco (sobrenome, inicial_primeiro_nome), usa estratégia de âncora (star-linking)
    # para evitar explosão quadrática O(k^2) em nomes frequentes.
    for (_, _), aids in sorted(blocks.items()):
        if len(aids) < 2:
            continue

        # Agrupa primeiro por nome exato normalizado dentro do bloco para eleger âncoras prioritárias
        # Prioridade de âncora: tem ORCID > maior nº ocorrências > nome mais completo > aut_id
        sorted_aids = sorted(
            aids,
            key=lambda x: (
                1 if author_profiles[x]["orcid"] else 0,
                author_profiles[x]["n_ocorrencias"],
                len(author_profiles[x]["sig_tokens"]),
                len(author_profiles[x]["nome_canonico"]),
            ),
            reverse=True,
        )

        # Elege âncoras distintas (todos com ORCID + 1 âncora por nome normalizado distinto sem ORCID)
        anchors: list[str] = []
        seen_norm_anchor: dict[str, str] = {}
        non_anchors: list[tuple[str, str]] = []  # (aid, target_anchor_id)

        for aid in sorted_aids:
            prof = author_profiles[aid]
            if prof["orcid"]:
                anchors.append(aid)
                seen_norm_anchor.setdefault(prof["norm_name"], aid)
            else:
                if prof["norm_name"] in seen_norm_anchor:
                    non_anchors.append((aid, seen_norm_anchor[prof["norm_name"]]))
                else:
                    anchors.append(aid)
                    seen_norm_anchor[prof["norm_name"]] = aid

        pairs_to_score: list[tuple[str, str]] = []
        # 1. Cada ocorrência sem ORCID de mesmo nome exato é ligada à sua âncora
        for aid, anchor_id in non_anchors:
            pairs_to_score.append((anchor_id, aid))

        # 2. Comparação entre âncoras distintas no mesmo bloco (captura variantes de nome, abreviações, acentos)
        limited_anchors = anchors[:40]
        for i in range(len(limited_anchors)):
            for j in range(i + 1, len(limited_anchors)):
                pairs_to_score.append((limited_anchors[i], limited_anchors[j]))

        emitted_in_block = 0
        for a_id, b_id in pairs_to_score:
            if emitted_in_block >= max_candidates_per_block:
                break
            pa, pb = author_profiles[a_id], author_profiles[b_id]

            # Bloqueio rígido: ORCIDs válidos distintos -> NUNCA sugerir fusão!
            if pa["orcid"] and pb["orcid"] and pa["orcid"] != pb["orcid"]:
                homonym_orcid_blocks += 1
                continue

            name_sim = float(fuzz.token_sort_ratio(pa["norm_name"], pb["norm_name"]))
            exact_name = pa["norm_name"] == pb["norm_name"]
            compat_init = _compatible_initials(pa["sig_tokens"], pb["sig_tokens"])

            if not (exact_name or name_sim >= 86.0 or compat_init):
                continue

            shared_coauths = sorted(pa["coauthors"] & pb["coauthors"])
            shared_affils = sorted(pa["affil_sigs"] & pb["affil_sigs"])

            all_years = sorted(set(pa["years"] + pb["years"]))
            span = (all_years[-1] - all_years[0]) if len(all_years) >= 2 else 0
            chrono_ok = span <= 15

            # Só gera candidato para variantes (não-exatas) se houver compatibilidade forte ou evidência auxiliar
            if not exact_name and name_sim < 90.0 and not shared_coauths and not shared_affils:
                continue

            # Pontuação multi-evidência transparente (0–100)
            pts_nome = min(45.0, (name_sim / 100.0) * 45.0)
            pts_coauth = min(30.0, len(shared_coauths) * 15.0)
            pts_affil = min(20.0, len(shared_affils) * 10.0)
            pts_chrono = 5.0 if chrono_ok else 0.0
            total_score = pts_nome + pts_coauth + pts_affil + pts_chrono

            has_corroboration = bool(shared_coauths or shared_affils)
            if has_corroboration:
                regra = "multi_evidencia_nome_coautor_afiliacao" if (shared_coauths and shared_affils) else (
                    "multi_evidencia_nome_coautor" if shared_coauths else "multi_evidencia_nome_afiliacao"
                )
                candidates_multi_evidence += 1
            else:
                regra = "coincidencia_nominal_sem_evidencia_auxiliar"
                candidates_name_only_flagged += 1

            evidencias = {
                "autor_a": {
                    "aut_id": a_id,
                    "nome": pa["nome_canonico"],
                    "orcid": pa["orcid"],
                    "n_ocorrencias": pa["n_ocorrencias"],
                    "periodicos": pa["journals"],
                    "anos": pa["years"],
                    "afiliacoes": pa["affil_sample"],
                },
                "autor_b": {
                    "aut_id": b_id,
                    "nome": pb["nome_canonico"],
                    "orcid": pb["orcid"],
                    "n_ocorrencias": pb["n_ocorrencias"],
                    "periodicos": pb["journals"],
                    "anos": pb["years"],
                    "afiliacoes": pb["affil_sample"],
                },
                "evidencias": {
                    "similaridade_nome": round(name_sim, 2),
                    "nome_exato_igual": exact_name,
                    "iniciais_compativeis": compat_init,
                    "coautores_em_comum": shared_coauths[:10],
                    "tokens_afiliacao_em_comum": shared_affils[:10],
                    "amplitude_cronologica_anos": span,
                    "tem_evidencia_corroboradora": has_corroboration,
                },
                "alerta_metodologico": (
                    None
                    if has_corroboration
                    else "Coincidência apenas nominal sem coautor ou afiliação em comum — PROIBIDO fundir automaticamente (verificar Lattes/ORCID)."
                ),
            }

            _insert_candidate(a_id, b_id, total_score, regra, evidencias)
            emitted_in_block += 1

    conn.commit()
    return {
        "run_id": run_id,
        "ocorrencias_processadas": len(rows),
        "orcids_quarentenados_val008": len(quarantined_orcids),
        "autores_confirmados_orcid": orcid_groups_created,
        "autores_provisorios_sem_orcid": provisional_singletons,
        "total_registros_autor": orcid_groups_created + provisional_singletons,
        "candidatos_orcid_nome_divergente": orcid_divergent_candidates,
        "candidatos_multi_evidencia": candidates_multi_evidence,
        "candidatos_apenas_nominal_revisao": candidates_name_only_flagged,
        "homonimos_bloqueados_orcid_distinto": homonym_orcid_blocks,
        "total_candidatos_registrados": candidates_written,
    }
