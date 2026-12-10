"""Tela 11 — Estúdio Nativo de Curadoria em Lote & Reconciliação Externa (Python).

Substitui/complementa o fluxo OpenRefine dentro do próprio ScientiaGraph:
- Clustering estilo OpenRefine (Key Collision Fingerprint, N-Gram Fingerprint, RapidFuzz).
- Transformações em lote com facetas e pré-visualização (palavras-chave compostas, seções fronteiriças,
  limpeza tipográfica de autores sem fusão automática).
- Reconciliação externa com cache local SHA-256: ROR API v2, ORCID Public API v3, Crossref e OpenAlex.
- Exportação de histórico JSON reproduzível de cada passo + reversibilidade integral na Tela 9.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from scientiagraph.silver.batch_studio import (
    apply_author_typography_batch,
    apply_borderline_section_decision,
    apply_compound_keyword_split_batch,
    apply_institution_cluster_merge,
    apply_keyword_cluster_merge,
    cluster_institutions,
    cluster_keywords,
    export_consolidated_batch_history_json,
    list_borderline_sections_summary,
    preview_author_typography_cleanup,
    preview_compound_keywords_split,
)
from scientiagraph.silver.external_reconciler import (
    apply_article_external_enrichment,
    apply_orcid_val008_resolution,
    apply_ror_enrichment_to_institution,
    enrich_article_crossref,
    enrich_article_openalex,
    ensure_external_cache_table,
    lookup_orcid_public,
    reconcile_institution_ror,
)


def render_batch_studio(conn: sqlite3.Connection) -> None:
    ensure_external_cache_table(conn)
    st.header("11. Estúdio de Curadoria em Lote & Reconciliação Externa")
    st.caption(
        "Clustering estilo OpenRefine (Fingerprint, N-Gram, RapidFuzz), transformações em lote com facetas, "
        "reconciliação externa com cache SHA-256 (ROR, ORCID, Crossref, OpenAlex) e histórico JSON reproduzível. "
        "Todas as ações preservam os originais e são 100% reversíveis na Tela 9."
    )

    tab_ins, tab_kw, tab_sec, tab_ror, tab_ext, tab_hist = st.tabs(
        [
            "Clustering Instituições",
            "Clustering & Split Palavras-chave",
            "Seções Fronteiriças & Tipografia Autores",
            "Reconciliação ROR (Instituições)",
            "ORCID (VAL-008) / Crossref / OpenAlex",
            "Histórico JSON Reproduzível",
        ]
    )

    # ------------------------------------------------------------------
    # Aba 1: Clustering de Instituições (linhas expansíveis com controle variante a variante)
    # ------------------------------------------------------------------
    with tab_ins:
        c1, c2, c3, c4 = st.columns([2, 1, 1, 1.5])
        meth_ins = c1.selectbox(
            "Algoritmo de clustering",
            ["fingerprint", "ngram_2", "rapidfuzz"],
            format_func=lambda m: {
                "fingerprint": "Key Collision — Fingerprint (OpenRefine)",
                "ngram_2": "Key Collision — 2-Gram Fingerprint (OpenRefine)",
                "rapidfuzz": "Nearest Neighbor — RapidFuzz (Levenshtein/Token Sort)",
            }[m],
            key="st_ins_meth",
        )
        thr_ins = c2.slider("Limiar RapidFuzz (%)", 80.0, 99.0, 91.0, 1.0, key="st_ins_thr")
        min_occ_ins = c3.number_input("Ocorr. mín.", 1, 50, 1, key="st_ins_min")
        q_ins = c4.text_input("Filtrar cluster por texto", value="", key="st_ins_q")

        clusters_i = cluster_institutions(conn, method=meth_ins, threshold=thr_ins, min_count=int(min_occ_ins))
        if q_ins.strip():
            ql = q_ins.strip().lower()
            clusters_i = [
                c
                for c in clusters_i
                if ql in c["sugestao_canonico_label"].lower()
                or any(ql in m["label"].lower() for m in c["membros"])
            ]

        st.write(
            f"Clusters multi-variante detectados: **{len(clusters_i)}** "
            "— clique em qualquer linha abaixo para expandir as variantes uma a uma, desmarcar falsos positivos e fundir."
        )

        if not clusters_i:
            st.info("Nenhum cluster institucional encontrado com os parâmetros atuais.")
        else:
            page_size = 15
            total_pages = max(1, (len(clusters_i) + page_size - 1) // page_size)
            col_pg, col_rev = st.columns([1, 2])
            page_num = col_pg.number_input("Página", min_value=1, max_value=total_pages, value=1, key="st_ins_page")
            resp_global_i = col_rev.text_input("Responsável pelas fusões institucionais", value="pesquisador", key="st_ins_resp_g")
            start = (int(page_num) - 1) * page_size
            end = min(len(clusters_i), start + page_size)
            st.caption(f"Exibindo clusters #{start} a #{end - 1} (página {page_num} de {total_pages})")

            for idx in range(start, end):
                cl = clusters_i[idx]
                header_label = (
                    f"#{idx}  |  {cl['sugestao_canonico_label']}  —  "
                    f"{cl['n_variantes']} variantes · {cl['total_ocorrencias']} ocorrências"
                )
                with st.expander(header_label, expanded=False):
                    df_mem = pd.DataFrame(
                        [
                            {
                                "incluir_na_fusao": True,
                                "ins_id": m["id"],
                                "variante": m["label"],
                                "ocorrencias": m["count"],
                                "sigla": m.get("sigla") or "",
                                "ror_id": m.get("ror_id") or "",
                                "pais": m.get("pais") or "",
                            }
                            for m in cl["membros"]
                        ]
                    )
                    edited = st.data_editor(
                        df_mem,
                        width="stretch",
                        hide_index=True,
                        disabled=["ins_id", "variante", "ocorrencias", "sigla", "ror_id", "pais"],
                        key=f"ed_ins_{meth_ins}_{idx}_{cl['sugestao_canonico_id']}",
                    )
                    selected_rows = edited[edited["incluir_na_fusao"] == True]  # noqa: E712
                    sel_ids = selected_rows["ins_id"].tolist()

                    with st.form(key=f"frm_ins_{meth_ins}_{idx}_{cl['sugestao_canonico_id']}"):
                        f1, f2 = st.columns([2, 1])
                        new_name = f1.text_input("Nome canônico final", value=cl["sugestao_canonico_label"])
                        canon_choice = f2.selectbox(
                            "ID canônico de destino",
                            sel_ids if sel_ids else [cl["sugestao_canonico_id"]],
                        )
                        fa, fb, fc = st.columns(3)
                        sigla_in = fa.text_input("Sigla (opcional)", value=cl["membros"][0].get("sigla") or "")
                        ror_in = fb.text_input("ROR ID (opcional)", value=cl["membros"][0].get("ror_id") or "")
                        pais_in = fc.text_input("País (opcional)", value=cl["membros"][0].get("pais") or "")
                        just_i = st.text_input(
                            "Justificativa",
                            value=f"Fusão de cluster institucional ({meth_ins}) revisada variante a variante",
                        )
                        if st.form_submit_button(
                            f"Aprovar e fundir {len(sel_ids)} variantes selecionadas",
                            type="primary",
                        ):
                            if len(sel_ids) < 2:
                                st.warning("Selecione pelo menos 2 variantes para fundir.")
                            else:
                                res = apply_institution_cluster_merge(
                                    conn,
                                    canonical_ins_id=canon_choice,
                                    merge_ins_ids=sel_ids,
                                    new_canonical_name=new_name,
                                    sigla=sigla_in or None,
                                    ror_id=ror_in or None,
                                    pais=pais_in or None,
                                    responsavel=resp_global_i.strip() or "pesquisador",
                                    justificativa=just_i.strip() or "Fusão de cluster institucional",
                                )
                                st.success(
                                    f"Cluster #{idx} fundido! {res['merged_count']} variantes unificadas "
                                    f"({res['reassigned_occurrences']} ocorrências). Decisão `{res['decisao_id']}`."
                                )
                                st.rerun()

    # ------------------------------------------------------------------
    # Aba 2: Clustering & Split de Palavras-chave (linhas expansíveis)
    # ------------------------------------------------------------------
    with tab_kw:
        st.subheader("A) Clustering de Variantes Terminológicas")
        ck1, ck2, ck3, ck4 = st.columns([2, 1, 1, 1.5])
        meth_kw = ck1.selectbox("Algoritmo", ["fingerprint", "ngram_2", "rapidfuzz"], key="st_kw_meth")
        thr_kw = ck2.slider("Limiar RapidFuzz (%)", 85.0, 99.0, 93.0, 1.0, key="st_kw_thr")
        min_kw = ck3.number_input("Freq. mín.", 1, 50, 2, key="st_kw_min")
        q_kw = ck4.text_input("Filtrar termo", value="", key="st_kw_q")

        clusters_k = cluster_keywords(conn, method=meth_kw, threshold=thr_kw, min_count=int(min_kw))
        if q_kw.strip():
            qlk = q_kw.strip().lower()
            clusters_k = [
                c
                for c in clusters_k
                if qlk in c["sugestao_canonico_label"].lower()
                or any(qlk in m["label"].lower() for m in c["membros"])
            ]

        st.write(
            f"Clusters terminológicos detectados: **{len(clusters_k)}** "
            "— clique em qualquer linha para expandir as variantes uma a uma."
        )
        if clusters_k:
            k_page_size = 15
            k_total_pages = max(1, (len(clusters_k) + k_page_size - 1) // k_page_size)
            ck_pg, ck_rev = st.columns([1, 2])
            k_page = ck_pg.number_input("Página (termos)", min_value=1, max_value=k_total_pages, value=1, key="st_kw_page")
            resp_global_k = ck_rev.text_input("Responsável (termos)", value="pesquisador", key="st_kw_resp_g")
            k_start = (int(k_page) - 1) * k_page_size
            k_end = min(len(clusters_k), k_start + k_page_size)

            for idx in range(k_start, k_end):
                clk = clusters_k[idx]
                k_hdr = (
                    f"#{idx}  |  {clk['sugestao_canonico_label']}  —  "
                    f"{clk['n_variantes']} variantes · {clk['total_ocorrencias']} ocorrências"
                )
                with st.expander(k_hdr, expanded=False):
                    df_kmem = pd.DataFrame(
                        [
                            {
                                "incluir_na_fusao": True,
                                "termo_aut_id": m["id"],
                                "variante": m["label"],
                                "ocorrencias": m["count"],
                                "idioma": m.get("idioma") or "",
                                "cat_id": m.get("cat_id") or "",
                            }
                            for m in clk["membros"]
                        ]
                    )
                    edited_k = st.data_editor(
                        df_kmem,
                        width="stretch",
                        hide_index=True,
                        disabled=["termo_aut_id", "variante", "ocorrencias", "idioma", "cat_id"],
                        key=f"ed_kw_{meth_kw}_{idx}_{clk['sugestao_canonico_id']}",
                    )
                    sel_k_ids = edited_k[edited_k["incluir_na_fusao"] == True]["termo_aut_id"].tolist()  # noqa: E712

                    with st.form(key=f"frm_kw_{meth_kw}_{idx}_{clk['sugestao_canonico_id']}"):
                        kf1, kf2 = st.columns([2, 1])
                        new_kw = kf1.text_input("Termo normalizado canônico", value=clk["sugestao_canonico_label"])
                        canon_k_choice = kf2.selectbox(
                            "ID canônico de destino",
                            sel_k_ids if sel_k_ids else [clk["sugestao_canonico_id"]],
                        )
                        just_k = st.text_input("Justificativa", value=f"Unificação terminológica ({meth_kw}) revisada variante a variante")
                        if st.form_submit_button(
                            f"Fundir {len(sel_k_ids)} variantes selecionadas",
                            type="primary",
                        ):
                            if len(sel_k_ids) < 2:
                                st.warning("Selecione pelo menos 2 variantes para fundir.")
                            else:
                                res_k = apply_keyword_cluster_merge(
                                    conn,
                                    canonical_termo_id=canon_k_choice,
                                    merge_termo_ids=sel_k_ids,
                                    new_termo_norm=new_kw,
                                    responsavel=resp_global_k.strip() or "pesquisador",
                                    justificativa=just_k.strip() or "Fusão terminológica",
                                )
                                st.success(
                                    f"Cluster #{idx} unificado! Decisão `{res_k['decisao_id']}` ({res_k['reassigned_occurrences']} ocorrências)."
                                )
                                st.rerun()

        st.divider()
        st.subheader("B) Segmentação Controlada de Palavras-chave Compostas (`VAL-012`)")
        siglas = ["Todos"] + [r["sigla"] for r in conn.execute("SELECT sigla FROM periodico ORDER BY per_id").fetchall()]
        cs1, cs2 = st.columns(2)
        f_per_kw = cs1.selectbox("Faceta por periódico", siglas, key="st_split_per")
        lim_split = cs2.number_input("Tamanho do lote", 10, 500, 50, step=10, key="st_split_lim")

        prev_split = preview_compound_keywords_split(conn, sigla=f_per_kw, limit=int(lim_split))
        st.write(f"Pré-visualização de **{len(prev_split)}** termos compostos segmentáveis neste lote (preserva `termo_original` intacto):")
        if prev_split:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "pal_id": p["pal_id"],
                            "periodico": p["sigla"],
                            "ano": p["ano"],
                            "termo_original": p["termo_original"],
                            "tokens_derivados": " | ".join(p["tokens_sugeridos"]),
                            "n_tokens": p["n_tokens"],
                        }
                        for p in prev_split
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
            with st.form("form_split_kw_batch"):
                resp_sp = st.text_input("Responsável", value="pesquisador")
                just_sp = st.text_input("Justificativa", value=f"Split controlado de termos compostos (lote periódico={f_per_kw})")
                if st.form_submit_button(f"Aplicar split controlado nos {len(prev_split)} registros deste lote", type="primary"):
                    res_sp = apply_compound_keyword_split_batch(
                        conn,
                        pal_ids=[p["pal_id"] for p in prev_split],
                        responsavel=resp_sp.strip() or "pesquisador",
                        justificativa=just_sp.strip(),
                    )
                    st.success(
                        f"Split concluído! {res_sp['parents_split']} compostos segmentados em {res_sp['tokens_inserted']} termos derivados. "
                        f"Decisão `{res_sp['decisao_id']}` (reversível na Tela 9)."
                    )
                    st.rerun()

    # ------------------------------------------------------------------
    # Aba 3: Seções Fronteiriças (VAL-011) & Limpeza Tipográfica de Autores
    # ------------------------------------------------------------------
    with tab_sec:
        st.subheader("A) Decisão em Lote de Seções Fronteiriças (`VAL-011`)")
        sec_rows = list_borderline_sections_summary(conn)
        if not sec_rows:
            st.info("Nenhuma seção fronteiriça pendente.")
        else:
            st.dataframe(pd.DataFrame(sec_rows), width="stretch", hide_index=True)
            sel_s_idx = st.selectbox(
                "Selecionar grupo (Periódico :: Seção)",
                list(range(len(sec_rows))),
                format_func=lambda i: f"{sec_rows[i]['sigla'].upper()} :: {sec_rows[i]['secao_original']} ({sec_rows[i]['n_artigos']} artigos, VAL-011 abertos={sec_rows[i]['val011_abertos']})",
            )
            chosen_sec = sec_rows[sel_s_idx]
            with st.form("form_sec_batch"):
                resp_s = st.text_input("Responsável", value="pesquisador")
                just_s = st.text_input("Justificativa metodológica", value="")
                b1, b2 = st.columns(2)
                btn_inc = b1.form_submit_button("Manter TODOS elegíveis (incluir no corpus)", type="primary")
                btn_exc = b2.form_submit_button("Marcar TODOS inelegíveis (excluir do Gold)")
                if btn_inc or btn_exc:
                    if not just_s.strip():
                        st.error("Informe a justificativa metodológica.")
                    else:
                        res_s = apply_borderline_section_decision(
                            conn,
                            sigla=chosen_sec["sigla"],
                            secao_original=chosen_sec["secao_original"],
                            eligible=bool(btn_inc),
                            responsavel=resp_s.strip() or "pesquisador",
                            justificativa=just_s.strip(),
                        )
                        st.success(f"Decisão em lote aplicada em {res_s['updated_articles']} artigos! Decisão `{res_s['decisao_id']}`.")
                        st.rerun()

        st.divider()
        st.subheader("B) Limpeza Tipográfica de Nomes Canônicos de Autores (SEM fusão de autores)")
        st.caption("Corrige apenas espaços duplos, CAIXA ALTA e inversão 'Sobrenome, Nome'. Preserva `nome_original` e nunca funde homônimos (§7).")
        typo_rows = preview_author_typography_cleanup(conn, limit=200)
        st.write(f"Nomes com ajuste tipográfico sugerido: **{len(typo_rows)}**")
        if typo_rows:
            st.dataframe(pd.DataFrame(typo_rows), width="stretch", hide_index=True)
            with st.form("form_typo_batch"):
                resp_t = st.text_input("Responsável", value="pesquisador")
                just_t = st.text_input("Justificativa", value="Limpeza tipográfica em lote (espaços duplos / caixa / inversão vírgula)")
                if st.form_submit_button(f"Aplicar limpeza tipográfica nos {len(typo_rows)} autores", type="primary"):
                    res_t = apply_author_typography_batch(
                        conn,
                        updates=[(r["aut_id"], r["nome_sugerido"]) for r in typo_rows],
                        responsavel=resp_t.strip() or "pesquisador",
                        justificativa=just_t.strip(),
                    )
                    st.success(f"Tipografia padronizada em {res_t['updated_authors']} autores! Decisão `{res_t['decisao_id']}`.")
                    st.rerun()

    # ------------------------------------------------------------------
    # Aba 4: Reconciliação Externa — ROR API v2 (Instituições)
    # ------------------------------------------------------------------
    with tab_ror:
        st.subheader("Reconciliação Institucional via ROR API v2 (com cache local SHA-256)")
        st.caption("Consulta a API pública do Research Organization Registry (https://api.ror.org) e exige sua confirmação antes de gravar.")

        top_ins = conn.execute(
            """
            SELECT i.ins_id, i.nome_canonico, i.sigla, i.ror_id, COUNT(oi.oco_ins_id) AS n_ocorrencias
            FROM instituicao i
            LEFT JOIN ocorrencia_instituicao oi ON oi.ins_id = i.ins_id
            WHERE i.ativo = 1 AND i.ror_id IS NULL
            GROUP BY i.ins_id
            ORDER BY n_ocorrencias DESC, i.nome_canonico
            LIMIT 80
            """
        ).fetchall()
        st.write(f"Exibindo top **{len(top_ins)}** instituições ativas ainda sem `ror_id`:")
        if top_ins:
            sel_ins_ror = st.selectbox(
                "Instituição para consultar no ROR",
                [r["ins_id"] for r in top_ins],
                format_func=lambda iid: next(f"{r['nome_canonico']} ({r['n_ocorrencias']} ocorr.)" for r in top_ins if r["ins_id"] == iid),
            )
            chosen_i = next(r for r in top_ins if r["ins_id"] == sel_ins_ror)
            q_override = st.text_input("String de busca na ROR API v2", value=chosen_i["nome_canonico"])
            if st.button("Consultar ROR API v2", type="primary"):
                ror_res = reconcile_institution_ror(conn, q_override)
                st.session_state["last_ror_res"] = {"ins_id": sel_ins_ror, "res": ror_res}

            last_ror = st.session_state.get("last_ror_res")
            if last_ror and last_ror["ins_id"] == sel_ins_ror:
                rres = last_ror["res"]
                if rres.get("erro"):
                    st.error(f"Erro na consulta ROR: {rres['erro']}")
                elif not rres.get("candidatos"):
                    st.warning("Nenhum candidato retornado pela ROR API.")
                else:
                    st.caption(f"Cache hit: `{rres['cache_hit']}` | URL: `{rres['url']}`")
                    st.dataframe(pd.DataFrame(rres["candidatos"]), width="stretch", hide_index=True)
                    best = rres["candidatos"][0]
                    with st.form("form_apply_ror"):
                        f_ror = st.text_input("ROR ID selecionado", value=best.get("ror_id") or "")
                        f_nom = st.text_input("Nome canônico", value=best.get("nome_canonico") or chosen_i["nome_canonico"])
                        f_sig = st.text_input("Sigla", value=best.get("sigla") or "")
                        f_pai = st.text_input("País", value=best.get("pais") or "")
                        f_resp = st.text_input("Responsável", value="pesquisador")
                        if st.form_submit_button("Confirmar e aplicar ROR nesta instituição", type="primary"):
                            out_r = apply_ror_enrichment_to_institution(
                                conn,
                                ins_id=sel_ins_ror,
                                ror_id=f_ror,
                                nome_canonico=f_nom,
                                sigla=f_sig or None,
                                pais=f_pai or None,
                                responsavel=f_resp.strip() or "pesquisador",
                            )
                            st.success(f"ROR aplicado! Decisão `{out_r['decisao_id']}`.")
                            st.rerun()

    # ------------------------------------------------------------------
    # Aba 5: ORCID Public API (VAL-008) / Crossref / OpenAlex
    # ------------------------------------------------------------------
    with tab_ext:
        st.subheader("A) Resolução Documentada de Conflitos ORCID (`VAL-008`) via ORCID Public API")
        val008 = conn.execute(
            """
            SELECT v.achado_id, p.sigla, a.art_id, a.id_editorial_principal, a.ano, a.titulo_original, v.valor_observado
            FROM achado_validacao v
            JOIN artigo a ON a.art_id = v.entidade_id
            JOIN periodico p ON p.per_id = a.per_id
            WHERE v.regra_codigo = 'VAL-008' AND v.status_resolucao = 'aberto'
            ORDER BY p.sigla, a.id_editorial_principal
            """
        ).fetchall()
        if not val008:
            st.success("Nenhum conflito crítico `VAL-008` em aberto!")
        else:
            sel_v8 = st.selectbox(
                "Selecionar conflito VAL-008 aberto",
                list(range(len(val008))),
                format_func=lambda i: f"{val008[i]['sigla'].upper()} — {val008[i]['id_editorial_principal']} ({val008[i]['ano']}) | {val008[i]['valor_observado']}",
            )
            vrow = val008[sel_v8]
            orcid_val = (vrow["valor_observado"] or "").split("->")[0].strip()
            ocos = conn.execute(
                "SELECT oco_id, ordem, nome_original, afiliacao_original, orcid_original, fonte_orcid FROM ocorrencia_autoria WHERE art_id = ? AND orcid_normalizado = ? ORDER BY ordem",
                (vrow["art_id"], orcid_val),
            ).fetchall()
            st.dataframe(pd.DataFrame([dict(o) for o in ocos]), width="stretch", hide_index=True)

            if st.button(f"Consultar titular oficial de {orcid_val} na ORCID Public API"):
                orc_info = lookup_orcid_public(conn, orcid_val)
                st.session_state["last_orcid_lookup"] = orc_info

            if st.session_state.get("last_orcid_lookup"):
                st.json(st.session_state["last_orcid_lookup"])

            if ocos:
                with st.form("form_fix_val008"):
                    keep_id = st.selectbox(
                        "Autora/Autor titular real do ORCID (manter ORCID neste registro)",
                        [o["oco_id"] for o in ocos],
                        format_func=lambda oid: next(f"#{o['ordem']} — {o['nome_original']} ({o['oco_id']})" for o in ocos if o["oco_id"] == oid),
                    )
                    resp_v8 = st.text_input("Responsável", value="pesquisador")
                    just_v8 = st.text_input("Justificativa", value=f"Titularidade verificada em https://orcid.org/{orcid_val}")
                    if st.form_submit_button("Aplicar resolução reversível do VAL-008", type="primary"):
                        res_v8 = apply_orcid_val008_resolution(
                            conn,
                            art_id=vrow["art_id"],
                            keep_oco_id=keep_id,
                            clear_oco_ids=[o["oco_id"] for o in ocos if o["oco_id"] != keep_id],
                            responsavel=resp_v8.strip() or "pesquisador",
                            justificativa=just_v8.strip(),
                            evidencia_fonte=f"https://orcid.org/{orcid_val}",
                        )
                        st.success(f"Conflito VAL-008 resolvido! Decisão `{res_v8['decisao_id']}`.")
                        st.rerun()

        st.divider()
        st.subheader("B) Enriquecimento de Artigos sem DOI ou Idioma (Crossref & OpenAlex)")
        miss_arts = conn.execute(
            """
            SELECT a.art_id, p.sigla, a.id_editorial_principal, a.ano, a.titulo_original,
                   a.doi_normalizado, a.idioma_iso639_1
            FROM artigo a
            JOIN periodico p ON p.per_id = a.per_id
            WHERE a.elegivel_flag = 1 AND (a.doi_normalizado IS NULL OR a.idioma_iso639_1 IS NULL)
            ORDER BY p.sigla, a.ano DESC
            LIMIT 80
            """
        ).fetchall()
        if miss_arts:
            sel_a = st.selectbox(
                "Artigo com DOI ou idioma ausente",
                [r["art_id"] for r in miss_arts],
                format_func=lambda aid: next(
                    f"{r['sigla'].upper()} {r['id_editorial_principal']} ({r['ano']}) — {r['titulo_original'][:75]}"
                    for r in miss_arts
                    if r["art_id"] == aid
                ),
            )
            arow = next(r for r in miss_arts if r["art_id"] == sel_a)
            ca1, ca2 = st.columns(2)
            if ca1.button("Consultar Crossref API"):
                st.session_state["last_art_ext"] = {
                    "art_id": sel_a,
                    "res": enrich_article_crossref(conn, title=arow["titulo_original"], doi=arow["doi_normalizado"]),
                }
            if ca2.button("Consultar OpenAlex API"):
                st.session_state["last_art_ext"] = {
                    "art_id": sel_a,
                    "res": enrich_article_openalex(conn, title=arow["titulo_original"], doi=arow["doi_normalizado"]),
                }

            last_ext = st.session_state.get("last_art_ext")
            if last_ext and last_ext["art_id"] == sel_a:
                eres = last_ext["res"]
                st.json(eres)
                cands = eres.get("candidatos") or []
                if cands:
                    top_c = cands[0]
                    with st.form("form_apply_art_ext"):
                        f_doi = st.text_input("DOI normalizado sugerido", value=top_c.get("doi") or arow["doi_normalizado"] or "")
                        f_lang = st.text_input("Idioma ISO 639-1 sugerido (pt/en/es)", value=top_c.get("idioma") or arow["idioma_iso639_1"] or "")
                        f_resp_a = st.text_input("Responsável", value="pesquisador")
                        if st.form_submit_button("Aplicar enriquecimento aprovado (preserva originais)", type="primary"):
                            out_a = apply_article_external_enrichment(
                                conn,
                                art_id=sel_a,
                                doi_normalizado=f_doi or None,
                                idioma_iso639_1=f_lang or None,
                                fonte_enriquecimento=eres.get("provedor", "api_externa"),
                                responsavel=f_resp_a.strip() or "pesquisador",
                            )
                            st.success(f"Metadados derivados enriquecidos! Decisão `{out_a['decisao_id']}`.")
                            st.rerun()

    # ------------------------------------------------------------------
    # Aba 6: Histórico JSON Reproduzível da Etapa 7
    # ------------------------------------------------------------------
    with tab_hist:
        st.subheader("Histórico JSON Reproduzível de Operações em Lote (Etapa 7)")
        h_rows = conn.execute(
            """
            SELECT or_id, projeto_nome, alvo_entidade, substr(operacoes_sha256, 1, 16) || '…' AS sha256,
                   responsavel, importado_em, notas
            FROM historico_openrefine
            ORDER BY importado_em DESC
            """
        ).fetchall()
        st.write(f"Total de receitas JSON registradas: **{len(h_rows)}**")
        st.dataframe(pd.DataFrame([dict(r) for r in h_rows]), width="stretch", hide_index=True)

        bundle_json = export_consolidated_batch_history_json(conn)
        st.download_button(
            "Baixar Histórico Consolidado Reproduzível da Etapa 7 (JSON)",
            data=bundle_json.encode("utf-8"),
            file_name="scientiagraph_historico_reproduzivel_etapa7.json",
            mime="application/json",
            type="primary",
        )

        ext_cnt = conn.execute(
            "SELECT provedor, COUNT(*) AS consultas_cacheadas FROM cache_reconciliacao_externa GROUP BY provedor ORDER BY provedor"
        ).fetchall()
        if ext_cnt:
            st.subheader("Cache Local de Consultas Externas (SHA-256)")
            st.dataframe(pd.DataFrame([dict(r) for r in ext_cnt]), width="stretch", hide_index=True)
