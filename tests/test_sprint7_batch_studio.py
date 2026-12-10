"""Testes automatizados do Estúdio de Curadoria em Lote & Reconciliação Externa (Python nativo)."""

from __future__ import annotations

import json
from pathlib import Path

from scientiagraph.cli import run_sprint1_pipeline, run_sprint2_pipeline
from scientiagraph.db.connection import connect_db, utc_now_iso
from scientiagraph.silver.batch_studio import (
    apply_author_typography_batch,
    apply_borderline_section_decision,
    apply_compound_keyword_split_batch,
    apply_institution_cluster_merge,
    apply_keyword_cluster_merge,
    build_value_clusters,
    export_consolidated_batch_history_json,
    openrefine_fingerprint,
    openrefine_ngram_fingerprint,
    preview_author_typography_cleanup,
    split_compound_keyword_text,
)
from scientiagraph.silver.curation import revert_curation_decision
from scientiagraph.silver.external_reconciler import (
    apply_article_external_enrichment,
    apply_orcid_val008_resolution,
    apply_ror_enrichment_to_institution,
    enrich_article_crossref,
    enrich_article_openalex,
    lookup_orcid_public,
    reconcile_institution_ror,
)


def test_openrefine_clustering_algorithms() -> None:
    assert openrefine_fingerprint("Universidade Federal do Espírito Santo!") == openrefine_fingerprint(
        "espirito santo federal universidade do"
    )
    assert openrefine_ngram_fingerprint("Ciência da Informação") == openrefine_ngram_fingerprint(
        "ciencia da informacao"
    )
    items = [
        {"id": "I1", "label": "Universidade Federal do Espírito Santo", "count": 20},
        {"id": "I2", "label": "UNIVERSIDADE FEDERAL DO ESPIRITO SANTO", "count": 5},
        {"id": "I3", "label": "Universidade de São Paulo", "count": 10},
    ]
    clusters = build_value_clusters(items, method="fingerprint")
    assert len(clusters) == 1
    assert clusters[0]["sugestao_canonico_id"] == "I1"
    assert clusters[0]["n_variantes"] == 2
    assert clusters[0]["total_ocorrencias"] == 25

    assert split_compound_keyword_text("Bibliometria; Cientometria; Redes sociais.") == [
        "Bibliometria",
        "Cientometria",
        "Redes sociais",
    ]
    assert split_compound_keyword_text("Gestão da Informação. Inovação Aberta. Ciência da Informação.") == [
        "Gestão da Informação",
        "Inovação Aberta",
        "Ciência da Informação",
    ]


