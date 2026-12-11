"""Rotas das Telas 1 e 3: Dashboard de Qualidade, Artigos paginados e Proveniência Forense."""

from __future__ import annotations

import json
import math
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from scientiagraph import __version__
from scientiagraph.api.deps import get_active_reviewer, get_db
from scientiagraph.api.schemas import (
    ArticleForensicItem,
    CorpusTotals,
    HumanValidationMeta,
    JournalCoverageItem,
    PaginatedResponse,
    ProvenanceBlockII,
    ProvenanceResponse,
    QualityDashboardResponse,
    ValidationRuleSummary,
)
from scientiagraph.bronze.portal_auditor import derive_ojs_archive_url
from scientiagraph.config import load_config
from scientiagraph.gold.presence import load_periodization_scheme, map_year_to_period

router = APIRouter(tags=["dashboard-forensic"])

_VAL_RULE_CATALOG: list[tuple[str, str, str, str]] = [
    ("VAL-001", "Campos obrigatórios", "erro", "Verifica presença de título original e ano do fascículo."),
    ("VAL-002", "Recorte temporal 2015–2025", "erro", "Sinaliza anos fora do recorte principal do corpus."),
    ("VAL-003", "Consistência ano × rótulo edição", "alerta", "Confronta o campo Ano com o rótulo do fascículo."),
    ("VAL-004", "Data eletrônica × ano fascículo", "info", "Registra diferença informativa entre data eletrônica e fascículo."),
    ("VAL-005", "Contagem de autores", "erro", "Confronta nº de autores informado vs ocorrências extraídas."),
    ("VAL-006", "Ordem de autoria contígua", "erro", "Valida sequência contígua 1..N sem saltos ou duplicações."),
    ("VAL-007", "Sintaxe e dígito ORCID (ISO 7064)", "erro", "Valida formato 0000-0000-0000-000X e dígito MOD 11-2."),
    ("VAL-008", "Conflito ORCID intra-artigo", "erro", "Detecta mesmo ORCID atribuído a autores distintos no mesmo artigo."),
    ("VAL-009", "Sintaxe de DOI", "erro", "Verifica sintaxe canônica 10.xxxx/... do DOI."),
    ("VAL-010", "Seção editorial inelegível", "erro", "Identifica editoriais, resenhas, entrevistas, erratas e traduções."),
    ("VAL-011", "Seção editorial fronteiriça", "alerta", "Encaminha relatos, comunicações orais e eventos para revisão humana."),
    ("VAL-012", "Palavras-chave compostas", "alerta", "Preserva termos compostos sem cisão automática para split controlado."),
    ("VAL-013", "Múltiplas afiliações / delimitador", "alerta", "Sinaliza ocorrências com múltiplas afiliações ou delimitador ambíguo."),
    ("VAL-014", "Cobertura por periódico (<50% / <90%)", "alerta", "Dispara alerta de cobertura institucional <50% e palavras-chave <90%."),
]


