"""Rotas das Telas 4, 5 e 6: Conflitos VAL-008 + ORCID, Instituições + ROR + Endogenia e Curadoria Temática."""

from __future__ import annotations

import json
import math
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from scientiagraph.api.deps import get_active_reviewer, get_db
from scientiagraph.api.schemas import DecisionResponse, PaginatedResponse
from scientiagraph.db.connection import utc_now_iso
from scientiagraph.silver.batch_studio import (
    apply_compound_keyword_split_batch,
    split_compound_keyword_text,
)
from scientiagraph.silver.external_reconciler import (
    apply_orcid_val008_resolution,
    apply_ror_enrichment_to_institution,
    lookup_orcid_public,
    reconcile_institution_ror,
)
from scientiagraph.ui.pages_curation import assign_term_category, create_thematic_category

router = APIRouter(prefix="/curation", tags=["curation-entities"])


def _opt_str(v: Any) -> Optional[str]:
    if v is None:
        return None
    s = str(v).strip()
    return s if s else None


# ---------------------------------------------------------------------------
# Tela 4 — Conflitos VAL-008 & Consulta ORCID Pública (somente leitura)
# ---------------------------------------------------------------------------


class Val008OccurrenceItem(BaseModel):
    oco_id: str
    ordem: int
    nome_original: str
    orcid_original: Optional[str] = None
    orcid_normalizado: Optional[str] = None
    afiliacao_original: Optional[str] = None
    status_validacao: str


class Val008ConflictItem(BaseModel):
    achado_id: str
    art_id: str
    journal_sigla: str
    ano: Optional[int] = None
    titulo: str
    url_ojs: Optional[str] = None
    orcid_conflitante: Optional[str] = None
    mensagem: str
    ocorrencias: list[Val008OccurrenceItem]


class OrcidLookupRequest(BaseModel):
    orcid: str = Field(..., min_length=15)


class Val008ResolveRequest(BaseModel):
    art_id: str
    keep_oco_id: str
    clear_oco_ids: list[str] = Field(..., min_length=1)
    reviewer: str = Field(..., min_length=2)
    justification: str = Field(..., min_length=5)
    evidencia_fonte: Optional[str] = None