def test_batch_operations_and_full_reversibility(tmp_path: Path, sample_input_folder: Path) -> None:
    db_path = tmp_path / "studio.db"
    log_dir = tmp_path / "ops_json"
    run_sprint1_pipeline([sample_input_folder], db_path, tmp_path / "reports")
    run_sprint2_pipeline(db_path, tmp_path / "rev", tmp_path / "or", tmp_path / "reports")

    conn = connect_db(db_path)
    try:
        # 1. Fusão de cluster institucional + reversão integral
        ins_rows = conn.execute("SELECT ins_id, nome_canonico FROM instituicao WHERE ativo = 1 ORDER BY ins_id LIMIT 2").fetchall()
        assert len(ins_rows) == 2
        res_ins = apply_institution_cluster_merge(
            conn,
            canonical_ins_id=ins_rows[0]["ins_id"],
            merge_ins_ids=[ins_rows[0]["ins_id"], ins_rows[1]["ins_id"]],
            new_canonical_name="Instituição Unificada Teste",
            sigla="IUT",
            responsavel="tester",
            log_dir=log_dir,
        )
        assert res_ins["merged_count"] == 1
        assert conn.execute("SELECT ativo FROM instituicao WHERE ins_id = ?", (ins_rows[1]["ins_id"],)).fetchone()["ativo"] == 0

        revert_curation_decision(conn, res_ins["decisao_id"], "Desfazer teste", "tester")
        assert conn.execute("SELECT ativo FROM instituicao WHERE ins_id = ?", (ins_rows[1]["ins_id"],)).fetchone()["ativo"] == 1

        # 2. Fusão de cluster terminológico + reversão
        t_rows = conn.execute("SELECT termo_aut_id, termo_normalizado FROM termo_autoridade ORDER BY termo_aut_id LIMIT 2").fetchall()
        assert len(t_rows) == 2
        res_kw = apply_keyword_cluster_merge(
            conn,
            canonical_termo_id=t_rows[0]["termo_aut_id"],
            merge_termo_ids=[t_rows[0]["termo_aut_id"], t_rows[1]["termo_aut_id"]],
            responsavel="tester",
            log_dir=log_dir,
        )
        assert res_kw["merged_count"] == 1
        revert_curation_decision(conn, res_kw["decisao_id"], "Reverter cluster termo", "tester")
        assert conn.execute("SELECT status_curadoria FROM termo_autoridade WHERE termo_aut_id = ?", (t_rows[1]["termo_aut_id"],)).fetchone()["status_curadoria"] != "inativo"

        # 3. Split controlado de palavra-chave composta + reversão (preserva termo_original)
        sample_pal = conn.execute("SELECT pal_id FROM palavra_chave LIMIT 1").fetchone()["pal_id"]
        conn.execute(
            "UPDATE palavra_chave SET termo_original = 'Redes; Bibliometria; Ciencia Aberta', flag_termo_composto = 1 WHERE pal_id = ?",
            (sample_pal,),
        )
        conn.commit()
        res_sp = apply_compound_keyword_split_batch(conn, pal_ids=[sample_pal], responsavel="tester", log_dir=log_dir)
        assert res_sp["parents_split"] == 1
        assert res_sp["tokens_inserted"] == 3
        assert conn.execute("SELECT termo_original FROM palavra_chave WHERE pal_id = ?", (sample_pal,)).fetchone()["termo_original"] == "Redes; Bibliometria; Ciencia Aberta"

        revert_curation_decision(conn, res_sp["decisao_id"], "Reverter split", "tester")
        assert conn.execute("SELECT COUNT(*) FROM palavra_chave WHERE extracao_metodo = 'batch_split_composto'").fetchone()[0] == 0
        assert conn.execute("SELECT flag_termo_composto FROM palavra_chave WHERE pal_id = ?", (sample_pal,)).fetchone()["flag_termo_composto"] == 1

        # 4. Decisão em lote sobre seção + reversão
        res_sec = apply_borderline_section_decision(
            conn, sigla="eb", secao_original="Artigos", eligible=False, responsavel="tester", log_dir=log_dir
        )
        assert res_sec["updated_articles"] == 1
        assert conn.execute("SELECT elegivel_flag FROM artigo WHERE id_editorial_principal = 'EB-1001'").fetchone()["elegivel_flag"] == 0
        revert_curation_decision(conn, res_sec["decisao_id"], "Reverter seção", "tester")
        assert conn.execute("SELECT elegivel_flag FROM artigo WHERE id_editorial_principal = 'EB-1001'").fetchone()["elegivel_flag"] == 1

        # 5. Limpeza tipográfica de autor (sem fusão) + reversão
        aut = conn.execute("SELECT aut_id FROM autor LIMIT 1").fetchone()["aut_id"]
        conn.execute("UPDATE autor SET nome_canonico = 'MARIA   DA  SILVA' WHERE aut_id = ?", (aut,))
        conn.commit()
        typo = preview_author_typography_cleanup(conn)
        assert any(t["aut_id"] == aut and t["nome_sugerido"] == "Maria da Silva" for t in typo)
        res_ty = apply_author_typography_batch(conn, updates=[(aut, "Maria da Silva")], responsavel="tester", log_dir=log_dir)
        assert res_ty["updated_authors"] == 1
        revert_curation_decision(conn, res_ty["decisao_id"], "Reverter tipografia", "tester")
        assert conn.execute("SELECT nome_canonico FROM autor WHERE aut_id = ?", (aut,)).fetchone()["nome_canonico"] == "MARIA   DA  SILVA"

        # 6. Exportação de histórico JSON consolidado reproduzível
        bundle = json.loads(export_consolidated_batch_history_json(conn))
        assert bundle["total_operacoes_registradas"] >= 5
        assert len(list(log_dir.glob("OP-*.json"))) >= 5
    finally:
        conn.close()


