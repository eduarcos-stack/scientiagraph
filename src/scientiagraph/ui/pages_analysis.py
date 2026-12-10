"""Telas 7 a 10 da interface Streamlit do ScientiaGraph (§12):
7. Configuração da análise temporal
8. Visualizações de redes e matrizes (+ análises complementares e interpretação abdutiva)
9. Histórico de decisões (e reversão auditável)
10. Exportação de dados, figuras 300 DPI, pacotes Gephi e relatórios de reprodutibilidade
"""

from __future__ import annotations

import io
import json
import sqlite3
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from scientiagraph import __version__
from scientiagraph.cli import run_sprint3_gold_pipeline, run_sprint5_analytics_pipeline
from scientiagraph.db.connection import utc_now_iso
from scientiagraph.gold.abductive import (
    AbductiveHypothesisInput,
    EmpiricalEvidenceItem,
    build_abductive_markdown,
    export_abductive_markdown,
    list_abductive_hypotheses,
    save_abductive_hypothesis,
)
from scientiagraph.gold.gephi_exporter import export_gold_products_from_db
from scientiagraph.gold.presence import load_periodization_scheme
from scientiagraph.silver.curation import (
    export_sprint1_human_review_package,
    revert_curation_decision,
)
from scientiagraph.silver.openrefine_bridge import export_openrefine_tables
from scientiagraph.ui.pdf_exporter import (
    export_all_project_reports_to_pdf,
    markdown_to_pdf_bytes,
)
from scientiagraph.ui.visualizations import (
    export_matplotlib_4_networks_panel,
    export_matplotlib_jaccard_heatmap,
    make_plotly_jaccard_heatmap,
    make_plotly_movement_network,
)


# ---------------------------------------------------------------------------
# Helpers testáveis (Tela 7 e Tela 10)
# ---------------------------------------------------------------------------


