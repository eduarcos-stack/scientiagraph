"""Rotas da Tela 2: Inventário Bronze (SHA-256), Execuções, Divergências e Auditoria ao Vivo OJS/OAI-PMH."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from scientiagraph.api.deps import get_active_reviewer, get_db
from scientiagraph.bronze.portal_auditor import (
    compare_portal_issues_with_db,
    derive_oai_identify_url,
    derive_ojs_archive_url,
    derive_ojs_current_url,
    fetch_oai_pmh_audit_sample,
    fetch_ojs_archive_issues,
)

router = APIRouter(prefix="/bronze", tags=["bronze-ojs"])


def _opt_str(v: Any) -> Optional[str]:
    if v is None:
        return None
    s = str(v).strip()
    return s if s else None


class BronzeFileItem(BaseModel):
    arquivo_id: str
    nome_arquivo: str
    caminho_relativo: str
    extensao: str
    tamanho_bytes: int
    sha256: str
    papel_detectado: str
    periodico_inferido: Optional[str] = None
    eh_duplicata_conteudo: bool
    ingested_at: str


class PipelineRunItem(BaseModel):
    run_id: str
    stage: str
    status: str
    started_at: str
    finished_at: Optional[str] = None
    config_hash: str
    code_version: str
    notes: Optional[str] = None


class MethodologicalDivergenceItem(BaseModel):
    div_id: str
    codigo: str
    categoria: str
    titulo: str
    descricao: str
    fontes_conflitantes: str
    status: str
    decisao_pesquisador: Optional[str] = None
    decidido_por: Optional[str] = None
    decidido_em: Optional[str] = None


class JournalPortalItem(BaseModel):
    per_id: str
    sigla: str
    titulo: str
    url_portal: Optional[str] = None
    url_acervo_ojs: Optional[str] = None
    url_edicao_atual: Optional[str] = None
    endpoint_oai: Optional[str] = None
    url_oai_identify: Optional[str] = None
    fasciculos_banco: int
    artigos_banco: int


class BronzeOverviewResponse(BaseModel):
    total_files: int
    unique_sha256: int
    duplicate_files: int
    total_raw_rows: int
    files: list[BronzeFileItem]
    runs: list[PipelineRunItem]
    divergences: list[MethodologicalDivergenceItem]
    portals: list[JournalPortalItem]


class OjsAuditRequest(BaseModel):
    per_id: str
    max_pages: int = Field(default=10, ge=1, le=10)
    min_year: int = Field(default=2015, ge=1990, le=2035)
    max_year: int = Field(default=2025, ge=1990, le=2035)
    check_oai: bool = False


class OjsAuditResponse(BaseModel):
    per_id: str
    sigla: str
    titulo: str
    archive_url: Optional[str] = None
    pages_fetched: int
    portal_issues_total: int
    errors: list[str]
    comparison: dict[str, Any]
    oai_sample: Optional[dict[str, Any]] = None
    read_only: bool = True


@router.get("/overview", response_model=BronzeOverviewResponse)
def get_bronze_overview(
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> BronzeOverviewResponse:
    stats = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM bronze_arquivo) AS total_files,
            (SELECT COUNT(DISTINCT sha256) FROM bronze_arquivo) AS unique_sha,
            (SELECT COUNT(*) FROM bronze_arquivo WHERE eh_duplicata_conteudo = 1) AS dup_files,
            (SELECT COUNT(*) FROM bronze_registro_bruto) AS total_raw
        """
    ).fetchone()

    file_rows = conn.execute(
        """
        SELECT arquivo_id, nome_arquivo, caminho_relativo, extensao, tamanho_bytes,
               sha256, papel_detectado, periodico_inferido, eh_duplicata_conteudo, ingested_at
        FROM bronze_arquivo
        ORDER BY ingested_at DESC, nome_arquivo
        LIMIT 250
        """
    ).fetchall()

    run_rows = conn.execute(
        """
        SELECT run_id, stage, status, started_at, finished_at, config_hash, code_version, notes
        FROM execucao_pipeline
        ORDER BY started_at DESC
        LIMIT 30
        """
    ).fetchall()

    div_rows = conn.execute(
        """
        SELECT div_id, codigo, categoria, titulo, descricao, fontes_conflitantes,
               status, decisao_pesquisador, decidido_por, decidido_em
        FROM divergencia_metodologica
        ORDER BY codigo
        """
    ).fetchall()

    portal_rows = conn.execute(
        """
        SELECT p.per_id, p.sigla, p.titulo, p.url_portal, p.endpoint_oai,
               (SELECT COUNT(*) FROM fasciculo f WHERE f.per_id = p.per_id) AS fasciculos_banco,
               (SELECT COUNT(*) FROM artigo a WHERE a.per_id = p.per_id) AS artigos_banco
        FROM periodico p
        WHERE p.in_corpus_17 = 1
        ORDER BY p.per_id
        """
    ).fetchall()

    return BronzeOverviewResponse(
        total_files=int(stats["total_files"] or 0),
        unique_sha256=int(stats["unique_sha"] or 0),
        duplicate_files=int(stats["dup_files"] or 0),
        total_raw_rows=int(stats["total_raw"] or 0),
        files=[
            BronzeFileItem(
                arquivo_id=r["arquivo_id"],
                nome_arquivo=r["nome_arquivo"],
                caminho_relativo=r["caminho_relativo"],
                extensao=r["extensao"],
                tamanho_bytes=int(r["tamanho_bytes"] or 0),
                sha256=r["sha256"],
                papel_detectado=r["papel_detectado"],
                periodico_inferido=_opt_str(r["periodico_inferido"]),
                eh_duplicata_conteudo=bool(r["eh_duplicata_conteudo"]),
                ingested_at=r["ingested_at"],
            )
            for r in file_rows
        ],
        runs=[
            PipelineRunItem(
                run_id=r["run_id"],
                stage=r["stage"],
                status=r["status"],
                started_at=r["started_at"],
                finished_at=_opt_str(r["finished_at"]),
                config_hash=str(r["config_hash"])[:12],
                code_version=r["code_version"],
                notes=_opt_str(r["notes"]),
            )
            for r in run_rows
        ],
        divergences=[
            MethodologicalDivergenceItem(
                div_id=r["div_id"],
                codigo=r["codigo"],
                categoria=r["categoria"],
                titulo=r["titulo"],
                descricao=r["descricao"],
                fontes_conflitantes=r["fontes_conflitantes"],
                status=r["status"],
                decisao_pesquisador=_opt_str(r["decisao_pesquisador"]),
                decidido_por=_opt_str(r["decidido_por"]),
                decidido_em=_opt_str(r["decidido_em"]),
            )
            for r in div_rows
        ],
        portals=[
            JournalPortalItem(
                per_id=r["per_id"],
                sigla=str(r["sigla"]).upper(),
                titulo=r["titulo"],
                url_portal=_opt_str(r["url_portal"]),
                url_acervo_ojs=derive_ojs_archive_url(_opt_str(r["url_portal"])),
                url_edicao_atual=derive_ojs_current_url(_opt_str(r["url_portal"])),
                endpoint_oai=_opt_str(r["endpoint_oai"]),
                url_oai_identify=derive_oai_identify_url(_opt_str(r["endpoint_oai"])),
                fasciculos_banco=int(r["fasciculos_banco"] or 0),
                artigos_banco=int(r["artigos_banco"] or 0),
            )
            for r in portal_rows
        ],
    )