def test_external_reconcilers_cache_and_reversible_apply(tmp_path: Path, sample_input_folder: Path) -> None:
    db_path = tmp_path / "ext.db"
    log_dir = tmp_path / "ops_ext"
    run_sprint1_pipeline([sample_input_folder], db_path, tmp_path / "reports")
    run_sprint2_pipeline(db_path, tmp_path / "rev", tmp_path / "or", tmp_path / "reports")

    calls = {"count": 0}

    def fake_http(url: str, headers: dict[str, str], timeout: float) -> dict:
        calls["count"] += 1
        if "api.ror.org" in url:
            return {
                "items": [
                    {
                        "score": 0.98,
                        "chosen": True,
                        "organization": {
                            "id": "https://ror.org/05sxfhd08",
                            "names": [
                                {"value": "Universidade Federal do Espírito Santo", "types": ["ror_display"]},
                                {"value": "UFES", "types": ["acronym"]},
                            ],
                            "locations": [{"geonames_details": {"country_name": "Brazil"}}],
                        },
                    }
                ]
            }
        if "pub.orcid.org" in url:
            return {
                "name": {
                    "given-names": {"value": "Maria"},
                    "family-name": {"value": "Silva"},
                }
            }
        if "api.crossref.org" in url:
            return {
                "message": {
                    "DOI": "10.5007/1518-2924.2018v23n51p1",
                    "title": ["Redes de coautoria na Ciência da Informação brasileira"],
                    "language": "pt",
                }
            }
        if "api.openalex.org" in url:
            return {
                "id": "https://openalex.org/W123456",
                "doi": "https://doi.org/10.5007/1518-2924.2018v23n51p1",
                "display_name": "Redes de coautoria na Ciência da Informação brasileira",
                "publication_year": 2018,
                "language": "pt",
                "authorships": [
                    {
                        "author": {"display_name": "Maria Silva", "orcid": "https://orcid.org/0000-0002-1825-0097"},
                        "institutions": [{"display_name": "UFES", "ror": "https://ror.org/05sxfhd08"}],
                    }
                ],
            }
        raise AssertionError(f"URL inesperada: {url}")

    conn = connect_db(db_path)
    try:
        # 1. ROR: 1ª chamada vai à API mockada; 2ª vem do cache SHA-256!
        r1 = reconcile_institution_ror(conn, "Universidade Federal do Espírito Santo", http_get=fake_http)
        assert not r1["cache_hit"]
        assert r1["melhor_sugestao"]["ror_id"] == "https://ror.org/05sxfhd08"
        r2 = reconcile_institution_ror(conn, "Universidade Federal do Espírito Santo", http_get=fake_http)
        assert r2["cache_hit"]
        assert calls["count"] == 1

        # Aplicação humana reversível do ROR
        ins_id = conn.execute("SELECT ins_id FROM instituicao LIMIT 1").fetchone()["ins_id"]
        app_r = apply_ror_enrichment_to_institution(
            conn,
            ins_id=ins_id,
            ror_id="https://ror.org/05sxfhd08",
            nome_canonico="Universidade Federal do Espírito Santo",
            sigla="UFES",
            pais="Brazil",
            responsavel="tester",
            log_dir=log_dir,
        )
        assert conn.execute("SELECT ror_id FROM instituicao WHERE ins_id = ?", (ins_id,)).fetchone()["ror_id"] == "https://ror.org/05sxfhd08"
        revert_curation_decision(conn, app_r["decisao_id"], "Reverter ROR", "tester")
        assert conn.execute("SELECT ror_id FROM instituicao WHERE ins_id = ?", (ins_id,)).fetchone()["ror_id"] is None

        # 2. ORCID Public API + Resolução reversível de VAL-008
        orc = lookup_orcid_public(conn, "0000-0002-1825-0097", http_get=fake_http)
        assert orc["nome_oficial"] == "Maria Silva"
        ocos = conn.execute("SELECT art_id, oco_id FROM ocorrencia_autoria WHERE art_id = (SELECT art_id FROM artigo WHERE id_editorial_principal='EB-1001') ORDER BY ordem").fetchall()
        conn.execute("UPDATE ocorrencia_autoria SET orcid_normalizado = '0000-0002-1825-0097' WHERE oco_id = ?", (ocos[1]["oco_id"],))
        conn.commit()
        res_v8 = apply_orcid_val008_resolution(
            conn,
            art_id=ocos[0]["art_id"],
            keep_oco_id=ocos[0]["oco_id"],
            clear_oco_ids=[ocos[1]["oco_id"]],
            responsavel="tester",
            log_dir=log_dir,
        )
        assert res_v8["cleared_count"] == 1
        assert conn.execute("SELECT orcid_normalizado FROM ocorrencia_autoria WHERE oco_id = ?", (ocos[1]["oco_id"],)).fetchone()["orcid_normalizado"] is None
        revert_curation_decision(conn, res_v8["decisao_id"], "Reverter VAL-008", "tester")
        assert conn.execute("SELECT orcid_normalizado FROM ocorrencia_autoria WHERE oco_id = ?", (ocos[1]["oco_id"],)).fetchone()["orcid_normalizado"] == "0000-0002-1825-0097"

        # 3. Crossref + OpenAlex + enriquecimento reversível de artigo (preserva doi_original)
        cr = enrich_article_crossref(conn, title="Redes de coautoria", doi="10.5007/1518-2924.2018v23n51p1", http_get=fake_http)
        assert cr["candidatos"][0]["idioma"] == "pt"
        oa = enrich_article_openalex(conn, title="Redes de coautoria", doi="10.5007/1518-2924.2018v23n51p1", http_get=fake_http)
        assert oa["candidatos"][0]["openalex_id"] == "https://openalex.org/W123456"

        art_id = ocos[0]["art_id"]
        app_a = apply_article_external_enrichment(
            conn,
            art_id=art_id,
            idioma_iso639_1="en",
            fonte_enriquecimento="openalex",
            responsavel="tester",
            log_dir=log_dir,
        )
        assert conn.execute("SELECT idioma_iso639_1 FROM artigo WHERE art_id = ?", (art_id,)).fetchone()["idioma_iso639_1"] == "en"
        revert_curation_decision(conn, app_a["decisao_id"], "Reverter enriquecimento", "tester")
        assert conn.execute("SELECT idioma_iso639_1 FROM artigo WHERE art_id = ?", (art_id,)).fetchone()["idioma_iso639_1"] == "pt"
    finally:
        conn.close()