def _opt_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def _build_article_forensic_item(
    conn: Any,
    row: Any,
    period_map_periods: list[Any],
    val008_by_art: dict[str, str],
    dec_by_art: dict[str, HumanValidationMeta],
) -> ArticleForensicItem:
    art_id = row["art_id"]
    first_oco = conn.execute(
        """
        SELECT o.oco_id, o.aut_id, o.nome_original, o.nome_normalizado,
               o.afiliacao_original, o.afiliacao_ausente,
               o.orcid_original, o.orcid_normalizado,
               au.nome_canonico
        FROM ocorrencia_autoria o
        LEFT JOIN autor au ON au.aut_id = o.aut_id
        WHERE o.art_id = ?
        ORDER BY o.ordem
        LIMIT 1
        """,
        (art_id,),
    ).fetchone()

    afil_norm: Optional[str] = None
    if first_oco and not first_oco["afiliacao_ausente"]:
        ins_rows = conn.execute(
            """
            SELECT COALESCE(i.nome_canonico, oi.afiliacao_normalizada) AS nome
            FROM ocorrencia_instituicao oi
            LEFT JOIN instituicao i ON i.ins_id = oi.ins_id
            WHERE oi.oco_id = ?
            ORDER BY oi.ordem_afiliacao
            """,
            (first_oco["oco_id"],),
        ).fetchall()
        nomes = [str(x["nome"]).strip() for x in ins_rows if x["nome"] and str(x["nome"]).strip()]
        if nomes:
            afil_norm = " ; ".join(nomes)
        elif _opt_str(first_oco["afiliacao_original"]):
            afil_norm = _opt_str(first_oco["afiliacao_original"])

    kw_rows = conn.execute(
        "SELECT termo_original, termo_normalizado FROM palavra_chave WHERE art_id = ? ORDER BY ordem",
        (art_id,),
    ).fetchall()
    kw_orig_list = [_opt_str(k["termo_original"]) for k in kw_rows if _opt_str(k["termo_original"])]
    kw_norm_list = [_opt_str(k["termo_normalizado"]) for k in kw_rows if _opt_str(k["termo_normalizado"])]

    ano = int(row["ano"]) if row["ano"] is not None else None
    periodo = map_year_to_period(ano, period_map_periods) if ano is not None else None

    val008_msg = val008_by_art.get(art_id)
    hum_meta = dec_by_art.get(art_id)
    if val008_msg:
        st_ep: Any = "conflito_val008"
    elif hum_meta is not None or row["status_validacao"] == "confirmado":
        st_ep = "validado_humano"
        if hum_meta is None:
            hum_meta = HumanValidationMeta(
                revisor=_opt_str(row["validado_por"]) or "auditoria_corpus",
                utc=_opt_str(row["updated_at"]) or _opt_str(row["created_at"]) or "",
                dec_id="AUD-CORPUS",
            )
    else:
        st_ep = "pendente_revisao"

    return ArticleForensicItem(
        art_id=art_id,
        autor_id=_opt_str(first_oco["aut_id"]) if first_oco else None,
        journal_sigla=str(row["sigla"]).upper(),
        journal_titulo=str(row["periodico_titulo"]),
        ano=ano,
        periodo=periodo,
        titulo_observado=_opt_str(row["titulo_original"]),
        titulo_normalizado=_opt_str(row["titulo_normalizado"]) or _opt_str(row["titulo_original"]),
        autor_observado=_opt_str(first_oco["nome_original"]) if first_oco else None,
        autor_normalizado=(
            _opt_str(first_oco["nome_canonico"]) or _opt_str(first_oco["nome_original"])
            if first_oco
            else None
        ),
        afiliacao_observada=(
            None if (not first_oco or first_oco["afiliacao_ausente"]) else _opt_str(first_oco["afiliacao_original"])
        ),
        afiliacao_normalizada=afil_norm,
        orcid_observado=_opt_str(first_oco["orcid_original"]) if first_oco else None,
        orcid_normalizado=_opt_str(first_oco["orcid_normalizado"]) if first_oco else None,
        doi_observado=_opt_str(row["doi_original"]),
        doi_normalizado=_opt_str(row["doi_normalizado"]),
        palavras_chave_observadas="; ".join(kw_orig_list) if kw_orig_list else None,
        palavras_chave_normalizadas=kw_norm_list if kw_norm_list else None,
        url_ojs=_opt_str(row["url_artigo"]) or _opt_str(row["url_portal"]),
        url_acervo_ojs=derive_ojs_archive_url(_opt_str(row["url_portal"])),
        url_fasciculo=_opt_str(row["fasciculo_url"]),
        status_epistemico=st_ep,
        val008_detalhe=val008_msg,
        validacao_humana=hum_meta,
    )