def save_custom_periodization_scheme(
    conn: sqlite3.Connection,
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


def build_reproducibility_report_markdown(conn: sqlite3.Connection, esquema_id: str) -> str:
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


def _list_schemes(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT esquema_id, nome, descricao, eh_padrao, periodos_json, jaccard_range_json FROM esquema_periodizacao ORDER BY eh_padrao DESC, esquema_id"
    ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Tela 7 — Configuração da análise temporal
# ---------------------------------------------------------------------------


def render_temporal_config(conn: sqlite3.Connection, db_path: Path) -> None:
    st.header("7. Configuração da Análise Temporal e Execução Gold")
    st.caption(
        "A periodização é integralmente configurável (§9): os registros de 2015–2025 permanecem preservados na Silver "
        "enquanto os produtos Gold podem ser recalculados sob qualquer esquema temporal ou recorte de sensibilidade."
    )

    schemes = _list_schemes(conn)
    if schemes:
        df_s = pd.DataFrame(
            [
                {
                    "esquema_id": s["esquema_id"],
                    "nome": s["nome"],
                    "padrao": "Sim" if s["eh_padrao"] else "Não",
                    "periodos": ", ".join(
                        f"{p['code']} ({p['start_year']}–{p['end_year']})" for p in json.loads(s["periodos_json"])
                    ),
                    "jaccard_range": f"{json.loads(s['jaccard_range_json'])[0]}–{json.loads(s['jaccard_range_json'])[1]}",
                }
                for s in schemes
            ]
        )
        st.subheader("Esquemas de Periodização Cadastrados")
        st.dataframe(df_s, width="stretch", hide_index=True)

    col_run, col_new = st.columns(2)
    with col_run:
        st.subheader("Executar Camada Gold (Sprint 3) e Análises (Sprint 5)")
        s_ids = [s["esquema_id"] for s in schemes] or ["bienal_2016_2025"]
        sel_scheme = st.selectbox("Esquema de periodização", s_ids, key="cfg_sel_scheme")
        only_orcid = st.checkbox("Sensibilidade: apenas autores confirmados por ORCID", value=False)
        only_strict_6 = st.checkbox("Sensibilidade: apenas 6 periódicos do critério estrito Qualis", value=False)

        if st.button("Construir / Recalcular Camada Gold + Gephi", type="primary"):
            with st.spinner(f"Recalculando presença, redes direcionadas, Jaccard e Gephi para '{sel_scheme}'..."):
                res_g = run_sprint3_gold_pipeline(
                    db_path=db_path,
                    gold_dir=Path("data/gold"),
                    report_dir=Path("data/reports"),
                    esquema_id=sel_scheme,
                    only_orcid_confirmed=only_orcid,
                    only_strict_6=only_strict_6,
                )
            st.success(f"Camada Gold atualizada (`{res_g['run_id']}`).")
            st.json(
                {
                    "presence": res_g["presence"],
                    "movements": res_g["movements"]["transitions_summary"],
                    "jaccard_ativos": res_g["jaccard"]["periodicos_com_dados"],
                }
            )

        st.divider()
        n_perm = st.number_input("Permutações do modelo nulo (PCG64)", min_value=20, max_value=2000, value=200, step=20)
        seed_val = st.number_input("Semente PRNG (reprodutibilidade)", min_value=0, max_value=999999, value=42)
        frac_co = st.checkbox("Coautoria com peso fracionado (1/(k-1))", value=False)
        inc_disc = st.checkbox("Incluir vínculos discentes na endogenia e rede institucional", value=True)
        if st.button("Executar Análises Complementares + Modelo Nulo (Sprint 5)"):
            with st.spinner("Calculando trajetórias, endogenia, coautoria, sensibilidade e modelo nulo..."):
                res_s5 = run_sprint5_analytics_pipeline(
                    db_path=db_path,
                    report_dir=Path("data/reports"),
                    esquema_id=sel_scheme,
                    n_permutations=int(n_perm),
                    seed=int(seed_val),
                    fractional_coauthorship=frac_co,
                    include_student_ties=inc_disc,
                )
            st.success(f"Sprint 5 concluído (`{res_s5['run_id']}`). Relatório salvo em `data/reports/sprint5_analytics_{sel_scheme}.json`.")

    with col_new:
        st.subheader("Criar Esquema Temporal Personalizado")
        with st.form("form_custom_scheme"):
            new_id = st.text_input("ID do esquema (ex.: trienal_2017_2025)", value="")
            new_name = st.text_input("Nome descritivo", value="")
            new_desc = st.text_input("Descrição metodológica", value="")
            periods_raw = st.text_area(
                "Períodos (um por linha no formato: CODIGO,ANO_INICIO,ANO_FIM)",
                value="T1,2017,2019\nT2,2020,2022\nT3,2023,2025",
                height=110,
            )
            c_j1, c_j2 = st.columns(2)
            j_start = c_j1.number_input("Jaccard — Ano início", min_value=2010, max_value=2030, value=2017)
            j_end = c_j2.number_input("Jaccard — Ano fim", min_value=2010, max_value=2030, value=2025)

            if st.form_submit_button("Salvar esquema personalizado"):
                try:
                    parsed_p = []
                    for ln in periods_raw.splitlines():
                        ln = ln.strip()
                        if not ln:
                            continue
                        parts = [x.strip() for x in ln.split(",")]
                        if len(parts) != 3:
                            raise ValueError(f"Linha inválida: '{ln}'. Use CODIGO,ANO_INICIO,ANO_FIM.")
                        parsed_p.append(
                            {
                                "code": parts[0],
                                "label": f"{parts[1]}–{parts[2]}",
                                "start_year": int(parts[1]),
                                "end_year": int(parts[2]),
                            }
                        )
                    saved_id = save_custom_periodization_scheme(
                        conn, new_id, new_name, parsed_p, (int(j_start), int(j_end)), descricao=new_desc
                    )
                    st.success(f"Esquema `{saved_id}` salvo em `esquema_periodizacao`!")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))


# ---------------------------------------------------------------------------
# Tela 8 — Visualizações de redes e matrizes (+ complementares + abdutivo)
# ---------------------------------------------------------------------------


