"""Telas 1 a 6 da interface Streamlit do ScientiaGraph (§12):
1. Dashboard de qualidade
2. Importação e gestão do corpus
3. Explorador de registros
4. Desambiguação de autores
5. Reconciliação institucional
6. Curadoria temática
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
import uuid
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import plotly.express as px
import streamlit as st

from scientiagraph.bronze.portal_auditor import (
    compare_portal_issues_with_db,
    derive_oai_identify_url,
    derive_ojs_archive_url,
    derive_ojs_current_url,
    fetch_oai_pmh_audit_sample,
    fetch_ojs_archive_issues,
)
from scientiagraph.cli import run_sprint1_pipeline, run_sprint2_pipeline
from scientiagraph.config import load_config
from scientiagraph.db.connection import finish_run, start_run, utc_now_iso
from scientiagraph.semantic.assistant import assist_pending_candidates
from scientiagraph.semantic.ollama_client import LocalOllamaClient, load_ollama_config
from scientiagraph.silver.author_disambiguator import run_author_disambiguation
from scientiagraph.silver.curation import (
    apply_candidate_decision,
    record_curation_decision,
    record_methodological_decision,
)
from scientiagraph.silver.openrefine_bridge import (
    export_openrefine_tables,
    import_openrefine_history,
    import_openrefine_institutions_csv,
)


# ---------------------------------------------------------------------------
# Helpers testáveis de curadoria temática (Tela 6)
# ---------------------------------------------------------------------------


def create_thematic_category(
    conn: sqlite3.Connection,
    rotulo: str,
    definicao: str,
    responsavel: str = "pesquisador",
    vocabulario_versao: str = "v1",
) -> str:
    """Cria uma nova categoria temática no vocabulário controlado e registra log em decisao_curadoria."""
    rotulo_clean = rotulo.strip()
    if len(rotulo_clean) < 3:
        raise ValueError("O rótulo da categoria temática deve ter pelo menos 3 caracteres.")

    existing = conn.execute(
        "SELECT cat_id FROM categoria_tematica WHERE lower(rotulo) = lower(?)",
        (rotulo_clean,),
    ).fetchone()
    if existing:
        raise ValueError(f"Já existe uma categoria com o rótulo '{rotulo_clean}' ({existing['cat_id']}).")

    cat_id = f"CAT-{uuid.uuid4().hex[:8].upper()}"
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO categoria_tematica (
            cat_id, rotulo, definicao, vocabulario_versao, ativa, aprovada_por, aprovada_em, created_at
        ) VALUES (?, ?, ?, ?, 1, ?, ?, ?)
        """,
        (cat_id, rotulo_clean, definicao.strip() or None, vocabulario_versao, responsavel, now, now),
    )
    record_curation_decision(
        conn,
        entidade_tipo="categoria_tematica",
        entidade_id=cat_id,
        acao="criar_categoria_tematica",
        estado_anterior={},
        estado_novo={"cat_id": cat_id, "rotulo": rotulo_clean, "vocabulario_versao": vocabulario_versao},
        justificativa=f"Criação de categoria no vocabulário controlado: {rotulo_clean}",
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    conn.commit()
    return cat_id


def assign_term_category(
    conn: sqlite3.Connection,
    termo_aut_id: str,
    cat_id: Optional[str],
    responsavel: str,
    justificativa: str,
) -> str:
    """Associa um termo de autoridade a uma categoria temática (e propaga a palavra_chave) com log reversível."""
    row = conn.execute(
        "SELECT termo_aut_id, termo_normalizado, cat_id, status_curadoria FROM termo_autoridade WHERE termo_aut_id = ?",
        (termo_aut_id,),
    ).fetchone()
    if not row:
        raise ValueError(f"Termo de autoridade '{termo_aut_id}' não encontrado.")

    now = utc_now_iso()
    prev_state = {"cat_id": row["cat_id"], "status_curadoria": row["status_curadoria"]}
    new_status = "aprovado" if cat_id else "pendente"
    new_state = {"cat_id": cat_id, "status_curadoria": new_status}

    conn.execute(
        """
        UPDATE termo_autoridade
        SET cat_id = ?, status_curadoria = ?, revisado_por = ?, revisado_em = ?
        WHERE termo_aut_id = ?
        """,
        (cat_id, new_status, responsavel, now, termo_aut_id),
    )
    conn.execute(
        "UPDATE palavra_chave SET cat_id = ? WHERE termo_aut_id = ?",
        (cat_id, termo_aut_id),
    )
    dec_id = record_curation_decision(
        conn,
        entidade_tipo="termo_autoridade",
        entidade_id=termo_aut_id,
        acao="classificar_termo_categoria",
        estado_anterior=prev_state,
        estado_novo=new_state,
        justificativa=justificativa.strip() or "Classificação temática humana",
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    conn.commit()
    return dec_id


# ---------------------------------------------------------------------------
# Tela 1 — Dashboard de qualidade
# ---------------------------------------------------------------------------


def render_quality_dashboard(conn: sqlite3.Connection) -> None:
    st.header("1. Dashboard de Qualidade do Corpus")
    st.caption(
        "Visão geral da cobertura bibliográfica, completude por periódico, alertas determinísticos "
        "(`VAL-001` a `VAL-014`) e separação entre ausência de metadado e evidência negativa (Princípio 8)."
    )

    kpis = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM periodico WHERE in_corpus_17 = 1) AS n_per_17,
            (SELECT COUNT(DISTINCT per_id) FROM artigo) AS n_per_ativos,
            (SELECT COUNT(*) FROM artigo) AS n_artigos,
            (SELECT COUNT(*) FROM ocorrencia_autoria) AS n_autorias,
            (SELECT COUNT(*) FROM ocorrencia_instituicao) AS n_afiliacoes,
            (SELECT COUNT(*) FROM palavra_chave) AS n_kw,
            (SELECT COUNT(*) FROM autor WHERE ativo = 1 AND desambiguacao_metodo = 'orcid') AS n_aut_orcid,
            (SELECT COUNT(*) FROM achado_validacao WHERE severidade = 'erro' AND status_resolucao = 'aberto') AS n_erros,
            (SELECT COUNT(*) FROM achado_validacao WHERE severidade = 'alerta' AND status_resolucao = 'aberto') AS n_alertas
        """
    ).fetchone()

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Periódicos ativos", f"{kpis['n_per_ativos']} / {kpis['n_per_17']}")
    c2.metric("Artigos (Silver)", f"{kpis['n_artigos']:,}".replace(",", "."))
    c3.metric("Ocorrências de autoria", f"{kpis['n_autorias']:,}".replace(",", "."))
    c4.metric("Autores ORCID", f"{kpis['n_aut_orcid']:,}".replace(",", "."))
    c5.metric("Erros / Alertas abertos", f"{kpis['n_erros']} / {kpis['n_alertas']}")

    # Cobertura por periódico
    cov_rows = conn.execute(
        """
        SELECT
            p.per_id,
            p.sigla,
            p.titulo,
            p.qualis_2021_2024 AS qualis,
            COUNT(DISTINCT a.art_id) AS artigos,
            MIN(a.ano) AS ano_min,
            MAX(a.ano) AS ano_max,
            ROUND(100.0 * SUM(CASE WHEN a.doi_normalizado IS NOT NULL THEN 1 ELSE 0 END) / NULLIF(COUNT(a.art_id), 0), 1) AS pct_doi,
            (SELECT ROUND(100.0 * SUM(CASE WHEN o.afiliacao_ausente = 0 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 1)
             FROM ocorrencia_autoria o JOIN artigo a2 ON a2.art_id = o.art_id WHERE a2.per_id = p.per_id) AS pct_afiliacao,
            (SELECT ROUND(100.0 * SUM(CASE WHEN o.orcid_normalizado IS NOT NULL THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 1)
             FROM ocorrencia_autoria o JOIN artigo a2 ON a2.art_id = o.art_id WHERE a2.per_id = p.per_id) AS pct_orcid,
            (SELECT COUNT(DISTINCT k.art_id) FROM palavra_chave k JOIN artigo a3 ON a3.art_id = k.art_id WHERE a3.per_id = p.per_id) AS artigos_com_kw,
            (SELECT COUNT(*) FROM registro_editorial_original r WHERE r.per_id = p.per_id AND r.elegibilidade_status = 'revisao_humana') AS secoes_fronteiricas
        FROM periodico p
        LEFT JOIN artigo a ON a.per_id = p.per_id
        WHERE p.in_corpus_17 = 1
        GROUP BY p.per_id
        ORDER BY p.per_id
        """
    ).fetchall()

    df_cov = pd.DataFrame([dict(r) for r in cov_rows])
    if not df_cov.empty:
        df_cov["pct_kw"] = pd.to_numeric(
            100.0 * df_cov["artigos_com_kw"] / df_cov["artigos"].replace(0, float("nan")),
            errors="coerce",
        ).round(1)
        df_cov["vies_institucional"] = df_cov["pct_afiliacao"].apply(
            lambda v: "Sem dados" if pd.isna(v) else ("ALERTA (<50%)" if float(v) < 50.0 else "OK")
        )
        df_cov["status_corpus"] = df_cov["artigos"].apply(
            lambda n: "Auditado" if n > 0 else "Aguardando auditoria prévia"
        )

        st.subheader("Cobertura e Completude por Periódico (17 títulos do núcleo)")
        st.dataframe(
            df_cov[
                [
                    "per_id",
                    "sigla",
                    "titulo",
                    "qualis",
                    "status_corpus",
                    "artigos",
                    "ano_min",
                    "ano_max",
                    "pct_doi",
                    "pct_afiliacao",
                    "pct_orcid",
                    "pct_kw",
                    "secoes_fronteiricas",
                    "vies_institucional",
                ]
            ],
            width="stretch",
            hide_index=True,
        )

        col_g1, col_g2 = st.columns(2)
        with col_g1:
            df_ativos = df_cov[df_cov["artigos"] > 0].copy()
            if not df_ativos.empty:
                df_melt = df_ativos.melt(
                    id_vars=["sigla"],
                    value_vars=["pct_doi", "pct_afiliacao", "pct_orcid", "pct_kw"],
                    var_name="indicador",
                    value_name="cobertura_pct",
                )
                label_map = {
                    "pct_doi": "DOI (%)",
                    "pct_afiliacao": "Afiliação (%)",
                    "pct_orcid": "ORCID (%)",
                    "pct_kw": "Palavras-chave (%)",
                }
                df_melt["indicador"] = df_melt["indicador"].map(label_map)
                fig_cov = px.bar(
                    df_melt,
                    x="sigla",
                    y="cobertura_pct",
                    color="indicador",
                    barmode="group",
                    title="Completude de Metadados por Periódico (%)",
                )
                fig_cov.update_layout(xaxis_title="Periódico", yaxis_title="Cobertura (%)", height=380)
                st.plotly_chart(fig_cov, width="stretch")

        with col_g2:
            year_rows = conn.execute(
                """
                SELECT ano, COUNT(*) AS artigos
                FROM artigo
                WHERE ano IS NOT NULL
                GROUP BY ano
                ORDER BY ano
                """
            ).fetchall()
            df_yr = pd.DataFrame([dict(r) for r in year_rows])
            if not df_yr.empty:
                fig_yr = px.bar(
                    df_yr,
                    x="ano",
                    y="artigos",
                    text="artigos",
                    title="Evolução Anual de Artigos Coletados (2015–2025 preservado)",
                )
                fig_yr.update_layout(xaxis_title="Ano", yaxis_title="Artigos distintos", height=380)
                st.plotly_chart(fig_yr, width="stretch")

    # Tabela de achados de validação
    st.subheader("Achados de Validação Determinística (`achado_validacao`)")
    f_col1, f_col2, f_col3 = st.columns(3)
    sev_opt = f_col1.multiselect("Severidade", ["erro", "alerta", "info"], default=["erro", "alerta"])
    regras_disp = [
        r["regra_codigo"]
        for r in conn.execute("SELECT DISTINCT regra_codigo FROM achado_validacao ORDER BY regra_codigo").fetchall()
    ]
    regra_sel = f_col2.multiselect("Regra", regras_disp, default=[])
    siglas_disp = [
        r["sigla"] for r in conn.execute("SELECT sigla FROM periodico ORDER BY per_id").fetchall()
    ]
    sigla_sel = f_col3.selectbox("Filtrar periódico", ["Todos"] + siglas_disp)

    clauses = ["1=1"]
    params: list[Any] = []
    if sev_opt:
        clauses.append(f"v.severidade IN ({','.join(['?'] * len(sev_opt))})")
        params.extend(sev_opt)
    if regra_sel:
        clauses.append(f"v.regra_codigo IN ({','.join(['?'] * len(regra_sel))})")
        params.extend(regra_sel)
    if sigla_sel != "Todos":
        clauses.append("p.sigla = ?")
        params.append(sigla_sel)

    achados = conn.execute(
        f"""
        SELECT v.achado_id, v.severidade, v.regra_codigo, COALESCE(p.sigla, '—') AS periodico,
               v.entidade_tipo, v.entidade_id, v.campo, v.valor_observado, v.mensagem, v.status_resolucao
        FROM achado_validacao v
        LEFT JOIN periodico p ON p.per_id = v.per_id
        WHERE {' AND '.join(clauses)}
        ORDER BY CASE v.severidade WHEN 'erro' THEN 1 WHEN 'alerta' THEN 2 ELSE 3 END, v.regra_codigo, v.achado_id
        LIMIT 500
        """,
        params,
    ).fetchall()
    st.dataframe(pd.DataFrame([dict(r) for r in achados]), width="stretch", hide_index=True)


# ---------------------------------------------------------------------------
# Tela 2 — Importação e gestão do corpus
# ---------------------------------------------------------------------------


def render_corpus_import(conn: sqlite3.Connection, db_path: Path) -> None:
    st.header("2. Importação e Gestão do Corpus (Bronze / Silver)")
    st.caption(
        "Ingestão idempotente de pastas com XLSX, CSV, JSON e pacotes ZIP, preservando inventário SHA-256 "
        "imutável na camada Bronze e registrando divergências metodológicas sem resolução silenciosa."
    )

    tab_imp, tab_acervos, tab_inv, tab_runs, tab_div = st.tabs(
        [
            "Executar Ingestão / Reconciliação",
            "Acervos & Auditoria de Periódicos (OJS / OAI)",
            "Inventário Bronze (SHA-256)",
            "Histórico de Execuções",
            "Divergências Metodológicas",
        ]
    )

    with tab_imp:
        st.markdown("Informe uma ou mais pastas de origem (uma por linha). Arquivos já ingeridos com mesmo SHA-256 não são duplicados.")
        folders_txt = st.text_area(
            "Pastas de entrada",
            value="",
            placeholder=r"Ex.: G:\Meu Drive\PBL3 — Auditoria dos 15 periódicos — 2015 a 2025",
            height=90,
        )
        col_opt1, col_opt2 = st.columns(2)
        inspect_zips = col_opt1.checkbox("Inspecionar conteúdo interno de pacotes ZIP", value=True)
        report_dir_str = col_opt2.text_input("Diretório de relatórios", value="data/reports")

        c_btn1, c_btn2 = st.columns(2)
        if c_btn1.button("Executar Ingestão + Validação (Sprint 1)", type="primary"):
            raw_lines = [ln.strip().strip('"') for ln in folders_txt.splitlines() if ln.strip()]
            if not raw_lines:
                st.warning("Informe ao menos uma pasta de entrada válida.")
            else:
                paths = [Path(ln) for ln in raw_lines]
                missing = [str(p) for p in paths if not p.exists()]
                if missing:
                    st.error(f"Pasta(s) não encontrada(s): {', '.join(missing)}")
                else:
                    with st.spinner("Executando varredura, compatibilidade, carga Bronze/Silver e validação..."):
                        res = run_sprint1_pipeline(
                            source_folders=paths,
                            db_path=db_path,
                            report_dir=Path(report_dir_str),
                            inspect_zips=inspect_zips,
                        )
                    st.success(f"Execução `{res['run_id']}` concluída com sucesso!")
                    st.json(res)

        if c_btn2.button("Reexecutar Reconciliação Determinística (Sprint 2)"):
            with st.spinner("Executando desambiguação determinística, normalização e exportação OpenRefine..."):
                res2 = run_sprint2_pipeline(
                    db_path=db_path,
                    review_dir=Path("data/revisao_humana"),
                    openrefine_dir=Path("data/openrefine"),
                    report_dir=Path(report_dir_str),
                )
            st.success(f"Sprint 2 (`{res2['run_id']}`) concluído!")
            st.json(res2)

    with tab_acervos:
        st.subheader("Catálogo de Acervos Oficiais dos Periódicos (Auditoria do Corpus)")
        st.caption(
            "Camada determinística de auditoria externa: acesse diretamente o arquivo de edições OJS (`/issue/archive`) "
            "de qualquer periódico ou execute confronto ao vivo entre os fascículos publicados no portal e os registros "
            "já ingeridos nas planilhas do banco."
        )
        per_rows = conn.execute(
            """
            SELECT p.per_id, p.sigla, p.titulo, p.qualis_2021_2024, p.url_portal, p.endpoint_oai, p.nota_cobertura,
                   (SELECT COUNT(*) FROM artigo a WHERE a.per_id = p.per_id) AS n_artigos,
                   (SELECT COUNT(*) FROM fasciculo f WHERE f.per_id = p.per_id) AS n_fasciculos
            FROM periodico p
            WHERE p.in_corpus_17 = 1
            ORDER BY p.per_id
            """
        ).fetchall()

        cat_records = []
        for r in per_rows:
            cat_records.append(
                {
                    "per_id": r["per_id"],
                    "sigla": r["sigla"].upper(),
                    "titulo": r["titulo"],
                    "qualis": r["qualis_2021_2024"] or "",
                    "artigos_banco": int(r["n_artigos"]),
                    "fasciculos_banco": int(r["n_fasciculos"]),
                    "acervo_ojs": derive_ojs_archive_url(r["url_portal"]) or "",
                    "url_portal": r["url_portal"] or "",
                    "endpoint_oai": derive_oai_identify_url(r["endpoint_oai"]) or "",
                }
            )
        st.dataframe(
            pd.DataFrame(cat_records),
            width="stretch",
            hide_index=True,
            column_config={
                "acervo_ojs": st.column_config.LinkColumn("Acervo OJS (/issue/archive)", display_text="Abrir edições"),
                "url_portal": st.column_config.LinkColumn("Portal", display_text="Abrir portal"),
                "endpoint_oai": st.column_config.LinkColumn("OAI-PMH", display_text="Identify"),
            },
        )

        if per_rows:
            st.divider()
            per_map = {r["per_id"]: dict(r) for r in per_rows}
            sel_pid = st.selectbox(
                "Selecionar periódico para auditoria de acervo",
                [r["per_id"] for r in per_rows],
                format_func=lambda pid: f"{pid} — {per_map[pid]['sigla'].upper()} — {per_map[pid]['titulo']}",
                key="t2_audit_per",
            )
            p_info = per_map[sel_pid]
            arch_url = derive_ojs_archive_url(p_info["url_portal"])
            curr_url = derive_ojs_current_url(p_info["url_portal"])
            oai_id_url = derive_oai_identify_url(p_info["endpoint_oai"])

            b1, b2, b3, b4 = st.columns(4)
            if arch_url:
                b1.link_button("Abrir Acervo (/issue/archive)", arch_url, width="stretch")
            if curr_url:
                b2.link_button("Abrir Edição Atual", curr_url, width="stretch")
            if p_info["url_portal"]:
                b3.link_button("Abrir Portal do Periódico", p_info["url_portal"], width="stretch")
            if oai_id_url:
                b4.link_button("Abrir OAI-PMH (Identify)", oai_id_url, width="stretch")

            if p_info.get("nota_cobertura"):
                st.caption(f"Nota de cobertura registrada: {p_info['nota_cobertura']}")

            with st.expander("Editar URL do Portal / Endpoint OAI-PMH no banco", expanded=False):
                with st.form("form_edit_portal_urls"):
                    new_portal = st.text_input("URL base do portal OJS (`url_portal`)", value=p_info["url_portal"] or "")
                    new_oai = st.text_input("Endpoint OAI-PMH (`endpoint_oai`)", value=p_info["endpoint_oai"] or "")
                    if st.form_submit_button("Salvar URLs do periódico"):
                        conn.execute(
                            "UPDATE periodico SET url_portal = ?, endpoint_oai = ?, updated_at = ? WHERE per_id = ?",
                            (new_portal.strip() or None, new_oai.strip() or None, utc_now_iso(), sel_pid),
                        )
                        conn.commit()
                        st.success(f"URLs de `{p_info['sigla'].upper()}` atualizadas no banco!")
                        st.rerun()

            st.subheader("Confronto ao Vivo: Portal OJS / OAI-PMH × Planilhas no Banco")
            ca1, ca2, ca3 = st.columns([1, 1, 2])
            max_pages = ca1.slider("Páginas de `/issue/archive` a varrer", 1, 10, 10, key="t2_max_pages")
            yr_min = ca2.number_input("Ano início", min_value=2010, max_value=2026, value=2015, key="t2_yr_min")
            yr_max = ca3.number_input("Ano fim", min_value=2010, max_value=2026, value=2025, key="t2_yr_max")

            col_act1, col_act2 = st.columns(2)
            if col_act1.button("Consultar Acervo OJS e Confrontar com o Banco", type="primary", key="t2_btn_ojs"):
                if not arch_url:
                    st.warning("Este periódico não possui `url_portal` configurada.")
                else:
                    with st.spinner(f"Consultando {arch_url} (até {max_pages} páginas)..."):
                        fetched = fetch_ojs_archive_issues(arch_url, max_pages=int(max_pages))
                        comp = compare_portal_issues_with_db(
                            conn, sel_pid, fetched["issues"], min_year=int(yr_min), max_year=int(yr_max)
                        )
                    st.session_state[f"t2_ojs_audit_{sel_pid}"] = {"fetched": fetched, "comp": comp}

            if col_act2.button("Testar Endpoint OAI-PMH (Identify + ListIdentifiers)", key="t2_btn_oai"):
                if not p_info["endpoint_oai"]:
                    st.warning("Este periódico não possui `endpoint_oai` configurado.")
                else:
                    with st.spinner(f"Consultando OAI-PMH em {p_info['endpoint_oai']}..."):
                        oai_res = fetch_oai_pmh_audit_sample(
                            p_info["endpoint_oai"], from_year=int(yr_min), until_year=int(yr_max)
                        )
                    st.session_state[f"t2_oai_audit_{sel_pid}"] = oai_res

            ojs_cached = st.session_state.get(f"t2_ojs_audit_{sel_pid}")
            if ojs_cached:
                fetched = ojs_cached["fetched"]
                comp = ojs_cached["comp"]
                if fetched["errors"]:
                    st.warning("Avisos de acesso ao portal: " + " | ".join(fetched["errors"]))
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Fascículos lidos no portal", fetched["total_issues_found"])
                m2.metric("Presentes em ambos", comp["counts"]["presente_em_ambos"])
                m3.metric("Somente no portal", comp["counts"]["somente_no_portal"])
                m4.metric("Somente no banco", comp["counts"]["somente_no_banco"])

                st.markdown("**Resumo anual (Portal × Banco)**")
                st.dataframe(pd.DataFrame(comp["by_year"]), width="stretch", hide_index=True)

                st.markdown("**Confronto detalhado por fascículo (links diretos para auditoria)**")
                df_comp = pd.DataFrame(comp["rows"])
                st.dataframe(
                    df_comp,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "url_edicao": st.column_config.LinkColumn("Link do Fascículo", display_text="Abrir volume"),
                    },
                )
                if not df_comp.empty:
                    st.download_button(
                        f"Baixar confronto de acervo (`confronto_acervo_{p_info['sigla']}.csv`)",
                        data=df_comp.to_csv(index=False).encode("utf-8-sig"),
                        file_name=f"confronto_acervo_{p_info['sigla']}.csv",
                        mime="text/csv",
                    )

            oai_cached = st.session_state.get(f"t2_oai_audit_{sel_pid}")
            if oai_cached:
                st.markdown("**Diagnóstico OAI-PMH**")
                if oai_cached["errors"]:
                    st.warning("Erros/Avisos OAI-PMH: " + " | ".join(oai_cached["errors"]))
                st.json(
                    {
                        "endpoint_oai": oai_cached["endpoint_oai"],
                        "identify_ok": oai_cached["identify_ok"],
                        "repository_name": oai_cached["repository_name"],
                        "earliest_datestamp": oai_cached["earliest_datestamp"],
                        "complete_list_size_oai": oai_cached["complete_list_size"],
                        "amostra_primeira_pagina": oai_cached["sample_identifiers_count"],
                        "artigos_no_banco": int(p_info["n_artigos"]),
                    }
                )

    with tab_inv:
        inv_rows = conn.execute(
            """
            SELECT nome_arquivo, extensao, papel_detectado, periodico_inferido,
                   tamanho_bytes, substr(sha256, 1, 16) || '…' AS sha256_curto,
                   CASE WHEN eh_duplicata_conteudo = 1 THEN 'Duplicata SHA-256' ELSE 'Canônico' END AS status_conteudo,
                   ingested_at
            FROM bronze_arquivo
            ORDER BY papel_detectado, periodico_inferido, nome_arquivo
            """
        ).fetchall()
        st.write(f"Total de arquivos inventariados na Camada Bronze: **{len(inv_rows)}**")
        st.dataframe(pd.DataFrame([dict(r) for r in inv_rows]), width="stretch", hide_index=True)

    with tab_runs:
        run_rows = conn.execute(
            """
            SELECT run_id, stage, status, started_at, finished_at, source_folder, config_hash, notes
            FROM execucao_pipeline
            ORDER BY started_at DESC
            LIMIT 100
            """
        ).fetchall()
        st.dataframe(pd.DataFrame([dict(r) for r in run_rows]), width="stretch", hide_index=True)

    with tab_div:
        div_rows = conn.execute(
            """
            SELECT codigo, categoria, titulo, status, decisao_pesquisador, decidido_por, decidido_em, fontes_conflitantes
            FROM divergencia_metodologica
            ORDER BY codigo
            """
        ).fetchall()
        df_div = pd.DataFrame([dict(r) for r in div_rows])
        st.dataframe(df_div, width="stretch", hide_index=True)

        if div_rows:
            st.subheader("Registrar / Atualizar Decisão do Pesquisador")
            codes = [r["codigo"] for r in div_rows]
            sel_code = st.selectbox("Código da divergência", codes)
            curr = next(r for r in div_rows if r["codigo"] == sel_code)
            st.info(f"**{curr['titulo']}** — Fontes: {curr['fontes_conflitantes']}")
            with st.form("form_div_decision"):
                dec_txt = st.text_area("Decisão do pesquisador", value=curr["decisao_pesquisador"] or "")
                dec_by = st.text_input("Responsável", value=curr["decidido_por"] or st.session_state.get("sg_reviewer", "pesquisador"))
                dec_status = st.selectbox(
                    "Status",
                    ["decidida_pesquisador", "configuravel_em_sistema", "aberta"],
                    index=["decidida_pesquisador", "configuravel_em_sistema", "aberta"].index(curr["status"]),
                )
                submitted = st.form_submit_button("Salvar decisão metodológica")
                if submitted:
                    if not dec_txt.strip():
                        st.error("Informe o texto da decisão.")
                    else:
                        record_methodological_decision(
                            conn, sel_code, dec_txt.strip(), responsavel=dec_by.strip() or "pesquisador", status=dec_status
                        )
                        st.success(f"Decisão sobre {sel_code} registrada no banco.")
                        st.rerun()


# ---------------------------------------------------------------------------
# Tela 3 — Explorador de registros
# ---------------------------------------------------------------------------


def render_record_explorer(conn: sqlite3.Connection) -> None:
    st.header("3. Explorador de Registros (Original vs Normalizado + Proveniência)")
    st.caption(
        "Inspeção lado a lado entre `registro_editorial_original` (observado), `artigo` (Silver normalizado), "
        "os 6 campos de proveniência do Bloco II e o payload bruto da Camada Bronze."
    )

    siglas = [r["sigla"] for r in conn.execute("SELECT sigla FROM periodico ORDER BY per_id").fetchall()]
    anos = [r["ano"] for r in conn.execute("SELECT DISTINCT ano FROM artigo WHERE ano IS NOT NULL ORDER BY ano").fetchall()]

    c1, c2, c3, c4 = st.columns(4)
    f_per = c1.selectbox("Periódico", ["Todos"] + siglas, key="exp_per")
    f_ano = c2.selectbox("Ano", ["Todos"] + [str(a) for a in anos], key="exp_ano")
    f_q = c3.text_input("Buscar título / DOI / ID editorial", value="", key="exp_q")
    f_aut = c4.text_input("Buscar autor ou palavra-chave", value="", key="exp_aut")

    clauses = ["1=1"]
    params: list[Any] = []
    if f_per != "Todos":
        clauses.append("p.sigla = ?")
        params.append(f_per)
    if f_ano != "Todos":
        clauses.append("a.ano = ?")
        params.append(int(f_ano))
    if f_q.strip():
        like = f"%{f_q.strip().lower()}%"
        clauses.append(
            "(LOWER(COALESCE(a.titulo_original, '')) LIKE ? "
            "OR LOWER(COALESCE(a.doi_original, '')) LIKE ? "
            "OR LOWER(COALESCE(a.id_editorial_principal, '')) LIKE ?)"
        )
        params.extend([like, like, like])
    if f_aut.strip():
        like_a = f"%{f_aut.strip().lower()}%"
        clauses.append(
            """(EXISTS (SELECT 1 FROM ocorrencia_autoria o WHERE o.art_id = a.art_id AND LOWER(COALESCE(o.nome_original, '')) LIKE ?)
                OR EXISTS (SELECT 1 FROM palavra_chave k WHERE k.art_id = a.art_id AND LOWER(COALESCE(k.termo_original, '')) LIKE ?))"""
        )
        params.extend([like_a, like_a])

    # Camada de auditoria de acervo do periódico selecionado (acesso direto ao OJS /issue/archive + fascículos)
    if f_per != "Todos":
        p_sel = conn.execute(
            "SELECT per_id, sigla, titulo, issn_eletronico, qualis_2021_2024, url_portal, endpoint_oai, nota_cobertura "
            "FROM periodico WHERE sigla = ?",
            (f_per,),
        ).fetchone()
        if p_sel:
            arch_url = derive_ojs_archive_url(p_sel["url_portal"])
            curr_url = derive_ojs_current_url(p_sel["url_portal"])
            oai_url = derive_oai_identify_url(p_sel["endpoint_oai"])
            with st.container(border=True):
                st.markdown(
                    f"**Acervo Oficial para Auditoria — {p_sel['sigla'].upper()} ({p_sel['titulo']})** "
                    f"· ISSN-e: `{p_sel['issn_eletronico'] or '—'}` · Qualis 2021–2024: `{p_sel['qualis_2021_2024'] or '—'}`"
                )
                lk1, lk2, lk3, lk4 = st.columns(4)
                if arch_url:
                    lk1.link_button("Abrir Acervo (/issue/archive)", arch_url, width="stretch")
                if curr_url:
                    lk2.link_button("Edição Atual", curr_url, width="stretch")
                if p_sel["url_portal"]:
                    lk3.link_button("Portal do Periódico", p_sel["url_portal"], width="stretch")
                if oai_url:
                    lk4.link_button("Endpoint OAI-PMH", oai_url, width="stretch")

                fas_sql = """
                    SELECT f.fas_id, f.rotulo_original, f.ano, f.volume, f.numero,
                           COUNT(a.art_id) AS n_artigos_banco, f.url_edicao
                    FROM fasciculo f
                    LEFT JOIN artigo a ON a.fas_id = f.fas_id
                    WHERE f.per_id = ?
                """
                fas_params: list[Any] = [p_sel["per_id"]]
                if f_ano != "Todos":
                    fas_sql += " AND f.ano = ?"
                    fas_params.append(int(f_ano))
                fas_sql += " GROUP BY f.fas_id, f.rotulo_original, f.ano, f.volume, f.numero, f.url_edicao ORDER BY f.ano DESC, f.rotulo_original"
                fas_rows = conn.execute(fas_sql, fas_params).fetchall()

                with st.expander(
                    f"Fascículos no banco ({len(fas_rows)}) e confronto ao vivo com `/issue/archive`",
                    expanded=False,
                ):
                    if fas_rows:
                        st.dataframe(
                            pd.DataFrame([dict(r) for r in fas_rows]),
                            width="stretch",
                            hide_index=True,
                            column_config={
                                "url_edicao": st.column_config.LinkColumn("Volume no Portal", display_text="Abrir volume"),
                            },
                        )
                    else:
                        st.info("Nenhum fascículo encontrado para o filtro atual.")

                    if arch_url and st.button(
                        f"Confrontar ao vivo com {arch_url}",
                        key=f"t3_live_audit_{p_sel['per_id']}",
                    ):
                        with st.spinner(f"Consultando acervo de {p_sel['sigla'].upper()}..."):
                            fetched_t3 = fetch_ojs_archive_issues(arch_url, max_pages=10)
                            comp_t3 = compare_portal_issues_with_db(conn, p_sel["per_id"], fetched_t3["issues"])
                        st.session_state[f"t3_audit_{p_sel['per_id']}"] = {"fetched": fetched_t3, "comp": comp_t3}

                    t3_cached = st.session_state.get(f"t3_audit_{p_sel['per_id']}")
                    if t3_cached:
                        ft3, cp3 = t3_cached["fetched"], t3_cached["comp"]
                        if ft3["errors"]:
                            st.warning("Avisos do portal: " + " | ".join(ft3["errors"]))
                        st.caption(
                            f"Portal: {ft3['total_issues_found']} edições lidas | "
                            f"Presentes em ambos (2015–2025): {cp3['counts']['presente_em_ambos']} | "
                            f"Somente no portal: {cp3['counts']['somente_no_portal']} | "
                            f"Somente no banco: {cp3['counts']['somente_no_banco']}"
                        )
                        st.dataframe(
                            pd.DataFrame(cp3["rows"]),
                            width="stretch",
                            hide_index=True,
                            column_config={
                                "url_edicao": st.column_config.LinkColumn("Link do Fascículo", display_text="Abrir volume"),
                            },
                        )

    rows = conn.execute(
        f"""
        SELECT a.art_id, p.sigla, a.id_editorial_principal, a.ano, a.secao_original,
               a.titulo_original, a.doi_normalizado, a.n_autores_observado,
               a.elegivel_flag, a.status_validacao
        FROM artigo a
        JOIN periodico p ON p.per_id = a.per_id
        WHERE {' AND '.join(clauses)}
        ORDER BY p.per_id, a.ano DESC, a.art_id
        LIMIT 200
        """,
        params,
    ).fetchall()

    st.write(f"Exibindo **{len(rows)}** registros (máximo 200 por consulta).")
    df = pd.DataFrame([dict(r) for r in rows])
    st.dataframe(df, width="stretch", hide_index=True)

    if rows:
        art_ids = [r["art_id"] for r in rows]
        sel_art = st.selectbox("Inspecionar registro detalhado (`art_id`)", art_ids)
        art = conn.execute(
            """
            SELECT a.*, p.sigla, p.titulo AS periodico_titulo, p.url_portal,
                   f.rotulo_original AS fasciculo_rotulo, f.url_edicao AS fasciculo_url
            FROM artigo a
            JOIN periodico p ON p.per_id = a.per_id
            LEFT JOIN fasciculo f ON f.fas_id = a.fas_id
            WHERE a.art_id = ?
            """,
            (sel_art,),
        ).fetchone()
        reg_orig = conn.execute(
            "SELECT * FROM registro_editorial_original WHERE art_id = ? LIMIT 1",
            (sel_art,),
        ).fetchone()

        if art:
            a_lk1, a_lk2, a_lk3, a_lk4 = st.columns(4)
            if art["url_artigo"]:
                a_lk1.link_button("Abrir Artigo no Portal", art["url_artigo"], width="stretch")
            if art["doi_normalizado"]:
                a_lk2.link_button("Abrir DOI Oficial", f"https://doi.org/{art['doi_normalizado']}", width="stretch")
            if art["fasciculo_url"]:
                a_lk3.link_button("Abrir Fascículo do Artigo", art["fasciculo_url"], width="stretch")
            arch_art = derive_ojs_archive_url(art["url_portal"])
            if arch_art:
                a_lk4.link_button("Acervo do Periódico (/issue/archive)", arch_art, width="stretch")

        col_l, col_r = st.columns(2)
        with col_l:
            st.subheader("Registro Editorial Original (Observado)")
            if reg_orig:
                st.json(
                    {
                        "reg_ed_id": reg_orig["reg_ed_id"],
                        "id_editorial_original": reg_orig["id_editorial_original"],
                        "titulo_original": reg_orig["titulo_original"],
                        "secao_original": reg_orig["secao_original"],
                        "ano_original": reg_orig["ano_original"],
                        "doi_original": reg_orig["doi_original"],
                        "autores_texto_original": reg_orig["autores_texto_original"],
                        "kw_pt_original": reg_orig["kw_pt_original"],
                        "elegibilidade_status": reg_orig["elegibilidade_status"],
                    }
                )
        with col_r:
            st.subheader("Registro Silver Normalizado + 6 Campos Bloco II")
            if art:
                st.json(
                    {
                        "art_id": art["art_id"],
                        "periodico": f"{art['sigla'].upper()} — {art['periodico_titulo']}",
                        "titulo_normalizado": art["titulo_normalizado"],
                        "ano": art["ano"],
                        "doi_normalizado": art["doi_normalizado"],
                        "idioma_iso639_1": art["idioma_iso639_1"],
                        "em_dossie": bool(art["em_dossie"]),
                        "elegivel_flag": bool(art["elegivel_flag"]),
                        "proveniencia_bloco_ii": {
                            "fonte": art["fonte"],
                            "fonte_registro": art["fonte_registro"],
                            "data_coleta": art["data_coleta"],
                            "extracao_metodo": art["extracao_metodo"],
                            "status_validacao": art["status_validacao"],
                            "validado_por": art["validado_por"],
                        },
                    }
                )

        # Autorias e palavras-chave
        c_au, c_kw = st.columns(2)
        with c_au:
            st.markdown("**Ocorrências de Autoria e Afiliações**")
            aut_rows = conn.execute(
                """
                SELECT o.ordem, o.aut_id, o.nome_original, o.orcid_normalizado,
                       o.afiliacao_original, o.afiliacao_ausente
                FROM ocorrencia_autoria o WHERE o.art_id = ? ORDER BY o.ordem
                """,
                (sel_art,),
            ).fetchall()
            st.dataframe(pd.DataFrame([dict(r) for r in aut_rows]), width="stretch", hide_index=True)
        with c_kw:
            st.markdown("**Palavras-chave**")
            kw_rows = conn.execute(
                """
                SELECT ordem, termo_original, termo_normalizado, idioma_iso639_1,
                       flag_termo_composto, cat_id
                FROM palavra_chave WHERE art_id = ? ORDER BY ordem
                """,
                (sel_art,),
            ).fetchall()
            st.dataframe(pd.DataFrame([dict(r) for r in kw_rows]), width="stretch", hide_index=True)

        if reg_orig:
            with st.expander("Payload JSON Bruto (Camada Bronze Imutável)"):
                bruto = conn.execute(
                    "SELECT bruto_id, aba_ou_tabela, numero_linha, row_sha256, payload_json FROM bronze_registro_bruto WHERE bruto_id = ?",
                    (reg_orig["bruto_id"],),
                ).fetchone()
                if bruto:
                    st.caption(
                        f"bruto_id={bruto['bruto_id']} | aba={bruto['aba_ou_tabela']} | linha={bruto['numero_linha']} | sha256={bruto['row_sha256']}"
                    )
                    st.json(json.loads(bruto["payload_json"]))


# ---------------------------------------------------------------------------
# Tela 4 — Desambiguação de autores
# ---------------------------------------------------------------------------


def render_author_disambiguation(conn: sqlite3.Connection) -> None:
    st.header("4. Desambiguação de Autores (Curadoria Humana Multi-Evidência)")
    st.caption(
        "Regra obrigatória (§7): nunca fundir autores exclusivamente por coincidência de nome ou por recomendação "
        "de LLM. Cada fusão exige validação humana e é gravada de modo reversível em `decisao_curadoria`."
    )

    stats = conn.execute(
        """
        SELECT status, COUNT(*) AS n
        FROM candidato_reconciliacao
        WHERE tipo_reconciliacao = 'desambiguacao_autor'
        GROUP BY status
        """
    ).fetchall()
    smap = {r["status"]: r["n"] for r in stats}
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Pendentes", smap.get("pendente", 0))
    m2.metric("Aprovados", smap.get("aprovado", 0))
    m3.metric("Rejeitados", smap.get("rejeitado", 0))
    m4.metric("Adiados / Revertidos", smap.get("adiado", 0) + smap.get("revertido", 0))

    col_f1, col_f2, col_f3 = st.columns(3)
    st_filter = col_f1.selectbox("Status do candidato", ["pendente", "adiado", "aprovado", "rejeitado", "revertido"])
    regra_opts = [
        r["regra_disparo"]
        for r in conn.execute(
            "SELECT DISTINCT regra_disparo FROM candidato_reconciliacao WHERE tipo_reconciliacao = 'desambiguacao_autor' ORDER BY regra_disparo"
        ).fetchall()
    ]
    regra_filter = col_f2.selectbox("Regra de disparo", ["Todas"] + regra_opts)
    min_score = col_f3.slider("Score determinístico mínimo", 0.0, 1.0, 0.0, 0.05)

    clauses = ["tipo_reconciliacao = 'desambiguacao_autor'", "status = ?", "score_deterministico >= ?"]
    params: list[Any] = [st_filter, min_score]
    if regra_filter != "Todas":
        clauses.append("regra_disparo = ?")
        params.append(regra_filter)

    cands = conn.execute(
        f"""
        SELECT cand_id, entidade_a_id, entidade_b_id, score_deterministico,
               regra_disparo, evidencias_json, sugestao_ia_json, status
        FROM candidato_reconciliacao
        WHERE {' AND '.join(clauses)}
        ORDER BY score_deterministico DESC, cand_id
        LIMIT 100
        """,
        params,
    ).fetchall()

    if not cands:
        st.info("Nenhum candidato encontrado com os filtros atuais.")
    else:
        df_c = pd.DataFrame(
            [
                {
                    "cand_id": r["cand_id"],
                    "aut_a": r["entidade_a_id"],
                    "aut_b": r["entidade_b_id"],
                    "score": round(float(r["score_deterministico"]), 3),
                    "regra": r["regra_disparo"],
                    "tem_sugestao_ia": "Sim" if r["sugestao_ia_json"] else "Não",
                    "status": r["status"],
                }
                for r in cands
            ]
        )
        st.dataframe(df_c, width="stretch", hide_index=True)

        sel_cand = st.selectbox("Selecionar candidato para adjudicação", [r["cand_id"] for r in cands])
        crow = next(r for r in cands if r["cand_id"] == sel_cand)
        ev = json.loads(crow["evidencias_json"])

        col_ea, col_eb = st.columns(2)
        with col_ea:
            st.subheader(f"Evidências Determinísticas (score = {crow['score_deterministico']:.3f})")
            st.json(ev)
        with col_eb:
            st.subheader("Sugestão Semântica Auxiliar (Somente Leitura)")
            if crow["sugestao_ia_json"]:
                st.json(json.loads(crow["sugestao_ia_json"]))
            else:
                st.caption("Nenhuma sugestão IA registrada para este candidato.")

        with st.form("form_dec_autor"):
            rev_nome = st.text_input("Responsável pela curadoria", value="pesquisador")
            just = st.text_area("Justificativa fundamentada nas evidências", value="")
            fonte_ev = st.text_input("Fonte / Evidência externa (ex.: URL ORCID / Lattes)", value="")
            b1, b2, b3 = st.columns(3)
            act_ap = b1.form_submit_button("Aprovar fusão (B → A)", type="primary")
            act_rj = b2.form_submit_button("Rejeitar (autores distintos)")
            act_ad = b3.form_submit_button("Adiar decisão")

            chosen = "aprovado" if act_ap else ("rejeitado" if act_rj else ("adiado" if act_ad else None))
            if chosen:
                if not just.strip():
                    st.error("A justificativa é obrigatória para registrar a decisão de curadoria.")
                else:
                    dec_id = apply_candidate_decision(
                        conn,
                        sel_cand,
                        chosen,
                        justificativa=just.strip(),
                        responsavel=rev_nome.strip() or "pesquisador",
                        evidencia_fonte=fonte_ev.strip() or None,
                    )
                    st.success(f"Decisão `{dec_id}` gravada ({chosen}). Reversível na tela 9.")
                    st.rerun()

    st.divider()
    if st.button("Reexecutar detecção determinística de candidatos de autores"):
        cfg = load_config()
        run_id = start_run(conn, stage="disambiguate", config_hash=cfg.config_hash, notes="ui_author_disambig")
        try:
            res = run_author_disambiguation(conn, run_id)
            finish_run(conn, run_id, status="completed", summary=res)
            st.success("Desambiguação determinística concluída.")
            st.json(res)
        except Exception as exc:
            finish_run(conn, run_id, status="failed", notes=str(exc))
            st.error(f"Erro: {exc}")


# ---------------------------------------------------------------------------
# Tela 5 — Reconciliação institucional
# ---------------------------------------------------------------------------


def render_institutional_reconciliation(conn: sqlite3.Connection) -> None:
    st.header("5. Reconciliação Institucional & OpenRefine")
    st.caption(
        "Afiliações são vinculadas à ocorrência de autoria (`ocorrencia_instituicao`), admitindo múltiplos vínculos "
        "e marcando vínculos discentes sem apagá-los."
    )

    tab_cand, tab_disc, tab_or, tab_ia = st.tabs(
        ["Candidatos Institucionais", "Vínculos Discentes", "Integração OpenRefine", "Assistência Semântica (Ollama)"]
    )

    with tab_cand:
        st_f = st.selectbox("Status", ["pendente", "aprovado", "rejeitado", "adiado", "revertido"], key="ins_st")
        cands = conn.execute(
            """
            SELECT cand_id, entidade_a_id, entidade_b_id, score_deterministico,
                   regra_disparo, evidencias_json, sugestao_ia_json, status
            FROM candidato_reconciliacao
            WHERE tipo_reconciliacao = 'reconciliacao_instituicao' AND status = ?
            ORDER BY score_deterministico DESC, cand_id
            LIMIT 100
            """,
            (st_f,),
        ).fetchall()
        if not cands:
            st.info("Nenhum candidato institucional encontrado para o status selecionado.")
        else:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "cand_id": r["cand_id"],
                            "ins_a": r["entidade_a_id"],
                            "ins_b": r["entidade_b_id"],
                            "score": round(float(r["score_deterministico"]), 3),
                            "regra": r["regra_disparo"],
                            "sugestao_ia": "Sim" if r["sugestao_ia_json"] else "Não",
                        }
                        for r in cands
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
            sel = st.selectbox("Candidato institucional", [r["cand_id"] for r in cands], key="sel_ins_cand")
            crow = next(r for r in cands if r["cand_id"] == sel)
            c1, c2 = st.columns(2)
            c1.json(json.loads(crow["evidencias_json"]))
            if crow["sugestao_ia_json"]:
                c2.json(json.loads(crow["sugestao_ia_json"]))
            else:
                c2.caption("Sem sugestão semântica registrada.")

            with st.form("form_dec_ins"):
                rev = st.text_input("Responsável", value="pesquisador")
                just = st.text_area("Justificativa", value="")
                b1, b2, b3 = st.columns(3)
                ap = b1.form_submit_button("Aprovar fusão institucional (B → A)", type="primary")
                rj = b2.form_submit_button("Rejeitar (instituições distintas)")
                ad = b3.form_submit_button("Adiar")
                chosen = "aprovado" if ap else ("rejeitado" if rj else ("adiado" if ad else None))
                if chosen:
                    if not just.strip():
                        st.error("Informe a justificativa.")
                    else:
                        dec_id = apply_candidate_decision(
                            conn, sel, chosen, justificativa=just.strip(), responsavel=rev.strip() or "pesquisador"
                        )
                        st.success(f"Decisão `{dec_id}` gravada ({chosen}).")
                        st.rerun()

    with tab_disc:
        disc_rows = conn.execute(
            """
            SELECT oi.oco_ins_id, p.sigla, a.ano, o.nome_original,
                   oi.afiliacao_segmento_original, oi.afiliacao_normalizada
            FROM ocorrencia_instituicao oi
            JOIN ocorrencia_autoria o ON o.oco_id = oi.oco_id
            JOIN artigo a ON a.art_id = o.art_id
            JOIN periodico p ON p.per_id = a.per_id
            WHERE oi.eh_vinculo_discente = 1
            ORDER BY p.sigla, a.ano DESC
            LIMIT 300
            """
        ).fetchall()
        st.write(f"Vínculos discentes sinalizados (`eh_vinculo_discente = 1`): **{len(disc_rows)}**")
        st.dataframe(pd.DataFrame([dict(r) for r in disc_rows]), width="stretch", hide_index=True)

    with tab_or:
        st.subheader("Exportação e Importação Bidirecional com OpenRefine")
        if st.button("Exportar tabelas CSV para OpenRefine (`data/openrefine/`)"):
            res_or = export_openrefine_tables(conn, Path("data/openrefine"))
            st.success("Arquivos OpenRefine exportados com IDs internos estáveis.")
            st.json(res_or)

        col_up1, col_up2 = st.columns(2)
        with col_up1:
            st.markdown("**Importar CSV reconciliado de instituições**")
            up_csv = st.file_uploader("Selecione `openrefine_instituicoes.csv` curado", type=["csv"], key="or_csv_up")
            rev_or = st.text_input("Responsável OpenRefine", value="pesquisador", key="or_rev_csv")
            if up_csv is not None and st.button("Importar CSV de Instituições"):
                with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tf:
                    tf.write(up_csv.getvalue())
                    tmp_path = Path(tf.name)
                try:
                    imp_res = import_openrefine_institutions_csv(conn, tmp_path, responsavel=rev_or.strip() or "pesquisador")
                    st.success(f"Importado! Atualizados: {imp_res['updated']} | Ignorados: {imp_res['skipped']}")
                finally:
                    tmp_path.unlink(missing_ok=True)

        with col_up2:
            st.markdown("**Importar Histórico JSON de Operações do OpenRefine**")
            up_json = st.file_uploader("Selecione JSON de operações (Undo/Redo → Extract)", type=["json"], key="or_json_up")
            proj_name = st.text_input("Nome do projeto OpenRefine", value="PBL3_Instituicoes")
            alvo = st.selectbox("Entidade alvo", ["instituicao", "autor", "palavra_chave", "categoria"])
            if up_json is not None and st.button("Registrar Histórico JSON"):
                with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as tf:
                    tf.write(up_json.getvalue())
                    tmp_path = Path(tf.name)
                try:
                    h_res = import_openrefine_history(conn, proj_name, alvo, tmp_path, responsavel=rev_or.strip() or "pesquisador")
                    st.success(f"Histórico registrado: `{h_res['or_id']}` ({h_res['operacoes_count']} operações).")
                finally:
                    tmp_path.unlink(missing_ok=True)

    with tab_ia:
        st.subheader("Assistência Semântica Local (Ollama — somente sugestão)")
        cfg_ol = load_ollama_config()
        client = LocalOllamaClient(cfg_ol)
        if st.button("Verificar memória (sem swap) e servidor Ollama"):
            st.json(client.check_health())

        lim_ia = st.number_input("Limite de candidatos por lote", min_value=1, max_value=50, value=5)
        if st.button("Gerar sugestões IA para instituições pendentes"):
            res_ia = assist_pending_candidates(conn, client, tipo_reconciliacao="reconciliacao_instituicao", limit=int(lim_ia))
            if res_ia["interrompido_memoria"]:
                st.warning(f"Interrupção segura por memória (sem swap): {res_ia['motivo_interrupcao']}")
            else:
                st.success(f"Processados: {res_ia['processados']} | Válidos JSON: {res_ia['validos_schema']} | Cache hits: {res_ia['cache_hits']}")
            st.json(res_ia)


# ---------------------------------------------------------------------------
# Tela 6 — Curadoria temática
# ---------------------------------------------------------------------------


def render_thematic_curation(conn: sqlite3.Connection) -> None:
    st.header("6. Curadoria Temática (Vocabulário Controlado e Termos)")
    st.caption(
        "Gestão de categorias temáticas (`categoria_tematica`), associação auditável de termos de autoridade "
        "e preservação integral de termos compostos (`flag_termo_composto = 1`)."
    )

    tab_cat, tab_map, tab_eq, tab_comp = st.tabs(
        ["Categorias Temáticas", "Mapear Termos → Categoria", "Equivalências Terminológicas", "Termos Compostos Preservados"]
    )

    with tab_cat:
        cats = conn.execute(
            """
            SELECT c.cat_id, c.rotulo, c.definicao, c.vocabulario_versao, c.aprovada_por,
                   (SELECT COUNT(*) FROM termo_autoridade t WHERE t.cat_id = c.cat_id) AS n_termos
            FROM categoria_tematica c
            ORDER BY c.rotulo
            """
        ).fetchall()
        st.dataframe(pd.DataFrame([dict(r) for r in cats]), width="stretch", hide_index=True)

        with st.form("form_new_cat"):
            st.subheader("Cadastrar Nova Categoria Temática")
            rot = st.text_input("Rótulo da categoria (ex.: Organização do Conhecimento)")
            defn = st.text_area("Definição / Escopo da categoria")
            resp = st.text_input("Aprovada por", value="pesquisador")
            if st.form_submit_button("Criar categoria", type="primary"):
                try:
                    cid = create_thematic_category(conn, rot, defn, responsavel=resp.strip() or "pesquisador")
                    st.success(f"Categoria `{cid}` criada e registrada em `decisao_curadoria`.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    with tab_map:
        q_term = st.text_input("Filtrar termo normalizado", value="", key="q_term_map")
        terms = conn.execute(
            """
            SELECT t.termo_aut_id, t.termo_normalizado, t.idioma_canonico, t.cat_id,
                   COALESCE(c.rotulo, '—') AS categoria_atual, t.status_curadoria,
                   COUNT(k.pal_id) AS freq_ocorrencias
            FROM termo_autoridade t
            LEFT JOIN categoria_tematica c ON c.cat_id = t.cat_id
            LEFT JOIN palavra_chave k ON k.termo_aut_id = t.termo_aut_id
            WHERE t.termo_normalizado LIKE ?
            GROUP BY t.termo_aut_id, c.rotulo
            ORDER BY freq_ocorrencias DESC, t.termo_normalizado
            LIMIT 100
            """,
            (f"%{q_term.strip()}%",),
        ).fetchall()
        st.dataframe(pd.DataFrame([dict(r) for r in terms]), width="stretch", hide_index=True)

        cats_all = conn.execute("SELECT cat_id, rotulo FROM categoria_tematica WHERE ativa = 1 ORDER BY rotulo").fetchall()
        if terms and cats_all:
            with st.form("form_map_term"):
                t_sel = st.selectbox(
                    "Termo de autoridade",
                    [r["termo_aut_id"] for r in terms],
                    format_func=lambda tid: next(f"{r['termo_normalizado']} ({r['freq_ocorrencias']}x)" for r in terms if r["termo_aut_id"] == tid),
                )
                c_sel = st.selectbox(
                    "Categoria temática",
                    [r["cat_id"] for r in cats_all],
                    format_func=lambda cid: next(r["rotulo"] for r in cats_all if r["cat_id"] == cid),
                )
                resp_m = st.text_input("Responsável", value="pesquisador")
                just_m = st.text_input("Justificativa", value="Mapeamento temático manual")
                if st.form_submit_button("Associar termo à categoria", type="primary"):
                    dec_id = assign_term_category(conn, t_sel, c_sel, resp_m.strip() or "pesquisador", just_m)
                    st.success(f"Termo classificado! Decisão `{dec_id}` registrada.")
                    st.rerun()
        elif not cats_all:
            st.info("Cadastre ao menos uma categoria na aba 'Categorias Temáticas' para classificar termos.")

    with tab_eq:
        eq_rows = conn.execute(
            """
            SELECT cand_id, entidade_a_id, entidade_b_id, score_deterministico,
                   regra_disparo, evidencias_json, status
            FROM candidato_reconciliacao
            WHERE tipo_reconciliacao = 'equivalencia_termo' AND status = 'pendente'
            ORDER BY score_deterministico DESC, cand_id
            LIMIT 100
            """
        ).fetchall()
        if not eq_rows:
            st.info("Nenhum candidato pendente de equivalência terminológica.")
        else:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "cand_id": r["cand_id"],
                            "termo_a": json.loads(r["evidencias_json"]).get("termo_a"),
                            "termo_b": json.loads(r["evidencias_json"]).get("termo_b"),
                            "score": round(float(r["score_deterministico"]), 3),
                            "regra": r["regra_disparo"],
                        }
                        for r in eq_rows
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
            sel_eq = st.selectbox("Candidato de equivalência", [r["cand_id"] for r in eq_rows])
            with st.form("form_dec_eq"):
                rev_e = st.text_input("Responsável", value="pesquisador")
                just_e = st.text_input("Justificativa", value="")
                b1, b2, b3 = st.columns(3)
                ap = b1.form_submit_button("Aprovar equivalência", type="primary")
                rj = b2.form_submit_button("Rejeitar")
                ad = b3.form_submit_button("Adiar")
                ch = "aprovado" if ap else ("rejeitado" if rj else ("adiado" if ad else None))
                if ch:
                    if not just_e.strip():
                        st.error("Informe a justificativa.")
                    else:
                        apply_candidate_decision(conn, sel_eq, ch, just_e.strip(), rev_e.strip() or "pesquisador")
                        st.success("Decisão terminológica registrada.")
                        st.rerun()

    with tab_comp:
        comp_rows = conn.execute(
            """
            SELECT k.pal_id, p.sigla, a.ano, k.termo_original, k.termo_normalizado, k.idioma_iso639_1
            FROM palavra_chave k
            JOIN artigo a ON a.art_id = k.art_id
            JOIN periodico p ON p.per_id = a.per_id
            WHERE k.flag_termo_composto = 1
            ORDER BY p.sigla, a.ano DESC
            LIMIT 300
            """
        ).fetchall()
        st.write(f"Termos compostos preservados sem cisão automática (`flag_termo_composto = 1`): **{len(comp_rows)}** (amostra até 300)")
        st.dataframe(pd.DataFrame([dict(r) for r in comp_rows]), width="stretch", hide_index=True)
