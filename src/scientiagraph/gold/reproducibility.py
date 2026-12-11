"""Helpers puros de esquemas temporais customizados e relatório de reprodutibilidade (Camada Gold)."""

from __future__ import annotations

import json
from typing import Any

from scientiagraph import __version__
from scientiagraph.db.connection import utc_now_iso


def save_custom_periodization_scheme(
    conn: Any,
    esquema_id: str,
    nome: str,
    periods: list[dict[str, Any]],
    jaccard_range: tuple[int, int],
    descricao: str = "",
) -> str:
    """Valida e persiste um esquema de periodização configurável em `esquema_periodizacao` (§9)."""
    eid = esquema_id.strip().lower().replace(" ", "_")
    if len(eid) < 3:
        raise ValueError("O identificador do esquema deve ter ao menos 3 caracteres.")
    if len(periods) < 2:
        raise ValueError("Um esquema temporal deve conter pelo menos 2 períodos.")

    covered_years: set[int] = set()
    normalized_periods: list[dict[str, Any]] = []
    for p in periods:
        sy = int(p["start_year"])
        ey = int(p["end_year"])
        if sy > ey:
            raise ValueError(f"Período inválido ({p['code']}): start_year ({sy}) > end_year ({ey}).")
        yr_set = set(range(sy, ey + 1))
        overlap = covered_years & yr_set
        if overlap:
            raise ValueError(f"Sobreposição de anos detectada no esquema: {sorted(overlap)}.")
        covered_years |= yr_set
        normalized_periods.append(
            {
                "code": str(p["code"]).strip(),
                "label": str(p.get("label") or f"{sy}–{ey}").strip(),
                "start_year": sy,
                "end_year": ey,
            }
        )

    js, je = int(jaccard_range[0]), int(jaccard_range[1])
    if js > je:
        raise ValueError(f"Intervalo Jaccard inválido: {js} > {je}.")

    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO esquema_periodizacao (
            esquema_id, nome, descricao, source_reference, eh_padrao,
            periodos_json, jaccard_range_json, created_at
        ) VALUES (?, ?, ?, 'ui_custom', 0, ?, ?, ?)
        ON CONFLICT(esquema_id) DO UPDATE SET
            nome = excluded.nome,
            descricao = excluded.descricao,
            periodos_json = excluded.periodos_json,
            jaccard_range_json = excluded.jaccard_range_json
        """,
        (
            eid,
            nome.strip() or eid,
            descricao.strip() or None,
            json.dumps(normalized_periods, ensure_ascii=False),
            json.dumps([js, je]),
            now,
        ),
    )
    conn.commit()
    return eid


def build_reproducibility_report_markdown(conn: Any, esquema_id: str) -> str:
    """Gera relatório consolidado de reprodutibilidade (versão, hashes, contagens, decisões e esquemas)."""
    counts = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM bronze_arquivo) AS bronze_arquivos,
            (SELECT COUNT(*) FROM bronze_registro_bruto) AS bronze_linhas,
            (SELECT COUNT(*) FROM artigo) AS artigos,
            (SELECT COUNT(*) FROM ocorrencia_autoria) AS autorias,
            (SELECT COUNT(*) FROM autor WHERE ativo = 1) AS autores_ativos,
            (SELECT COUNT(*) FROM autor WHERE ativo = 1 AND desambiguacao_metodo = 'orcid') AS autores_orcid,
            (SELECT COUNT(*) FROM instituicao WHERE ativo = 1) AS instituicoes_ativas,
            (SELECT COUNT(*) FROM palavra_chave) AS palavras_chave,
            (SELECT COUNT(*) FROM decisao_curadoria) AS decisoes_curadoria,
            (SELECT COUNT(*) FROM historico_openrefine) AS historicos_openrefine,
            (SELECT COUNT(*) FROM cache_semantico_llm) AS cache_llm,
            (SELECT COUNT(*) FROM gold_presenca WHERE esquema_id = ?) AS gold_presenca,
            (SELECT COUNT(*) FROM gold_movimentacao WHERE esquema_id = ?) AS gold_movimentacoes,
            (SELECT COUNT(*) FROM gold_jaccard WHERE esquema_id = ?) AS gold_jaccard
        """,
        (esquema_id, esquema_id, esquema_id),
    ).fetchone()

    divs = conn.execute(
        "SELECT codigo, titulo, status, decisao_pesquisador, decidido_por, decidido_em FROM divergencia_metodologica ORDER BY codigo"
    ).fetchall()
    runs = conn.execute(
        "SELECT run_id, stage, status, started_at, config_hash, notes FROM execucao_pipeline ORDER BY started_at DESC LIMIT 15"
    ).fetchall()

    lines = [
        "# Relatório de Reprodutibilidade — ScientiaGraph (PBL 3 / PPGCI-UFES)",
        "",
        f"- **Gerado em (UTC):** `{utc_now_iso()}`",
        f"- **Versão do código:** `{__version__}`",
        f"- **Esquema temporal de referência:** `{esquema_id}`",
        "",
        "## 1. Inventário de Camadas (Bronze / Silver / Gold)",
        f"- Arquivos Bronze inventariados (SHA-256): **{counts['bronze_arquivos']}**",
        f"- Linhas brutas preservadas (Bronze): **{counts['bronze_linhas']}**",
        f"- Artigos (Silver): **{counts['artigos']}**",
        f"- Ocorrências de autoria (Silver): **{counts['autorias']}**",
        f"- Autores ativos (total / ORCID-confirmados): **{counts['autores_ativos']}** / **{counts['autores_orcid']}**",
        f"- Instituições ativas: **{counts['instituicoes_ativas']}**",
        f"- Palavras-chave (Silver): **{counts['palavras_chave']}**",
        f"- Decisões de curadoria reversíveis registradas: **{counts['decisoes_curadoria']}**",
        f"- Históricos JSON do OpenRefine versionados: **{counts['historicos_openrefine']}**",
        f"- Entradas no cache semântico Ollama: **{counts['cache_llm']}**",
        f"- Camada Gold (`{esquema_id}`): **{counts['gold_presenca']}** presenças | **{counts['gold_movimentacoes']}** movimentações | **{counts['gold_jaccard']}** células Jaccard",
        "",
        "## 2. Divergências Metodológicas e Decisões do Pesquisador",
    ]
    for d in divs:
        lines.append(
            f"- **{d['codigo']}** (`{d['status']}`): {d['titulo']} — Decisão: *{d['decisao_pesquisador'] or 'Pendente'}* "
            f"({d['decidido_por'] or '—'} / {d['decidido_em'] or '—'})"
        )
    lines.extend(["", "## 3. Últimas Execuções de Pipeline Registradas"])
    for r in runs:
        lines.append(
            f"- `{r['run_id']}` | `{r['stage']}` | `{r['status']}` | config_hash=`{r['config_hash']}` | {r['started_at']} | {r['notes'] or ''}"
        )
    lines.append("")
    return "\n".join(lines)
