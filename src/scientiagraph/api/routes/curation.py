"""Rotas das Telas 4 e 11: Clustering em Lote, Fusão Reversível e Desambiguação de Autores."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from rapidfuzz import fuzz

from scientiagraph.api.deps import get_active_reviewer, get_db
from scientiagraph.api.schemas import (
    AuthorCandidateItem,
    AuthorMergeRequest,
    ClusterExternalSuggestion,
    ClusterItem,
    ClusterVariantItem,
    DecisionRequest,
    DecisionResponse,
)
from scientiagraph.db.connection import utc_now_iso
from scientiagraph.silver.batch_studio import (
    apply_institution_cluster_merge,
    apply_keyword_cluster_merge,
    cluster_institutions,
    cluster_keywords,
)
from scientiagraph.silver.curation import apply_candidate_decision

router = APIRouter(prefix="/curation", tags=["curation"])

_METHOD_MAP: dict[str, Literal["Fingerprint", "N-Gram", "RapidFuzz"]] = {
    "fingerprint": "Fingerprint",
    "ngram_2": "N-Gram",
    "rapidfuzz": "RapidFuzz",
}


def _journals_for_institution(conn: Any, ins_id: str) -> tuple[int, list[str]]:
    rows = conn.execute(
        """
        SELECT DISTINCT p.sigla, a.art_id
        FROM ocorrencia_instituicao oi
        JOIN ocorrencia_autoria o ON o.oco_id = oi.oco_id
        JOIN artigo a ON a.art_id = o.art_id
        JOIN periodico p ON p.per_id = a.per_id
        WHERE oi.ins_id = ?
        """,
        (ins_id,),
    ).fetchall()
    art_ids = {r["art_id"] for r in rows}
    siglas = sorted({str(r["sigla"]).upper() for r in rows})
    return len(art_ids), siglas


def _journals_for_term(conn: Any, termo_aut_id: str) -> tuple[int, list[str]]:
    rows = conn.execute(
        """
        SELECT DISTINCT p.sigla, a.art_id
        FROM palavra_chave k
        JOIN artigo a ON a.art_id = k.art_id
        JOIN periodico p ON p.per_id = a.per_id
        WHERE k.termo_aut_id = ?
        """,
        (termo_aut_id,),
    ).fetchall()
    art_ids = {r["art_id"] for r in rows}
    siglas = sorted({str(r["sigla"]).upper() for r in rows})
    return len(art_ids), siglas


@router.get("/clusters", response_model=list[ClusterItem])
def list_curation_clusters(
    tipo: Literal["instituicao", "palavra_chave", "todos"] = Query(default="todos"),
    metodo: Literal["fingerprint", "ngram_2", "rapidfuzz"] = Query(default="fingerprint"),
    threshold: float = Query(default=91.0, ge=75.0, le=99.0),
    min_count: int = Query(default=1, ge=1, le=50),
    limit: int = Query(default=30, ge=1, le=100),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> list[ClusterItem]:
    """Delega integralmente ao motor determinístico `silver.batch_studio` (sem alterar o corpus)."""
    results: list[ClusterItem] = []
    algo_label = _METHOD_MAP[metodo]

    if tipo in ("instituicao", "todos"):
        raw_ins = cluster_institutions(conn, method=metodo, threshold=threshold, min_count=min_count)[:limit]
        for idx, cl in enumerate(raw_ins, start=1):
            canon_label = cl["sugestao_canonico_label"]
            canon_id = cl["sugestao_canonico_id"]
            cid = f"CLU-INST-{hashlib.sha256(f'{metodo}::{canon_id}'.encode()).hexdigest()[:6].upper()}"
            variants: list[ClusterVariantItem] = []
            scores: list[float] = []
            ror_found = None
            pais_found = None
            for m in cl["membros"]:
                sim = round(float(fuzz.token_sort_ratio(canon_label.lower(), m["label"].lower())) / 100.0, 2)
                scores.append(sim)
                n_art, siglas = _journals_for_institution(conn, m["id"])
                if not ror_found and m.get("ror_id"):
                    ror_found = m["ror_id"]
                if not pais_found and m.get("pais"):
                    pais_found = m["pais"]
                variants.append(
                    ClusterVariantItem(
                        id=m["id"],
                        rotulo_observado=m["label"],
                        escore_similaridade=sim,
                        ocorrencias_autorias=int(m["count"]),
                        artigos_afetados=n_art,
                        periodicos_presentes=siglas[:6],
                        selecionado_padrao=True,
                        sigla=m.get("sigla"),
                        ror_id=m.get("ror_id"),
                        pais=m.get("pais"),
                    )
                )
            avg_score = round(sum(scores) / len(scores), 2) if scores else 1.0
            ror_url = f"https://ror.org/{ror_found.split('/')[-1]}" if ror_found else "https://ror.org/"
            results.append(
                ClusterItem(
                    cluster_id=cid,
                    tipo="instituicao",
                    canonico_id=canon_id,
                    canonico_proposto=canon_label,
                    algoritmo=algo_label,
                    escore_cluster=avg_score,
                    status="pendente",
                    variantes=variants,
                    sugestao_externa=ClusterExternalSuggestion(
                        read_only=True,
                        fonte="ROR API v2 / Heurística Determinística",
                        modelo_ia="deterministico+ror-v2",
                        rotulo_sugerido=canon_label,
                        identificador_externo=ror_found or "Pendente consulta ROR API v2",
                        pais_ou_escopo=pais_found or "Brasil / Internacional",
                        url_externa=ror_url,
                        racional_ia=(
                            f"Agrupamento {algo_label} identificou {len(variants)} variantes lexicais sob "
                            f"'{canon_label}'. Revise individualmente cada checkbox antes de confirmar a fusão reversível."
                        ),
                    ),
                )
            )

    if tipo in ("palavra_chave", "todos"):
        raw_kw = cluster_keywords(conn, method=metodo, threshold=max(threshold, 88.0), min_count=max(min_count, 2))[:limit]
        for cl in raw_kw:
            canon_label = cl["sugestao_canonico_label"]
            canon_id = cl["sugestao_canonico_id"]
            cid = f"CLU-KW-{hashlib.sha256(f'{metodo}::{canon_id}'.encode()).hexdigest()[:6].upper()}"
            variants = []
            scores = []
            for m in cl["membros"]:
                sim = round(float(fuzz.token_sort_ratio(canon_label.lower(), m["label"].lower())) / 100.0, 2)
                scores.append(sim)
                n_art, siglas = _journals_for_term(conn, m["id"])
                variants.append(
                    ClusterVariantItem(
                        id=m["id"],
                        rotulo_observado=m["label"],
                        escore_similaridade=sim,
                        ocorrencias_autorias=int(m["count"]),
                        artigos_afetados=n_art,
                        periodicos_presentes=siglas[:6],
                        selecionado_padrao=True,
                    )
                )
            avg_score = round(sum(scores) / len(scores), 2) if scores else 1.0
            results.append(
                ClusterItem(
                    cluster_id=cid,
                    tipo="palavra_chave",
                    canonico_id=canon_id,
                    canonico_proposto=canon_label,
                    algoritmo=algo_label,
                    escore_cluster=avg_score,
                    status="pendente",
                    variantes=variants,
                    sugestao_externa=ClusterExternalSuggestion(
                        read_only=True,
                        fonte="Vocabulário Controlado / TBCI",
                        modelo_ia="deterministico+tbci",
                        rotulo_sugerido=canon_label,
                        identificador_externo=canon_id,
                        pais_ou_escopo="Ciência da Informação (PT/EN/ES)",
                        url_externa="https://www.ibict.br/",
                        racional_ia=(
                            f"Agrupamento {algo_label} detectou {len(variants)} variantes terminológicas para "
                            f"'{canon_label}'. O termo observado na Bronze permanece integralmente preservado."
                        ),
                    ),
                )
            )

    return results


@router.post("/clusters/{cluster_id}/decide", response_model=DecisionResponse)
def decide_cluster(
    cluster_id: str,
    payload: DecisionRequest,
    conn: Any = Depends(get_db),
    active_reviewer: str = Depends(get_active_reviewer),
) -> DecisionResponse:
    reviewer = payload.reviewer.strip() or active_reviewer
    if payload.tipo == "instituicao":
        res = apply_institution_cluster_merge(
            conn,
            canonical_ins_id=payload.canonical_id,
            merge_ins_ids=payload.selected_variant_ids,
            new_canonical_name=payload.canonical_label.strip(),
            sigla=payload.sigla,
            ror_id=payload.ror_id,
            pais=payload.pais,
            responsavel=reviewer,
            justificativa=payload.justification.strip(),
        )
    else:
        res = apply_keyword_cluster_merge(
            conn,
            canonical_termo_id=payload.canonical_id,
            merge_termo_ids=payload.selected_variant_ids,
            new_termo_norm=payload.canonical_label.strip(),
            responsavel=reviewer,
            justificativa=payload.justification.strip(),
        )
    return DecisionResponse(
        dec_id=res["decisao_id"],
        status="aprovado",
        revisor=reviewer,
        utc=utc_now_iso(),
        merged_count=int(res["merged_count"]),
        reassigned_occurrences=int(res["reassigned_occurrences"]),
        message=f"Decisão {res['decisao_id']} registrada ({cluster_id}) — reversível em 1 clique na Tela 9.",
    )


@router.get("/authors/candidates", response_model=list[AuthorCandidateItem])
def list_author_candidates(
    status_filter: str = Query(default="pendente", alias="status"),
    min_score: float = Query(default=0.0, ge=0.0, le=1.0),
    limit: int = Query(default=50, ge=1, le=200),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> list[AuthorCandidateItem]:
    rows = conn.execute(
        """
        SELECT cand_id, entidade_a_id, entidade_b_id, score_deterministico,
               regra_disparo, evidencias_json, sugestao_ia_json, status
        FROM candidato_reconciliacao
        WHERE tipo_reconciliacao = 'desambiguacao_autor' AND status = ? AND score_deterministico >= ?
        ORDER BY score_deterministico DESC, cand_id
        LIMIT ?
        """,
        (status_filter, min_score, limit),
    ).fetchall()
    out: list[AuthorCandidateItem] = []
    for r in rows:
        out.append(
            AuthorCandidateItem(
                cand_id=r["cand_id"],
                entidade_a_id=r["entidade_a_id"],
                entidade_b_id=r["entidade_b_id"],
                score_deterministico=round(float(r["score_deterministico"]), 4),
                regra_disparo=r["regra_disparo"],
                status=r["status"],
                evidencias=json.loads(r["evidencias_json"]) if r["evidencias_json"] else {},
                sugestao_ia=json.loads(r["sugestao_ia_json"]) if r["sugestao_ia_json"] else None,
                sugestao_ia_read_only=True,
            )
        )
    return out


@router.post("/authors/merge", response_model=DecisionResponse)
def merge_author_candidate(
    payload: AuthorMergeRequest,
    conn: Any = Depends(get_db),
    active_reviewer: str = Depends(get_active_reviewer),
) -> DecisionResponse:
    reviewer = payload.reviewer.strip() or active_reviewer
    try:
        dec_id = apply_candidate_decision(
            conn,
            payload.cand_id,
            payload.decision,
            justificativa=payload.justification.strip(),
            responsavel=reviewer,
            evidencia_fonte=payload.evidencia_fonte,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return DecisionResponse(
        dec_id=dec_id,
        status=payload.decision,
        revisor=reviewer,
        utc=utc_now_iso(),
        message=f"Decisão autoral {dec_id} registrada ({payload.decision}) — reversível na Tela 9.",
    )