@router.get("/dashboard/quality", response_model=QualityDashboardResponse)
def get_quality_dashboard(
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> QualityDashboardResponse:
    cfg = load_config()
    kpi_row = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM periodico WHERE in_corpus_17 = 1) AS n_per_17,
            (SELECT COUNT(DISTINCT per_id) FROM artigo) AS n_per_ativos,
            (SELECT COUNT(*) FROM artigo) AS n_artigos,
            (SELECT COUNT(*) FROM artigo WHERE elegivel_flag = 1) AS n_artigos_elegiveis,
            (SELECT COUNT(*) FROM ocorrencia_autoria) AS n_autorias,
            (SELECT COUNT(*) FROM achado_validacao WHERE regra_codigo = 'VAL-008' AND status_resolucao = 'aberto') AS n_val008,
            (SELECT COUNT(*) FROM achado_validacao WHERE severidade = 'alerta' AND status_resolucao = 'aberto') AS n_alertas
        """
    ).fetchone()

    cov_rows = conn.execute(
        """
        SELECT
            p.per_id, p.sigla, p.titulo, p.qualis_2021_2024, p.in_strict_6_subset,
            p.instituicao_editora_original, p.issn_eletronico, p.issn_impresso,
            p.url_portal, p.nota_cobertura,
            COUNT(DISTINCT a.art_id) AS artigos,
            (SELECT COUNT(*) FROM ocorrencia_autoria o JOIN artigo a2 ON a2.art_id = o.art_id WHERE a2.per_id = p.per_id) AS autorias,
            (SELECT SUM(CASE WHEN o.afiliacao_ausente = 0 THEN 1 ELSE 0 END)
             FROM ocorrencia_autoria o JOIN artigo a2 ON a2.art_id = o.art_id WHERE a2.per_id = p.per_id) AS n_com_afil,
            (SELECT SUM(CASE WHEN o.orcid_normalizado IS NOT NULL THEN 1 ELSE 0 END)
             FROM ocorrencia_autoria o JOIN artigo a2 ON a2.art_id = o.art_id WHERE a2.per_id = p.per_id) AS n_com_orcid,
            SUM(CASE WHEN a.doi_normalizado IS NOT NULL THEN 1 ELSE 0 END) AS n_com_doi,
            (SELECT COUNT(DISTINCT k.art_id) FROM palavra_chave k JOIN artigo a3 ON a3.art_id = k.art_id WHERE a3.per_id = p.per_id) AS n_com_kw,
            (SELECT COUNT(*) FROM achado_validacao v WHERE v.per_id = p.per_id AND v.regra_codigo = 'VAL-008' AND v.status_resolucao = 'aberto') AS val008_abertos
        FROM periodico p
        LEFT JOIN artigo a ON a.per_id = p.per_id
        WHERE p.in_corpus_17 = 1
        GROUP BY p.per_id, p.sigla, p.titulo, p.qualis_2021_2024, p.in_strict_6_subset,
                 p.instituicao_editora_original, p.issn_eletronico, p.issn_impresso,
                 p.url_portal, p.nota_cobertura
        ORDER BY p.per_id
        """
    ).fetchall()

    journals: list[JournalCoverageItem] = []
    afil_pcts: list[float] = []
    orcid_pcts: list[float] = []
    per_with_doi = 0

    for r in cov_rows:
        n_art = int(r["artigos"] or 0)
        n_aut = int(r["autorias"] or 0)
        n_afil = int(r["n_com_afil"] or 0)
        n_orc = int(r["n_com_orcid"] or 0)
        n_doi = int(r["n_com_doi"] or 0)
        n_kw = int(r["n_com_kw"] or 0)

        # Semiótica epistêmica: se 0 registros com o metadado no periódico (ex.: RACB sem DOI),
        # retornar None (`null` -> "— Ausente na fonte"), nunca `0.0`!
        pct_doi = round(100.0 * n_doi / n_art, 2) if (n_art > 0 and n_doi > 0) else None
        if pct_doi is not None:
            per_with_doi += 1
        pct_afil = round(100.0 * n_afil / n_aut, 2) if (n_aut > 0 and n_afil > 0) else None
        pct_orc = round(100.0 * n_orc / n_aut, 2) if (n_aut > 0 and n_orc > 0) else None
        pct_kw = round(100.0 * n_kw / n_art, 2) if (n_art > 0 and n_kw > 0) else None

        if pct_afil is not None:
            afil_pcts.append(pct_afil)
        if pct_orc is not None:
            orcid_pcts.append(pct_orc)

        journals.append(
            JournalCoverageItem(
                per_id=r["per_id"],
                sigla=str(r["sigla"]).upper(),
                titulo=r["titulo"],
                qualis_2021_2024=_opt_str(r["qualis_2021_2024"]),
                in_strict_6_subset=bool(r["in_strict_6_subset"]),
                instituicao_editora=_opt_str(r["instituicao_editora_original"]),
                issn=_opt_str(r["issn_eletronico"]) or _opt_str(r["issn_impresso"]),
                artigos=n_art,
                autorias=n_aut,
                cobertura_institucional_pct=pct_afil,
                cobertura_doi_pct=pct_doi,
                cobertura_orcid_pct=pct_orc,
                cobertura_kw_pct=pct_kw,
                val008_abertos=int(r["val008_abertos"] or 0),
                url_portal=_opt_str(r["url_portal"]),
                url_acervo_ojs=derive_ojs_archive_url(_opt_str(r["url_portal"])),
                nota_metodologica=_opt_str(r["nota_cobertura"]),
            )
        )

    rule_counts = {
        r["regra_codigo"]: int(r["n"])
        for r in conn.execute(
            "SELECT regra_codigo, COUNT(*) AS n FROM achado_validacao WHERE status_resolucao = 'aberto' GROUP BY regra_codigo"
        ).fetchall()
    }
    rules = [
        ValidationRuleSummary(
            codigo=code,
            nome=nome,
            severidade=sev,  # type: ignore[arg-type]
            ocorrencias_abertas=rule_counts.get(code, 0),
            descricao=desc,
        )
        for code, nome, sev, desc in _VAL_RULE_CATALOG
    ]

    totals = CorpusTotals(
        artigos=int(kpi_row["n_artigos"] or 0),
        artigos_elegiveis=int(kpi_row["n_artigos_elegiveis"] or 0),
        autorias=int(kpi_row["n_autorias"] or 0),
        periodicos=int(kpi_row["n_per_17"] or 17),
        periodicos_ativos=int(kpi_row["n_per_ativos"] or 0),
        regras_validacao=len(_VAL_RULE_CATALOG),
        val008_abertos=int(kpi_row["n_val008"] or 0),
        alertas_abertos=int(kpi_row["n_alertas"] or 0),
        cobertura_institucional_media_pct=round(sum(afil_pcts) / len(afil_pcts), 2) if afil_pcts else None,
        cobertura_orcid_media_pct=round(sum(orcid_pcts) / len(orcid_pcts), 2) if orcid_pcts else None,
        periodicos_com_doi=per_with_doi,
        janela_temporal="2015–2025",
        config_hash=cfg.config_hash[:12],
    )
    return QualityDashboardResponse(totals=totals, journals=journals, rules=rules)


@router.get("/articles", response_model=PaginatedResponse[ArticleForensicItem])
def list_articles_forensic(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    journal: str = Query(default="ALL"),
    status_filter: str = Query(default="todos", alias="status"),
    search: str = Query(default=""),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> PaginatedResponse[ArticleForensicItem]:
    clauses = ["1=1"]
    params: list[Any] = []

    if journal and journal.upper() != "ALL":
        clauses.append("LOWER(p.sigla) = LOWER(?)")
        params.append(journal.strip())

    if search.strip():
        like = f"%{search.strip().lower()}%"
        clauses.append(
            """(
                LOWER(COALESCE(a.art_id, '')) LIKE ?
                OR LOWER(COALESCE(a.id_editorial_principal, '')) LIKE ?
                OR LOWER(COALESCE(a.titulo_original, '')) LIKE ?
                OR LOWER(COALESCE(a.doi_normalizado, '')) LIKE ?
                OR EXISTS (
                    SELECT 1 FROM ocorrencia_autoria o
                    WHERE o.art_id = a.art_id AND (
                        LOWER(COALESCE(o.nome_original, '')) LIKE ?
                        OR LOWER(COALESCE(o.aut_id, '')) LIKE ?
                        OR LOWER(COALESCE(o.orcid_normalizado, '')) LIKE ?
                    )
                )
            )"""
        )
        params.extend([like] * 7)

    if status_filter == "conflito_val008":
        clauses.append(
            "EXISTS (SELECT 1 FROM achado_validacao v WHERE v.entidade_id = a.art_id AND v.regra_codigo = 'VAL-008' AND v.status_resolucao = 'aberto')"
        )
    elif status_filter == "validado_humano":
        clauses.append(
            "(a.status_validacao = 'confirmado' OR EXISTS (SELECT 1 FROM decisao_curadoria d WHERE d.entidade_id = a.art_id AND d.revertida = 0))"
        )
    elif status_filter == "pendente_revisao":
        clauses.append("a.status_validacao <> 'confirmado'")
    elif status_filter == "com_ausentes":
        clauses.append(
            """(
                a.doi_normalizado IS NULL
                OR EXISTS (SELECT 1 FROM ocorrencia_autoria o WHERE o.art_id = a.art_id AND (o.afiliacao_ausente = 1 OR o.orcid_normalizado IS NULL))
                OR NOT EXISTS (SELECT 1 FROM palavra_chave k WHERE k.art_id = a.art_id)
            )"""
        )

    where_sql = " AND ".join(clauses)
    total = int(
        conn.execute(
            f"SELECT COUNT(*) FROM artigo a JOIN periodico p ON p.per_id = a.per_id WHERE {where_sql}",
            params,
        ).fetchone()[0]
    )
    total_pages = max(1, math.ceil(total / page_size))
    safe_page = min(page, total_pages)
    offset = (safe_page - 1) * page_size

    rows = conn.execute(
        f"""
        SELECT a.*, p.sigla, p.titulo AS periodico_titulo, p.url_portal,
               f.url_edicao AS fasciculo_url
        FROM artigo a
        JOIN periodico p ON p.per_id = a.per_id
        LEFT JOIN fasciculo f ON f.fas_id = a.fas_id
        WHERE {where_sql}
        ORDER BY p.per_id, a.ano DESC, a.art_id
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    ).fetchall()

    try:
        scheme = load_periodization_scheme(conn, "bienal_2016_2025")
        periods = scheme.periods
    except Exception:
        periods = []

    val008_map = {
        r["entidade_id"]: str(r["mensagem"])
        for r in conn.execute(
            "SELECT entidade_id, mensagem FROM achado_validacao WHERE regra_codigo = 'VAL-008' AND status_resolucao = 'aberto'"
        ).fetchall()
    }
    dec_map: dict[str, HumanValidationMeta] = {}
    for r in conn.execute(
        "SELECT entidade_id, decisao_id, responsavel, decidido_em FROM decisao_curadoria WHERE revertida = 0 AND entidade_tipo = 'artigo' ORDER BY decidido_em DESC"
    ).fetchall():
        if r["entidade_id"] not in dec_map:
            dec_map[r["entidade_id"]] = HumanValidationMeta(
                revisor=r["responsavel"], utc=r["decidido_em"], dec_id=r["decisao_id"]
            )

    items = [_build_article_forensic_item(conn, r, periods, val008_map, dec_map) for r in rows]
    return PaginatedResponse[ArticleForensicItem](
        items=items,
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/articles/{art_id}/provenance", response_model=ProvenanceResponse)
def get_article_provenance(
    art_id: str,
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> ProvenanceResponse:
    row = conn.execute(
        """
        SELECT a.*, p.sigla, p.titulo AS periodico_titulo, p.url_portal,
               f.url_edicao AS fasciculo_url
        FROM artigo a
        JOIN periodico p ON p.per_id = a.per_id
        LEFT JOIN fasciculo f ON f.fas_id = a.fas_id
        WHERE a.art_id = ?
        """,
        (art_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artigo '{art_id}' não encontrado.")

    try:
        periods = load_periodization_scheme(conn, "bienal_2016_2025").periods
    except Exception:
        periods = []

    val008_row = conn.execute(
        "SELECT mensagem FROM achado_validacao WHERE entidade_id = ? AND regra_codigo = 'VAL-008' AND status_resolucao = 'aberto' LIMIT 1",
        (art_id,),
    ).fetchone()
    val008_map = {art_id: str(val008_row["mensagem"])} if val008_row else {}

    dec_row = conn.execute(
        "SELECT decisao_id, responsavel, decidido_em FROM decisao_curadoria WHERE entidade_id = ? AND revertida = 0 ORDER BY decidido_em DESC LIMIT 1",
        (art_id,),
    ).fetchone()
    dec_map = (
        {
            art_id: HumanValidationMeta(
                revisor=dec_row["responsavel"], utc=dec_row["decidido_em"], dec_id=dec_row["decisao_id"]
            )
        }
        if dec_row
        else {}
    )

    base = _build_article_forensic_item(conn, row, periods, val008_map, dec_map)

    reg_orig = conn.execute(
        """
        SELECT r.bruto_id, r.arquivo_id, b.nome_arquivo, b.sha256 AS arquivo_sha256,
               rb.numero_linha, rb.row_sha256, rb.payload_json
        FROM registro_editorial_original r
        LEFT JOIN bronze_arquivo b ON b.arquivo_id = r.arquivo_id
        LEFT JOIN bronze_registro_bruto rb ON rb.bruto_id = r.bruto_id
        WHERE r.art_id = ?
        LIMIT 1
        """,
        (art_id,),
    ).fetchone()

    regras_rows = conn.execute(
        "SELECT DISTINCT regra_codigo FROM achado_validacao WHERE entidade_id = ? ORDER BY regra_codigo",
        (art_id,),
    ).fetchall()
    regras_aplicadas = [r["regra_codigo"] for r in regras_rows] or ["VAL-001", "VAL-002", "VAL-005", "VAL-007", "VAL-009"]

    payload_bronze: Optional[dict[str, Any]] = None
    if reg_orig and reg_orig["payload_json"]:
        try:
            payload_bronze = json.loads(reg_orig["payload_json"])
        except Exception:
            payload_bronze = None

    prov = ProvenanceBlockII(
        fonte_coleta=_opt_str(row["fonte"]),
        arquivo_origem=_opt_str(reg_orig["nome_arquivo"]) if reg_orig else None,
        linha_planilha=int(reg_orig["numero_linha"]) if (reg_orig and reg_orig["numero_linha"] is not None) else None,
        data_coleta_utc=_opt_str(row["data_coleta"]),
        versao_pipeline=f"scientiagraph-{__version__}",
        regras_aplicadas=regras_aplicadas,
        sha256=_opt_str(reg_orig["row_sha256"]) or _opt_str(reg_orig["arquivo_sha256"]) if reg_orig else None,
        fonte_registro=_opt_str(row["fonte_registro"]),
        status_validacao=_opt_str(row["status_validacao"]),
        validado_por=_opt_str(row["validado_por"]),
    )

    return ProvenanceResponse(
        **base.model_dump(),
        proveniencia_bloco2=prov,
        payload_bronze_json=payload_bronze,
    )
