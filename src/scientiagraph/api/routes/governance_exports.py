"""Rotas das Telas 9 e 10: Histórico de Decisões, Reversão em 1 Clique e Exportações Científicas."""

from __future__ import annotations

import io
import json
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from scientiagraph import __version__
from scientiagraph.api.deps import get_active_reviewer, get_db
from scientiagraph.api.schemas import DecisionHistoryItem, DecisionResponse, RevertRequest
from scientiagraph.config import load_config
from scientiagraph.db.connection import utc_now_iso
from scientiagraph.gold.abductive import build_abductive_markdown
from scientiagraph.gold.gephi_exporter import export_gold_products_from_db
from scientiagraph.silver.curation import revert_curation_decision
from scientiagraph.silver.openrefine_bridge import export_openrefine_tables
from scientiagraph.ui.docx_exporter import markdown_to_docx_bytes
from scientiagraph.gold.reproducibility import build_reproducibility_report_markdown
from scientiagraph.ui.pdf_exporter import markdown_to_pdf_bytes

router = APIRouter(tags=["governance-exports"])


def _summarize_state_list(raw_json: str | None) -> list[str]:
    if not raw_json:
        return []
    try:
        parsed = json.loads(raw_json)
    except Exception:
        return [str(raw_json)[:140]]
    if isinstance(parsed, dict):
        if "merged_institutions" in parsed and isinstance(parsed["merged_institutions"], list):
            return [str(m.get("nome_canonico") or m.get("ins_id")) for m in parsed["merged_institutions"]]
        if "merged_terms" in parsed and isinstance(parsed["merged_terms"], list):
            return [str(m.get("termo_normalizado") or m.get("termo_aut_id")) for m in parsed["merged_terms"]]
        return [f"{k}: {v}" for k, v in list(parsed.items())[:5]]
    if isinstance(parsed, list):
        return [str(x) for x in parsed[:8]]
    return [str(parsed)]


def _summarize_state_after(raw_json: str | None, fallback: str) -> str:
    if not raw_json:
        return fallback
    try:
        parsed = json.loads(raw_json)
    except Exception:
        return fallback
    if isinstance(parsed, dict):
        for k in ("new_canonical_name", "new_termo_norm", "nome_canonico", "decisao", "elegivel_flag"):
            if k in parsed and parsed[k] is not None:
                return str(parsed[k])
    return fallback