def _load_sprint5_analytics(conn: Any, esquema_id: str) -> tuple[dict[str, Any] | None, str]:
    """Carrega relatório Sprint 5 priorizando disco local e fazendo fallback para `execucao_pipeline.summary_json` no banco."""
    report_json = Path("data/reports") / f"sprint5_analytics_{esquema_id}.json"
    if report_json.exists():
        try:
            data = json.loads(report_json.read_text(encoding="utf-8"))
            if "trajetorias_e_indicadores" in data:
                return data, f"`{report_json}`"
        except Exception:
            pass

    row = conn.execute(
        """
        SELECT run_id, summary_json
        FROM execucao_pipeline
        WHERE notes = ? AND status = 'completed' AND summary_json IS NOT NULL
        ORDER BY started_at DESC
        LIMIT 1
        """,
        (f"analytics_s5:{esquema_id}",),
    ).fetchone()
    if row and row["summary_json"]:
        try:
            data = json.loads(row["summary_json"])
            if "trajetorias_e_indicadores" in data:
                return data, f"banco de dados (`execucao_pipeline` · `{row['run_id']}`)"
        except Exception:
            pass
    return None, ""


def render_networks_and_matrices(conn: sqlite3.Connection, db_target: Path | str | None = None) -> None:
    st.header("8. Visualizações de Redes, Matrizes e Interpretação Abdutiva")

    schemes = _list_schemes(conn)
    s_ids = [s["esquema_id"] for s in schemes] or ["bienal_2016_2025"]
    sel_scheme = st.selectbox("Esquema temporal ativo", s_ids, key="viz_scheme")

    scheme = load_periodization_scheme(conn, sel_scheme)
    p_codes = [p.code for p in scheme.periods]
    transitions = [f"{p_codes[i]}_{p_codes[i + 1]}" for i in range(len(p_codes) - 1)]

    tab_mov, tab_jac, tab_comp, tab_abd = st.tabs(
        [
            "4 Redes de Movimentação",
            "Matriz de Jaccard 17×17",
            "Análises Complementares, Sensibilidade & Modelo Nulo",
            "Interpretação Abdutiva (Etapa 13)",
        ]
    )

    with tab_mov:
        has_mov = conn.execute(
            "SELECT COUNT(*) FROM gold_movimentacao WHERE esquema_id = ?", (sel_scheme,)
        ).fetchone()[0]
        if has_mov == 0:
            st.warning(f"Nenhuma movimentação encontrada para `{sel_scheme}`. Execute a Camada Gold na Tela 7.")
        else:
            c1, c2 = st.columns([2, 1])
            sel_tr = c1.selectbox("Transição direcionada", transitions)
            min_w = c2.slider("Peso mínimo de aresta (autores distintos)", 1, 30, 3)

            fig_net = make_plotly_movement_network(conn, sel_scheme, sel_tr, min_edge_weight=min_w)
            st.plotly_chart(fig_net, width="stretch")

            po, pd_c = sel_tr.split("_", 1)
            edge_rows = conn.execute(
                """
                SELECT po.sigla AS origem, pd.sigla AS destino,
                       COUNT(*) AS autores_distintos, SUM(m.eh_circulacao_nova) AS circulacao_nova
                FROM gold_movimentacao m
                JOIN periodico po ON po.per_id = m.per_origem_id
                JOIN periodico pd ON pd.per_id = m.per_destino_id
                WHERE m.esquema_id = ? AND m.periodo_origem = ? AND m.periodo_destino = ?
                GROUP BY m.per_origem_id, m.per_destino_id, po.sigla, pd.sigla
                ORDER BY autores_distintos DESC
                LIMIT 30
                """,
                (sel_scheme, po, pd_c),
            ).fetchall()
            st.subheader(f"Top fluxos direcionados em {po} → {pd_c}")
            st.dataframe(pd.DataFrame([dict(r) for r in edge_rows]), width="stretch", hide_index=True)

    with tab_jac:
        has_jac = conn.execute(
            "SELECT COUNT(*) FROM gold_jaccard WHERE esquema_id = ?", (sel_scheme,)
        ).fetchone()[0]
        if has_jac == 0:
            st.warning(f"Matriz de Jaccard não construída para `{sel_scheme}`. Execute a Camada Gold na Tela 7.")
        else:
            fig_jac = make_plotly_jaccard_heatmap(conn, sel_scheme)
            st.plotly_chart(fig_jac, width="stretch")

            j_rows = conn.execute(
                """
                SELECT pa.sigla AS periodico_a, pb.sigla AS periodico_b,
                       j.n_a, j.n_b, j.intersecao, j.uniao,
                       ROUND(CAST(j.jaccard * 100.0 AS NUMERIC), 2) AS jaccard_pct,
                       ROUND(CAST(COALESCE(j.coeficiente_sobreposicao, 0) * 100.0 AS NUMERIC), 2) AS sobreposicao_pct
                FROM gold_jaccard j
                JOIN periodico pa ON pa.per_id = j.per_a_id
                JOIN periodico pb ON pb.per_id = j.per_b_id
                WHERE j.esquema_id = ? AND j.per_a_id < j.per_b_id AND j.n_a > 0 AND j.n_b > 0
                ORDER BY j.jaccard DESC
                LIMIT 50
                """,
                (sel_scheme,),
            ).fetchall()
            st.subheader("Top pares de periódicos por similaridade de Jaccard (preservando interseção, união, N_A e N_B)")
            st.dataframe(pd.DataFrame([dict(r) for r in j_rows]), width="stretch", hide_index=True)

    with tab_comp:
        data_s5, src_label = _load_sprint5_analytics(conn, sel_scheme)
        if data_s5 is None:
            st.info(
                f"As Análises Complementares + Modelo Nulo (Sprint 5) para `{sel_scheme}` ainda não estão em cache "
                "nesta sessão/banco. Clique abaixo para calcular diretamente do banco (ou ajuste parâmetros na Tela 7)."
            )
            if db_target is not None and st.button(
                f"Calcular Análises Complementares + Modelo Nulo agora (`{sel_scheme}`)",
                type="primary",
                key="btn_calc_s5_tab8",
            ):
                with st.spinner("Calculando trajetórias, endogenia, coautoria, sensibilidade e modelo nulo (200 permutações)..."):
                    run_sprint5_analytics_pipeline(
                        db_path=db_target,
                        report_dir=Path("data/reports"),
                        esquema_id=sel_scheme,
                        n_permutations=200,
                        seed=42,
                    )
                st.success("Análises complementares calculadas e salvas no banco!")
                st.rerun()
        else:
            st.caption(f"Carregado de {src_label} (run_id: `{data_s5.get('run_id')}`)")

            # Trajetórias por transição
            tr_df = pd.DataFrame(data_s5["trajetorias_e_indicadores"]["trajetorias_por_transicao"])
            col_a, col_b = st.columns(2)
            with col_a:
                st.subheader("Trajetórias Autorais por Transição")
                st.dataframe(tr_df, width="stretch", hide_index=True)
            with col_b:
                st.subheader("Modelo Nulo por Permutação (Observado vs Esperado)")
                null_df = pd.DataFrame(data_s5["modelo_nulo_permutacao"]["por_transicao"])
                st.dataframe(null_df, width="stretch", hide_index=True)

            # Endogenia editorial
            st.subheader("Endogenia Editorial (denominador = ocorrências com afiliação observada)")
            end_df = pd.DataFrame(data_s5["endogenia_editorial"]["por_periodico"])
            st.dataframe(end_df, width="stretch", hide_index=True)

            # Sensibilidade e Coautoria
            c_s1, c_s2 = st.columns(2)
            with c_s1:
                st.subheader("Análise de Sensibilidade (4 cenários)")
                sens_rows = [
                    {"cenario": k, **{kk: vv for kk, vv in v.items() if kk != "movimentacoes_por_transicao"}}
                    for k, v in data_s5["analise_sensibilidade"]["cenarios"].items()
                ]
                st.dataframe(pd.DataFrame(sens_rows), width="stretch", hide_index=True)
            with c_s2:
                st.subheader("Coautoria × Circulação (Objetivo Específico 5)")
                co = data_s5["rede_coautoria"]
                st.metric("Spearman ρ (grau × nº periódicos)", co["correlacao_spearman_grau_vs_periodicos"]["rho"])
                st.metric("Spearman ρ (força × nº periódicos)", co["correlacao_spearman_forca_vs_periodicos"]["rho"])
                st.dataframe(pd.DataFrame(co["top_10_autores_centrais"]), width="stretch", hide_index=True)

            # Top fluxos excedentes do modelo nulo
            st.subheader("Top Fluxos Direcionados vs Modelo Nulo (z-score)")
            top_fl = pd.DataFrame(data_s5["modelo_nulo_permutacao"]["top_15_fluxos_direcionados"])
            if not top_fl.empty:
                top_fl["fluxo"] = top_fl["origem"].str.upper() + " → " + top_fl["destino"].str.upper()
                fig_z = px.bar(
                    top_fl,
                    x="fluxo",
                    y="z_score",
                    color="razao_obs_nulo",
                    title="Excesso de Circulação sobre o Modelo Nulo (z-score)",
                )
                st.plotly_chart(fig_z, width="stretch")

    with tab_abd:
        st.subheader("Quadro de Interpretação Abdutiva (Evidências ≠ Hipóteses ≠ Concorrentes ≠ Testes)")
        hips = list_abductive_hypotheses(conn)
        for h in hips:
            with st.expander(f"{h['hip_id']} — {h['titulo']} [{h['status']}]", expanded=False):
                st.markdown("**1. Evidências empíricas observadas**")
                for ev in h["evidencias_empiricas"]:
                    st.markdown(
                        f"- `{ev['fonte']}` — **{ev['indicador']}**: {ev['valor']}"
                        + (f" *(Ressalva: {ev['ressalva']})*" if ev.get("ressalva") else "")
                    )
                st.markdown("**2. Hipótese explicativa principal**")
                st.write(h["hipotese_explicativa"])
                st.markdown("**3. Hipóteses concorrentes**")
                for hc in h["hipoteses_concorrentes"]:
                    st.markdown(f"- {hc}")
                st.markdown("**4. Testes complementares necessários**")
                for tc in h["testes_complementares"]:
                    st.markdown(f"- {tc}")

        with st.form("form_new_hip"):
            st.subheader("Registrar Nova Hipótese Abdutiva")
            h_tit = st.text_input("Título da hipótese")
            h_ev_f = st.text_input("Evidência — Fonte (ex.: Gold / Modelo Nulo)")
            h_ev_i = st.text_input("Evidência — Indicador")
            h_ev_v = st.text_input("Evidência — Valor observado")
            h_exp = st.text_area("Hipótese explicativa principal")
            h_conc = st.text_area("Hipóteses concorrentes (uma por linha)")
            h_test = st.text_area("Testes complementares necessários (um por linha)")
            h_st = st.selectbox("Status", ["em_avaliacao", "corroborada", "refutada", "inconclusiva"])
            h_aut = st.text_input("Autor", value=st.session_state.get("sg_reviewer", "pesquisador"))
            if st.form_submit_button("Salvar hipótese abdutiva", type="primary"):
                try:
                    item = AbductiveHypothesisInput(
                        titulo=h_tit.strip(),
                        evidencias_empiricas=[
                            EmpiricalEvidenceItem(
                                fonte=h_ev_f.strip() or "Gold",
                                indicador=h_ev_i.strip() or "Indicador",
                                valor=h_ev_v.strip() or "Observado",
                            )
                        ],
                        hipotese_explicativa=h_exp.strip(),
                        hipoteses_concorrentes=[ln.strip() for ln in h_conc.splitlines() if ln.strip()],
                        testes_complementares=[ln.strip() for ln in h_test.splitlines() if ln.strip()],
                        status=h_st,
                        autor=h_aut.strip() or "pesquisador",
                    )
                    hid = save_abductive_hypothesis(conn, item)
                    st.success(f"Hipótese `{hid}` registrada!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Validação falhou: {exc}")