@router.post("/ojs-audit", response_model=OjsAuditResponse)
def run_live_ojs_audit(
    payload: OjsAuditRequest,
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> OjsAuditResponse:
    """Confronta ao vivo o `/issue/archive` (e opcionalmente OAI-PMH) do periódico contra a Camada Bronze/Silver."""
    per = conn.execute(
        "SELECT per_id, sigla, titulo, url_portal, endpoint_oai FROM periodico WHERE per_id = ? OR lower(sigla) = lower(?)",
        (payload.per_id, payload.per_id),
    ).fetchone()
    if not per:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Periódico '{payload.per_id}' não encontrado.",
        )

    archive_url = derive_ojs_archive_url(_opt_str(per["url_portal"]))
    if not archive_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Periódico '{per['sigla']}' não possui URL de portal OJS configurada.",
        )

    fetched = fetch_ojs_archive_issues(archive_url, max_pages=payload.max_pages)
    comparison = compare_portal_issues_with_db(
        conn,
        per["per_id"],
        fetched.get("issues", []),
        min_year=payload.min_year,
        max_year=payload.max_year,
    )
    oai_sample = None
    if payload.check_oai and _opt_str(per["endpoint_oai"]):
        oai_sample = fetch_oai_pmh_audit_sample(_opt_str(per["endpoint_oai"]) or "")

    return OjsAuditResponse(
        per_id=per["per_id"],
        sigla=str(per["sigla"]).upper(),
        titulo=per["titulo"],
        archive_url=archive_url,
        pages_fetched=int(fetched.get("pages_fetched", 0)),
        portal_issues_total=len(fetched.get("issues", [])),
        errors=list(fetched.get("errors", [])),
        comparison=comparison,
        oai_sample=oai_sample,
        read_only=True,
    )