@router.get("/decisions", response_model=list[DecisionHistoryItem])
def list_decisions(
    limit: int = Query(default=100, ge=1, le=500),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> list[DecisionHistoryItem]:
    rows = conn.execute(
        """
        SELECT decisao_id, cand_id, entidade_tipo, entidade_id, acao,
               estado_anterior_json, estado_novo_json, justificativa,
               responsavel, origem, revertida, revertida_por_decisao_id, decidido_em
        FROM decisao_curadoria
        ORDER BY decidido_em DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()

    items: list[DecisionHistoryItem] = []
    for r in rows:
        acao = str(r["acao"])
        if acao.startswith("reversao_de_"):
            continue
        antes = _summarize_state_list(r["estado_anterior_json"])
        depois = _summarize_state_after(r["estado_novo_json"], r["entidade_id"])
        tela = (
            "Tela 11 · Estúdio em Lote"
            if "cluster" in acao or "batch" in acao or "split" in acao or "lote" in acao
            else f"Curadoria · {r['entidade_tipo']}"
        )
        items.append(
            DecisionHistoryItem(
                dec_id=r["decisao_id"],
                tela_origem=tela,
                acao=acao,
                entidade_tipo=r["entidade_tipo"],
                entidade_alvo=depois,
                revisor=r["responsavel"],
                utc=r["decidido_em"],
                justificativa=r["justificativa"],
                impacto_resumo=f"{len(antes)} item(ns) no estado anterior · origem={r['origem']}",
                antes=antes or [r["entidade_id"]],
                depois=depois,
                status="revertida" if r["revertida"] else "ativa",
                revertida_por_decisao_id=r["revertida_por_decisao_id"],
            )
        )
    return items


@router.post("/decisions/{dec_id}/revert", response_model=DecisionResponse)
def revert_decision(
    dec_id: str,
    payload: RevertRequest,
    conn: Any = Depends(get_db),
    active_reviewer: str = Depends(get_active_reviewer),
) -> DecisionResponse:
    reviewer = payload.reviewer.strip() or active_reviewer
    try:
        rev_id = revert_curation_decision(
            conn,
            dec_id,
            justificativa=payload.justification.strip(),
            responsavel=reviewer,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return DecisionResponse(
        dec_id=rev_id,
        status="revertida",
        revisor=reviewer,
        utc=utc_now_iso(),
        message=f"Decisão {dec_id} revertida integralmente (log {rev_id}).",
    )


@router.get("/exports/catalog")
def get_export_catalog(
    esquema_id: str = Query(default="bienal_2016_2025"),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> dict[str, Any]:
    cfg = load_config()
    counts = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM artigo) AS artigos,
            (SELECT COUNT(*) FROM ocorrencia_autoria) AS autorias,
            (SELECT COUNT(DISTINCT per_id) FROM artigo) AS periodicos_ativos,
            (SELECT COUNT(*) FROM decisao_curadoria WHERE revertida = 0) AS decisoes_ativas,
            (SELECT COUNT(*) FROM gold_movimentacao WHERE esquema_id = ?) AS gold_arestas,
            (SELECT COUNT(*) FROM gold_jaccard WHERE esquema_id = ?) AS gold_jaccard_rows
        """,
        (esquema_id, esquema_id),
    ).fetchone()
    schemes = [
        {"esquema_id": r["esquema_id"], "nome": r["nome"], "eh_padrao": bool(r["eh_padrao"])}
        for r in conn.execute("SELECT esquema_id, nome, eh_padrao FROM esquema_periodizacao ORDER BY eh_padrao DESC, esquema_id").fetchall()
    ]
    return {
        "esquema_id": esquema_id,
        "version": __version__,
        "config_hash": cfg.config_hash[:12],
        "utc": utc_now_iso(),
        "artigos": int(counts["artigos"] or 0),
        "autorias": int(counts["autorias"] or 0),
        "periodicos_ativos": int(counts["periodicos_ativos"] or 0),
        "decisoes_ativas": int(counts["decisoes_ativas"] or 0),
        "gold_ready": int(counts["gold_arestas"] or 0) > 0 or int(counts["gold_jaccard_rows"] or 0) > 0,
        "schemes": schemes,
    }


@router.get("/exports/{fmt}")
def export_artifact(
    fmt: str,
    esquema_id: str = Query(default="bienal_2016_2025"),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> Response:
    fmt_clean = fmt.strip().lower()
    if fmt_clean == "reproducibility-md":
        md = build_reproducibility_report_markdown(conn, esquema_id)
        return Response(
            content=md.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="relatorio_reprodutibilidade_{esquema_id}.md"'},
        )
    if fmt_clean == "reproducibility-pdf":
        md = build_reproducibility_report_markdown(conn, esquema_id)
        pdf_bytes = markdown_to_pdf_bytes(md, title=f"Relatório de Reprodutibilidade ({esquema_id})")
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="relatorio_reprodutibilidade_{esquema_id}.pdf"'},
        )
    if fmt_clean == "reproducibility-docx":
        md = build_reproducibility_report_markdown(conn, esquema_id)
        docx_bytes = markdown_to_docx_bytes(md, header_title=f"ScientiaGraph — Relatório de Reprodutibilidade ({esquema_id})")
        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="relatorio_reprodutibilidade_{esquema_id}.docx"'},
        )
    if fmt_clean == "abductive-md":
        md = build_abductive_markdown(conn)
        return Response(
            content=md.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="quadro_abdutivo.md"'},
        )
    if fmt_clean == "abductive-pdf":
        md = build_abductive_markdown(conn)
        pdf_bytes = markdown_to_pdf_bytes(md, title="Quadro de Interpretação Abdutiva")
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="quadro_abdutivo.pdf"'},
        )
    if fmt_clean == "abductive-docx":
        md = build_abductive_markdown(conn)
        docx_bytes = markdown_to_docx_bytes(md, header_title="ScientiaGraph — Quadro de Interpretação Abdutiva")
        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": 'attachment; filename="quadro_abdutivo.docx"'},
        )
    if fmt_clean == "manifest-json":
        cfg = load_config()
        decs = [
            dict(r)
            for r in conn.execute(
                "SELECT decisao_id, entidade_tipo, acao, responsavel, decidido_em FROM decisao_curadoria WHERE revertida = 0 ORDER BY decidido_em DESC LIMIT 500"
            ).fetchall()
        ]
        manifest = {
            "platform": "ScientiaGraph",
            "version": __version__,
            "esquema_id": esquema_id,
            "config_hash": cfg.config_hash,
            "generated_at_utc": utc_now_iso(),
            "active_decisions_count": len(decs),
            "active_decisions": decs,
        }
        return Response(
            content=json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="manifesto_scientiagraph_{esquema_id}.json"'},
        )
    if fmt_clean == "gold-gephi-zip":
        with tempfile.TemporaryDirectory() as td:
            out_root = Path(td)
            try:
                export_gold_products_from_db(conn, esquema_id, out_root)
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
            scheme_dir = out_root / esquema_id
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for fp in sorted(scheme_dir.rglob("*")):
                    if fp.is_file():
                        zf.write(fp, fp.relative_to(scheme_dir))
            return Response(
                content=buf.getvalue(),
                media_type="application/zip",
                headers={"Content-Disposition": f'attachment; filename="scientiagraph_gold_gephi_{esquema_id}.zip"'},
            )
    if fmt_clean == "openrefine-zip":
        with tempfile.TemporaryDirectory() as td:
            or_dir = Path(td)
            export_openrefine_tables(conn, or_dir)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for fp in sorted(or_dir.glob("*.csv")):
                    zf.write(fp, fp.name)
            return Response(
                content=buf.getvalue(),
                media_type="application/zip",
                headers={"Content-Disposition": 'attachment; filename="scientiagraph_openrefine_csvs.zip"'},
            )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=(
            f"Formato '{fmt}' não suportado. Use: reproducibility-md, reproducibility-pdf, reproducibility-docx, "
            "abductive-md, abductive-pdf, abductive-docx, manifest-json, gold-gephi-zip ou openrefine-zip."
        ),
    )