# ---------------------------------------------------------------------------
# Tela 9 — Histórico de decisões e reversão
# ---------------------------------------------------------------------------


def render_decision_history(conn: sqlite3.Connection) -> None:
    st.header("9. Histórico de Decisões e Reversão Auditável")
    st.caption(
        "Princípios 5 e 9 (§3): toda decisão de curadoria, importação OpenRefine, divergência metodológica e "
        "consulta semântica é registrada com trilha de auditoria e reversibilidade integral."
    )

    tab_cur, tab_or, tab_div, tab_llm = st.tabs(
        ["Decisões de Curadoria", "Histórico OpenRefine", "Divergências Metodológicas", "Cache Semântico LLM"]
    )

    with tab_cur:
        decs = conn.execute(
            """
            SELECT decisao_id, cand_id, entidade_tipo, entidade_id, acao, justificativa,
                   responsavel, origem, revertida, revertida_por_decisao_id, decidido_em
            FROM decisao_curadoria
            ORDER BY decidido_em DESC
            LIMIT 300
            """
        ).fetchall()
        st.dataframe(pd.DataFrame([dict(r) for r in decs]), width="stretch", hide_index=True)

        reversible = [r for r in decs if r["revertida"] == 0 and not str(r["acao"]).startswith("reversao_de_")]
        if reversible:
            st.subheader("Reverter Decisão de Curadoria (Princípio 9)")
            with st.form("form_revert"):
                sel_dec = st.selectbox(
                    "Decisão a reverter",
                    [r["decisao_id"] for r in reversible],
                    format_func=lambda did: next(
                        f"{r['decisao_id']} | {r['entidade_tipo']} | {r['acao']} ({r['responsavel']})"
                        for r in reversible
                        if r["decisao_id"] == did
                    ),
                )
                just_r = st.text_input("Justificativa da reversão", value="")
                resp_r = st.text_input("Responsável pela reversão", value=st.session_state.get("sg_reviewer", "pesquisador"))
                if st.form_submit_button("Reverter decisão selecionada"):
                    if not just_r.strip():
                        st.error("Informe uma justificativa para a reversão.")
                    else:
                        rev_id = revert_curation_decision(conn, sel_dec, just_r.strip(), resp_r.strip() or "pesquisador")
                        st.success(f"Decisão `{sel_dec}` revertida com sucesso (log `{rev_id}`).")
                        st.rerun()

    with tab_or:
        or_rows = conn.execute(
            "SELECT or_id, projeto_nome, alvo_entidade, substr(operacoes_sha256, 1, 16) || '…' AS sha256, responsavel, importado_em, notas FROM historico_openrefine ORDER BY importado_em DESC"
        ).fetchall()
        st.dataframe(pd.DataFrame([dict(r) for r in or_rows]), width="stretch", hide_index=True)

    with tab_div:
        div_rows = conn.execute(
            "SELECT codigo, categoria, titulo, status, decisao_pesquisador, decidido_por, decidido_em FROM divergencia_metodologica ORDER BY codigo"
        ).fetchall()
        st.dataframe(pd.DataFrame([dict(r) for r in div_rows]), width="stretch", hide_index=True)

    with tab_llm:
        llm_rows = conn.execute(
            "SELECT substr(cache_hash, 1, 16) || '…' AS hash, tarefa, prompt_versao, modelo, temperatura, valido_schema, duracao_ms, created_at FROM cache_semantico_llm ORDER BY created_at DESC LIMIT 200"
        ).fetchall()
        st.dataframe(pd.DataFrame([dict(r) for r in llm_rows]), width="stretch", hide_index=True)