@router.get("/authors/val008", response_model=list[Val008ConflictItem])
def list_val008_conflicts(
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> list[Val008ConflictItem]:
    rows = conn.execute(
        """
        SELECT v.achado_id, v.entidade_id AS art_id, v.mensagem, v.valor_observado,
               a.titulo_original, a.ano, a.url_artigo, p.sigla, p.url_portal
        FROM achado_validacao v
        JOIN artigo a ON a.art_id = v.entidade_id
        JOIN periodico p ON p.per_id = a.per_id
        WHERE v.regra_codigo = 'VAL-008' AND v.status_resolucao = 'aberto'
        ORDER BY p.sigla, a.ano DESC, v.achado_id
        """
    ).fetchall()

    items: list[Val008ConflictItem] = []
    for r in rows:
        orcid_c = _opt_str(r["valor_observado"])

        ocos = conn.execute(
            """
            SELECT oco_id, ordem, nome_original, orcid_original, orcid_normalizado,
                   afiliacao_original, afiliacao_ausente, status_validacao
            FROM ocorrencia_autoria
            WHERE art_id = ?
            ORDER BY ordem
            """,
            (r["art_id"],),
        ).fetchall()

        if not orcid_c:
            # Infere o ORCID repetido nas ocorrências do artigo
            seen: dict[str, int] = {}
            for o in ocos:
                oc = _opt_str(o["orcid_normalizado"])
                if oc:
                    seen[oc] = seen.get(oc, 0) + 1
                    if seen[oc] >= 2:
                        orcid_c = oc
                        break

        items.append(
            Val008ConflictItem(
                achado_id=r["achado_id"],
                art_id=r["art_id"],
                journal_sigla=str(r["sigla"]).upper(),
                ano=int(r["ano"]) if r["ano"] is not None else None,
                titulo=r["titulo_original"],
                url_ojs=_opt_str(r["url_artigo"]) or _opt_str(r["url_portal"]),
                orcid_conflitante=orcid_c,
                mensagem=r["mensagem"],
                ocorrencias=[
                    Val008OccurrenceItem(
                        oco_id=o["oco_id"],
                        ordem=int(o["ordem"]),
                        nome_original=o["nome_original"],
                        orcid_original=_opt_str(o["orcid_original"]),
                        orcid_normalizado=_opt_str(o["orcid_normalizado"]),
                        afiliacao_original=None if o["afiliacao_ausente"] else _opt_str(o["afiliacao_original"]),
                        status_validacao=o["status_validacao"],
                    )
                    for o in ocos
                ],
            )
        )
    return items


@router.post("/authors/val008/orcid-lookup")
def lookup_orcid_readonly(
    payload: OrcidLookupRequest,
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> dict[str, Any]:
    """Consulta consultiva (read_only=True) ao registro público ORCID v3 com cache SHA-256."""
    res = lookup_orcid_public(conn, payload.orcid)
    return {**res, "read_only": True}


@router.post("/authors/val008/resolve", response_model=DecisionResponse)
def resolve_val008_conflict(
    payload: Val008ResolveRequest,
    conn: Any = Depends(get_db),
    active_reviewer: str = Depends(get_active_reviewer),
) -> DecisionResponse:
    reviewer = payload.reviewer.strip() or active_reviewer
    res = apply_orcid_val008_resolution(
        conn,
        art_id=payload.art_id,
        keep_oco_id=payload.keep_oco_id,
        clear_oco_ids=payload.clear_oco_ids,
        responsavel=reviewer,
        justificativa=payload.justification.strip(),
        evidencia_fonte=payload.evidencia_fonte,
    )
    return DecisionResponse(
        dec_id=res["decisao_id"],
        status="resolvido",
        revisor=reviewer,
        utc=utc_now_iso(),
        reassigned_occurrences=int(res["cleared_count"]),
        message=f"Conflito VAL-008 ({payload.art_id}) resolvido com {res['decisao_id']} — reversível na Tela 9.",
    )


# ---------------------------------------------------------------------------
# Tela 5 — Curadoria de Instituições, ROR API v2 & Endogenia Editorial
# ---------------------------------------------------------------------------


class InstitutionRowItem(BaseModel):
    ins_id: str
    nome_canonico: str
    sigla: Optional[str] = None
    pais: Optional[str] = None
    uf: Optional[str] = None
    ror_id: Optional[str] = None
    status_curadoria: str
    n_ocorrencias: int
    n_artigos: int
    variantes: list[str]


class JournalEndogenyRow(BaseModel):
    per_id: str
    sigla: str
    titulo: str
    instituicao_editora: Optional[str] = None
    autorias_total: int
    autorias_com_afil: int
    cobertura_institucional_pct: Optional[float] = None
    ressalva_lt_50: bool
    autorias_endogenas: int
    taxa_endogenia_pct: Optional[float] = None


class InstitutionsOverviewResponse(BaseModel):
    total_active: int
    with_ror: int
    without_ror: int
    page: int
    page_size: int
    total_filtered: int
    total_pages: int
    items: list[InstitutionRowItem]
    endogeny: list[JournalEndogenyRow]


class RorApplyRequest(BaseModel):
    ror_id: str = Field(..., min_length=5)
    nome_canonico: str = Field(..., min_length=2)
    sigla: Optional[str] = None
    pais: Optional[str] = None
    reviewer: str = Field(..., min_length=2)
    justification: str = Field(..., min_length=5)


@router.get("/institutions", response_model=InstitutionsOverviewResponse)
def list_institutions_and_endogeny(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=5, le=100),
    search: Optional[str] = Query(default=None),
    only_without_ror: bool = Query(default=False),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> InstitutionsOverviewResponse:
    summary = conn.execute(
        """
        SELECT
            COUNT(*) AS total_active,
            SUM(CASE WHEN ror_id IS NOT NULL AND trim(ror_id) != '' THEN 1 ELSE 0 END) AS with_ror
        FROM instituicao
        WHERE ativo = 1
        """
    ).fetchone()
    total_active = int(summary["total_active"] or 0)
    with_ror = int(summary["with_ror"] or 0)

    where = ["i.ativo = 1"]
    params: list[Any] = []
    if only_without_ror:
        where.append("(i.ror_id IS NULL OR trim(i.ror_id) = '')")
    if status_filter and status_filter != "todos":
        where.append("i.status_curadoria = ?")
        params.append(status_filter)
    if search and search.strip():
        like = f"%{search.strip().lower()}%"
        where.append("(lower(i.nome_canonico) LIKE ? OR lower(COALESCE(i.sigla, '')) LIKE ? OR lower(i.ins_id) LIKE ?)")
        params.extend([like, like, like])

    where_sql = " AND ".join(where)
    total_filtered = int(
        conn.execute(f"SELECT COUNT(*) FROM instituicao i WHERE {where_sql}", params).fetchone()[0]
    )
    total_pages = max(1, math.ceil(total_filtered / page_size))
    offset = (min(page, total_pages) - 1) * page_size

    rows = conn.execute(
        f"""
        SELECT i.ins_id, i.nome_canonico, i.sigla, i.pais, i.uf, i.ror_id,
               i.status_curadoria, i.variantes_json,
               COUNT(oi.oco_ins_id) AS n_ocorrencias,
               COUNT(DISTINCT o.art_id) AS n_artigos
        FROM instituicao i
        LEFT JOIN ocorrencia_instituicao oi ON oi.ins_id = i.ins_id
        LEFT JOIN ocorrencia_autoria o ON o.oco_id = oi.oco_id
        WHERE {where_sql}
        GROUP BY i.ins_id, i.nome_canonico, i.sigla, i.pais, i.uf, i.ror_id,
                 i.status_curadoria, i.variantes_json
        ORDER BY n_ocorrencias DESC, i.nome_canonico
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    ).fetchall()

    items: list[InstitutionRowItem] = []
    for r in rows:
        try:
            vlist = json.loads(r["variantes_json"] or "[]")
            if not isinstance(vlist, list):
                vlist = []
        except Exception:
            vlist = []
        items.append(
            InstitutionRowItem(
                ins_id=r["ins_id"],
                nome_canonico=r["nome_canonico"],
                sigla=_opt_str(r["sigla"]),
                pais=_opt_str(r["pais"]),
                uf=_opt_str(r["uf"]),
                ror_id=_opt_str(r["ror_id"]),
                status_curadoria=r["status_curadoria"],
                n_ocorrencias=int(r["n_ocorrencias"] or 0),
                n_artigos=int(r["n_artigos"] or 0),
                variantes=[str(x) for x in vlist[:10]],
            )
        )

    # Endogenia editorial por periódico (usando apenas autorias com afiliação observada no denominador!)
    endo_rows = conn.execute(
        """
        SELECT p.per_id, p.sigla, p.titulo, p.instituicao_editora_original, p.ins_editora_id,
               (SELECT COUNT(*) FROM ocorrencia_autoria o JOIN artigo a ON a.art_id = o.art_id WHERE a.per_id = p.per_id) AS aut_total,
               (SELECT COUNT(*) FROM ocorrencia_autoria o JOIN artigo a ON a.art_id = o.art_id WHERE a.per_id = p.per_id AND o.afiliacao_ausente = 0) AS aut_com_afil,
               (SELECT COUNT(DISTINCT o.oco_id)
                FROM ocorrencia_autoria o
                JOIN artigo a ON a.art_id = o.art_id
                JOIN ocorrencia_instituicao oi ON oi.oco_id = o.oco_id
                LEFT JOIN instituicao i ON i.ins_id = oi.ins_id
                WHERE a.per_id = p.per_id
                  AND o.afiliacao_ausente = 0
                  AND (
                      (p.ins_editora_id IS NOT NULL AND oi.ins_id = p.ins_editora_id)
                      OR (
                          p.instituicao_editora_original IS NOT NULL
                          AND length(trim(p.instituicao_editora_original)) >= 4
                          AND (
                              lower(COALESCE(i.nome_canonico, oi.afiliacao_normalizada, '')) LIKE '%' || lower(trim(p.instituicao_editora_original)) || '%'
                              OR lower(trim(p.instituicao_editora_original)) LIKE '%' || lower(COALESCE(i.sigla, '____NEVER____')) || '%'
                          )
                      )
                  )
               ) AS aut_endogenas
        FROM periodico p
        WHERE p.in_corpus_17 = 1
        ORDER BY p.per_id
        """
    ).fetchall()

    endogeny: list[JournalEndogenyRow] = []
    for e in endo_rows:
        tot = int(e["aut_total"] or 0)
        com_af = int(e["aut_com_afil"] or 0)
        endog = int(e["aut_endogenas"] or 0)
        cov_pct = round(100.0 * com_af / tot, 2) if (tot > 0 and com_af > 0) else None
        taxa_end = round(100.0 * endog / com_af, 2) if com_af > 0 else None
        endogeny.append(
            JournalEndogenyRow(
                per_id=e["per_id"],
                sigla=str(e["sigla"]).upper(),
                titulo=e["titulo"],
                instituicao_editora=_opt_str(e["instituicao_editora_original"]),
                autorias_total=tot,
                autorias_com_afil=com_af,
                cobertura_institucional_pct=cov_pct,
                ressalva_lt_50=cov_pct is None or cov_pct < 50.0,
                autorias_endogenas=endog,
                taxa_endogenia_pct=taxa_end,
            )
        )

    return InstitutionsOverviewResponse(
        total_active=total_active,
        with_ror=with_ror,
        without_ror=max(0, total_active - with_ror),
        page=min(page, total_pages),
        page_size=page_size,
        total_filtered=total_filtered,
        total_pages=total_pages,
        items=items,
        endogeny=endogeny,
    )


@router.post("/institutions/{ins_id}/ror-lookup")
def lookup_institution_ror_readonly(
    ins_id: str,
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT ins_id, nome_canonico FROM instituicao WHERE ins_id = ?",
        (ins_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Instituição '{ins_id}' não encontrada.")
    res = reconcile_institution_ror(conn, row["nome_canonico"])
    return {**res, "ins_id": ins_id, "read_only": True}


@router.post("/institutions/{ins_id}/ror-apply", response_model=DecisionResponse)
def apply_institution_ror(
    ins_id: str,
    payload: RorApplyRequest,
    conn: Any = Depends(get_db),
    active_reviewer: str = Depends(get_active_reviewer),
) -> DecisionResponse:
    reviewer = payload.reviewer.strip() or active_reviewer
    try:
        res = apply_ror_enrichment_to_institution(
            conn,
            ins_id=ins_id,
            ror_id=payload.ror_id,
            nome_canonico=payload.nome_canonico,
            sigla=payload.sigla,
            pais=payload.pais,
            responsavel=reviewer,
            justificativa=payload.justification.strip(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return DecisionResponse(
        dec_id=res["decisao_id"],
        status="aprovado",
        revisor=reviewer,
        utc=utc_now_iso(),
        message=f"Vínculo ROR aplicado a {ins_id} ({res['decisao_id']}) — reversível na Tela 9.",
    )


# ---------------------------------------------------------------------------
# Tela 6 — Curadoria Temática, Vocabulário Controlado & Termos Compostos
# ---------------------------------------------------------------------------


class ThematicCategoryItem(BaseModel):
    cat_id: str
    rotulo: str
    definicao: Optional[str] = None
    vocabulario_versao: str
    n_termos: int
    n_artigos: int


class ThematicTermItem(BaseModel):
    termo_aut_id: str
    termo_normalizado: str
    cat_id: Optional[str] = None
    cat_rotulo: Optional[str] = None
    status_curadoria: str
    n_ocorrencias: int
    n_artigos: int


class CompoundKeywordItem(BaseModel):
    pal_id: str
    art_id: str
    journal_sigla: str
    termo_original: str
    tokens_preview: list[str]


class ThematicOverviewResponse(BaseModel):
    total_terms: int
    classified_terms: int
    compound_pending_total: int
    categories: list[ThematicCategoryItem]
    terms: PaginatedResponse[ThematicTermItem]
    compound_samples: list[CompoundKeywordItem]


class CreateCategoryRequest(BaseModel):
    rotulo: str = Field(..., min_length=3)
    definicao: str = ""
    reviewer: str = Field(..., min_length=2)


class AssignTermCategoryRequest(BaseModel):
    cat_id: Optional[str] = None
    reviewer: str = Field(..., min_length=2)
    justification: str = Field(..., min_length=5)


class SplitCompoundRequest(BaseModel):
    pal_ids: list[str] = Field(..., min_length=1)
    reviewer: str = Field(..., min_length=2)
    justification: str = Field(..., min_length=5)


@router.get("/thematic/overview", response_model=ThematicOverviewResponse)
def get_thematic_overview(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=5, le=100),
    search: Optional[str] = Query(default=None),
    cat_filter: Optional[str] = Query(default=None, alias="cat_id"),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> ThematicOverviewResponse:
    tot_row = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM termo_autoridade WHERE status_curadoria != 'inativo') AS total_terms,
            (SELECT COUNT(*) FROM termo_autoridade WHERE cat_id IS NOT NULL AND status_curadoria != 'inativo') AS classified_terms,
            (SELECT COUNT(*) FROM palavra_chave WHERE flag_termo_composto = 1) AS compound_total
        """
    ).fetchone()

    cat_rows = conn.execute(
        """
        SELECT c.cat_id, c.rotulo, c.definicao, c.vocabulario_versao,
               COUNT(DISTINCT t.termo_aut_id) AS n_termos,
               COUNT(DISTINCT k.art_id) AS n_artigos
        FROM categoria_tematica c
        LEFT JOIN termo_autoridade t ON t.cat_id = c.cat_id AND t.status_curadoria != 'inativo'
        LEFT JOIN palavra_chave k ON k.cat_id = c.cat_id
        WHERE c.ativa = 1
        GROUP BY c.cat_id, c.rotulo, c.definicao, c.vocabulario_versao
        ORDER BY n_termos DESC, c.rotulo
        """
    ).fetchall()

    where = ["t.status_curadoria != 'inativo'"]
    params: list[Any] = []
    if cat_filter == "SEM_CATEGORIA":
        where.append("t.cat_id IS NULL")
    elif cat_filter and cat_filter != "ALL":
        where.append("t.cat_id = ?")
        params.append(cat_filter)
    if search and search.strip():
        where.append("lower(t.termo_normalizado) LIKE ?")
        params.append(f"%{search.strip().lower()}%")

    where_sql = " AND ".join(where)
    total_filtered = int(
        conn.execute(f"SELECT COUNT(*) FROM termo_autoridade t WHERE {where_sql}", params).fetchone()[0]
    )
    total_pages = max(1, math.ceil(total_filtered / page_size))
    safe_page = min(page, total_pages)
    offset = (safe_page - 1) * page_size

    term_rows = conn.execute(
        f"""
        SELECT t.termo_aut_id, t.termo_normalizado, t.cat_id, c.rotulo AS cat_rotulo,
               t.status_curadoria,
               COUNT(k.pal_id) AS n_ocorrencias,
               COUNT(DISTINCT k.art_id) AS n_artigos
        FROM termo_autoridade t
        LEFT JOIN categoria_tematica c ON c.cat_id = t.cat_id
        LEFT JOIN palavra_chave k ON k.termo_aut_id = t.termo_aut_id
        WHERE {where_sql}
        GROUP BY t.termo_aut_id, t.termo_normalizado, t.cat_id, c.rotulo, t.status_curadoria
        ORDER BY n_artigos DESC, t.termo_normalizado
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    ).fetchall()

    comp_rows = conn.execute(
        """
        SELECT k.pal_id, k.art_id, p.sigla, k.termo_original
        FROM palavra_chave k
        JOIN artigo a ON a.art_id = k.art_id
        JOIN periodico p ON p.per_id = a.per_id
        WHERE k.flag_termo_composto = 1
        ORDER BY p.sigla, k.pal_id
        LIMIT 30
        """
    ).fetchall()

    return ThematicOverviewResponse(
        total_terms=int(tot_row["total_terms"] or 0),
        classified_terms=int(tot_row["classified_terms"] or 0),
        compound_pending_total=int(tot_row["compound_total"] or 0),
        categories=[
            ThematicCategoryItem(
                cat_id=c["cat_id"],
                rotulo=c["rotulo"],
                definicao=_opt_str(c["definicao"]),
                vocabulario_versao=c["vocabulario_versao"],
                n_termos=int(c["n_termos"] or 0),
                n_artigos=int(c["n_artigos"] or 0),
            )
            for c in cat_rows
        ],
        terms=PaginatedResponse[ThematicTermItem](
            items=[
                ThematicTermItem(
                    termo_aut_id=t["termo_aut_id"],
                    termo_normalizado=t["termo_normalizado"],
                    cat_id=_opt_str(t["cat_id"]),
                    cat_rotulo=_opt_str(t["cat_rotulo"]),
                    status_curadoria=t["status_curadoria"],
                    n_ocorrencias=int(t["n_ocorrencias"] or 0),
                    n_artigos=int(t["n_artigos"] or 0),
                )
                for t in term_rows
            ],
            total=total_filtered,
            page=safe_page,
            page_size=page_size,
            total_pages=total_pages,
        ),
        compound_samples=[
            CompoundKeywordItem(
                pal_id=c["pal_id"],
                art_id=c["art_id"],
                journal_sigla=str(c["sigla"]).upper(),
                termo_original=c["termo_original"],
                tokens_preview=split_compound_keyword_text(c["termo_original"]),
            )
            for c in comp_rows
        ],
    )


@router.post("/thematic/categories")
def create_category_endpoint(
    payload: CreateCategoryRequest,
    conn: Any = Depends(get_db),
    active_reviewer: str = Depends(get_active_reviewer),
) -> dict[str, str]:
    reviewer = payload.reviewer.strip() or active_reviewer
    try:
        cat_id = create_thematic_category(
            conn,
            rotulo=payload.rotulo,
            definicao=payload.definicao,
            responsavel=reviewer,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"cat_id": cat_id, "rotulo": payload.rotulo.strip()}


@router.post("/thematic/terms/{termo_aut_id}/assign", response_model=DecisionResponse)
def assign_term_endpoint(
    termo_aut_id: str,
    payload: AssignTermCategoryRequest,
    conn: Any = Depends(get_db),
    active_reviewer: str = Depends(get_active_reviewer),
) -> DecisionResponse:
    reviewer = payload.reviewer.strip() or active_reviewer
    try:
        dec_id = assign_term_category(
            conn,
            termo_aut_id=termo_aut_id,
            cat_id=payload.cat_id,
            responsavel=reviewer,
            justificativa=payload.justification.strip(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return DecisionResponse(
        dec_id=dec_id,
        status="aprovado",
        revisor=reviewer,
        utc=utc_now_iso(),
        message=f"Classificação temática registrada ({dec_id}) — reversível na Tela 9.",
    )


@router.post("/thematic/compound/split", response_model=DecisionResponse)
def split_compound_endpoint(
    payload: SplitCompoundRequest,
    conn: Any = Depends(get_db),
    active_reviewer: str = Depends(get_active_reviewer),
) -> DecisionResponse:
    reviewer = payload.reviewer.strip() or active_reviewer
    res = apply_compound_keyword_split_batch(
        conn,
        pal_ids=payload.pal_ids,
        responsavel=reviewer,
        justificativa=payload.justification.strip(),
    )
    return DecisionResponse(
        dec_id=res["decisao_id"],
        status="aprovado",
        revisor=reviewer,
        utc=utc_now_iso(),
        merged_count=int(res["parents_split"]),
        reassigned_occurrences=int(res["tokens_inserted"]),
        message=(
            f"Split controlado concluído ({res['decisao_id']}): {res['parents_split']} termo(s) composto(s) "
            f"desdobrado(s) em {res['tokens_inserted']} token(s), preservando o original na Bronze."
        ),
    )