# ---------------------------------------------------------------------------
# Tela 10 — Exportação de dados e relatórios
# ---------------------------------------------------------------------------


def render_exports_and_reports(conn: sqlite3.Connection) -> None:
    st.header("10. Exportação de Dados, Figuras 300 DPI, Gephi e Relatórios")
    st.caption(
        "Gere e baixe figuras em alta resolução (300 DPI), pacotes Gephi (GEXF/GraphML/CSV), tabelas Gold "
        "(CSV/Parquet), pacote de revisão humana, CSVs do OpenRefine e relatório consolidado de reprodutibilidade."
    )

    schemes = _list_schemes(conn)
    s_ids = [s["esquema_id"] for s in schemes] or ["bienal_2016_2025"]
    sel_scheme = st.selectbox("Esquema temporal para exportação", s_ids, key="exp_scheme")
    fig_dir = Path("data/gold") / sel_scheme / "figuras"

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Figuras Científicas (Matplotlib 300 DPI)")
        min_w_fig = st.slider("Peso mínimo de arestas no painel 2×2", 1, 30, 5, key="fig_min_w")
        if st.button("Gerar Figuras 300 DPI (Painel 4 Redes + Jaccard 17×17)", type="primary"):
            p_nets = export_matplotlib_4_networks_panel(
                conn, sel_scheme, fig_dir / "redes_movimentacao_4_paineis.png", min_edge_weight=min_w_fig
            )
            p_jac = export_matplotlib_jaccard_heatmap(conn, sel_scheme, fig_dir / "matriz_jaccard_17x17.png")
            st.success(f"Figuras geradas em `{fig_dir}`!")
            st.image(str(p_nets), caption="Painel comparativo das 4 redes direcionadas (300 DPI)")
            st.image(str(p_jac), caption="Matriz de Similaridade de Jaccard 17×17 (300 DPI)")

        p_nets_ex = fig_dir / "redes_movimentacao_4_paineis.png"
        p_jac_ex = fig_dir / "matriz_jaccard_17x17.png"
        if p_nets_ex.exists():
            st.download_button(
                "Baixar Painel 4 Redes (PNG 300 DPI)",
                data=p_nets_ex.read_bytes(),
                file_name=f"redes_movimentacao_4_paineis_{sel_scheme}.png",
                mime="image/png",
            )
        if p_jac_ex.exists():
            st.download_button(
                "Baixar Matriz Jaccard 17×17 (PNG 300 DPI)",
                data=p_jac_ex.read_bytes(),
                file_name=f"matriz_jaccard_17x17_{sel_scheme}.png",
                mime="image/png",
            )

    with col2:
        st.subheader("Pacotes Gephi, Revisão Humana e Relatórios")
        gold_scheme_dir = Path("data/gold") / sel_scheme
        n_mov_db = conn.execute(
            "SELECT COUNT(*) FROM gold_movimentacao WHERE esquema_id = ? AND entidade_tipo = 'autor'",
            (sel_scheme,),
        ).fetchone()[0]
        n_jac_db = conn.execute(
            "SELECT COUNT(*) FROM gold_jaccard WHERE esquema_id = ? AND entidade_tipo = 'autor'",
            (sel_scheme,),
        ).fetchone()[0]
        has_gold_files = gold_scheme_dir.exists() and any(fp.is_file() for fp in gold_scheme_dir.rglob("*"))

        if has_gold_files:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for fp in sorted(gold_scheme_dir.rglob("*")):
                    if fp.is_file():
                        zf.write(fp, fp.relative_to(gold_scheme_dir))
            st.download_button(
                f"Baixar Pacote Gold + Gephi (`{sel_scheme}.zip`)",
                data=buf.getvalue(),
                file_name=f"scientiagraph_gold_gephi_{sel_scheme}.zip",
                mime="application/zip",
                type="primary",
            )
            if n_mov_db > 0 or n_jac_db > 0:
                if st.button(f"Atualizar arquivos Gephi/CSV/Parquet de `{sel_scheme}` a partir do banco", key="btn_refresh_gold_zip"):
                    with st.spinner(f"Exportando GEXF/GraphML/CSV/Parquet de `{sel_scheme}` a partir do banco..."):
                        export_gold_products_from_db(conn, sel_scheme, Path("data/gold"))
                    st.success("Pacote Gold + Gephi atualizado a partir do banco!")
                    st.rerun()
        elif n_mov_db > 0 or n_jac_db > 0:
            st.success(
                f"Camada Gold já disponível no banco para `{sel_scheme}` "
                f"({n_mov_db:,} movimentações · {n_jac_db:,} células Jaccard)."
            )
            if st.button(
                f"Gerar Pacote Gold + Gephi (`{sel_scheme}.zip`) a partir do banco",
                type="primary",
                key="btn_materialize_gold_zip",
            ):
                with st.spinner(f"Exportando redes GEXF/GraphML, CSVs e Parquet de `{sel_scheme}` do banco..."):
                    export_gold_products_from_db(conn, sel_scheme, Path("data/gold"))
                st.success(f"Pacote Gold + Gephi de `{sel_scheme}` gerado com sucesso!")
                st.rerun()
        else:
            st.info(
                f"A Camada Gold ainda não foi calculada no banco para `{sel_scheme}`. Execute a Camada Gold na Tela 7."
            )

        if st.button("Regerar Pacote de Revisão Humana (XLSX) + CSVs OpenRefine"):
            export_sprint1_human_review_package(conn, Path("data/revisao_humana"))
            export_openrefine_tables(conn, Path("data/openrefine"))
            export_abductive_markdown(conn, Path("data/reports/quadro_abdutivo.md"))
            st.success("Pacote de revisão humana, 4 CSVs OpenRefine (artigos, autores, instituições, palavras-chave) e quadro abdutivo atualizados.")

        or_dir = Path("data/openrefine")
        if or_dir.exists() and list(or_dir.glob("*.csv")):
            or_buf = io.BytesIO()
            with zipfile.ZipFile(or_buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for fp in sorted(or_dir.glob("*.csv")):
                    zf.write(fp, fp.name)
            st.download_button(
                "Baixar Pacote CSVs OpenRefine (artigos + autores + instituições + palavras-chave .zip)",
                data=or_buf.getvalue(),
                file_name="scientiagraph_openrefine_csvs.zip",
                mime="application/zip",
            )

        rev_xlsx = Path("data/revisao_humana/pacote_validacao_humana_sprint1.xlsx")
        if rev_xlsx.exists():
            st.download_button(
                "Baixar Pacote de Revisão Humana (XLSX)",
                data=rev_xlsx.read_bytes(),
                file_name="pacote_validacao_humana_sprint1.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

        rep_md = build_reproducibility_report_markdown(conn, sel_scheme)
        rep_pdf = markdown_to_pdf_bytes(rep_md, title=f"Relatório de Reprodutibilidade ({sel_scheme})")
        c_rmd, c_rpdf = st.columns(2)
        c_rmd.download_button(
            "Baixar Reprodutibilidade (MD)",
            data=rep_md.encode("utf-8"),
            file_name=f"relatorio_reprodutibilidade_{sel_scheme}.md",
            mime="text/markdown",
        )
        c_rpdf.download_button(
            "Baixar Reprodutibilidade (PDF)",
            data=rep_pdf,
            file_name=f"relatorio_reprodutibilidade_{sel_scheme}.pdf",
            mime="application/pdf",
        )

        abd_items = list_abductive_hypotheses(conn)
        if abd_items:
            abd_md_txt = build_abductive_markdown(conn)
            abd_pdf = markdown_to_pdf_bytes(abd_md_txt, title="Quadro de Interpretação Abdutiva")
            c_amd, c_apdf = st.columns(2)
            c_amd.download_button(
                "Baixar Quadro Abdutivo (MD)",
                data=abd_md_txt.encode("utf-8"),
                file_name="quadro_abdutivo.md",
                mime="text/markdown",
            )
            c_apdf.download_button(
                "Baixar Quadro Abdutivo (PDF)",
                data=abd_pdf,
                file_name="quadro_abdutivo.pdf",
                mime="application/pdf",
            )

        pdf_docs_dir = Path("docs/pdf")
        if st.button("Gerar / Atualizar todos os Relatórios em PDF (`docs/pdf/` + `data/reports/`)"):
            Path("data/reports").mkdir(parents=True, exist_ok=True)
            (Path("data/reports") / f"relatorio_reprodutibilidade_{sel_scheme}.md").write_text(rep_md, encoding="utf-8")
            exported_pdfs = export_all_project_reports_to_pdf(Path("docs"), Path("data/reports"), pdf_docs_dir)
            st.success(f"{len(exported_pdfs)} relatórios convertidos para PDF com sucesso!")

        if pdf_docs_dir.exists() and list(pdf_docs_dir.glob("*.pdf")):
            pdf_buf = io.BytesIO()
            with zipfile.ZipFile(pdf_buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for fp in sorted(pdf_docs_dir.glob("*.pdf")):
                    zf.write(fp, fp.name)
            st.download_button(
                "Baixar Todos os Relatórios Metodológicos & Sprints (PDF .zip)",
                data=pdf_buf.getvalue(),
                file_name="scientiagraph_relatorios_pdf.zip",
                mime="application/zip",
            )

    with st.expander("Pré-visualização do Relatório de Reprodutibilidade"):
        st.markdown(rep_md)
