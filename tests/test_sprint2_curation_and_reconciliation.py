"""Testes automatizados do Sprint 2: desambiguação multi-evidência, curadoria reversível, normalização e OpenRefine."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from scientiagraph.cli import run_sprint1_pipeline, run_sprint2_pipeline
from scientiagraph.config import AppConfig
from scientiagraph.db.connection import connect_db
from scientiagraph.silver.author_disambiguator import canonicalize_person_name_for_matching
from scientiagraph.silver.curation import (
    apply_candidate_decision,
    record_methodological_decision,
    revert_curation_decision,
)
from scientiagraph.silver.openrefine_bridge import (
    export_openrefine_tables,
    import_openrefine_history,
    import_openrefine_institutions_csv,
)
from tests.conftest import build_sample_workbook


def test_canonicalize_person_name_handles_inverted_comma() -> None:
    norm, toks, first, last = canonicalize_person_name_for_matching("Teske , Kamyla Taysa")
    assert norm == "kamyla taysa teske"
    assert first == "kamyla"
    assert last == "teske"


def test_author_disambiguation_never_merges_by_name_alone_and_blocks_distinct_orcids(
    tmp_path: Path, app_config: AppConfig
) -> None:
    folder = tmp_path / "aut_test"
    folder.mkdir()

    build_sample_workbook(
        folder / "PBL3_eb_2015-2025_parcial.xlsx",
        artigos_rows=[
            [
                "EB-1", "Artigo um sobre redes científicas", "Maria Silva; Carlos Lima", 2,
                "Redes sociais", None, "https://doi.org/10.5007/1", "2018-01-01",
                "Artigos", "v. 23 n. 1 (2018)", None, "https://ufsc/1", 2018, "23", "1", "1-10",
                "por", None, "https://ufsc/a1", "oai:1", "oai_dc", "2026-10-23", "oai_dc",
            ],
            [
                "EB-2", "Artigo dois sobre bibliometria", "Maria Silva; Carlos Lima", 2,
                "Co-autoria", None, "https://doi.org/10.5007/2", "2020-01-01",
                "Artigos", "v. 25 n. 1 (2020)", None, "https://ufsc/2", 2020, "25", "1", "1-10",
                "por", None, "https://ufsc/a2", "oai:2", "oai_dc", "2026-10-23", "oai_dc",
            ],
            [
                "EB-3", "Artigo três com homônimo e ORCID distinto", "Maria Silva; João Pereira", 2,
                "Coautoria", None, "https://doi.org/10.5007/3", "2021-01-01",
                "Artigos", "v. 26 n. 1 (2021)", None, "https://ufsc/3", 2021, "26", "1", "1-10",
                "por", None, "https://ufsc/a3", "oai:3", "oai_dc", "2026-10-23", "oai_dc",
            ],
            [
                "EB-4", "Artigo quatro sem ORCID", "João Pereira", 1,
                "Redes sociais; Coautoria", None, "https://doi.org/10.5007/4", "2022-01-01",
                "Artigos", "v. 27 n. 1 (2022)", None, "https://ufsc/4", 2022, "27", "1", "1-10",
                "por", None, "https://ufsc/a4", "oai:4", "oai_dc", "2026-10-23", "oai_dc",
            ],
        ],
        autorias_rows=[
            # Maria Silva 1 (com ORCID válido) + Carlos Lima (sem ORCID) na UFES
            ["EB-1-A1", "EB-1", 1, "Maria Silva", "Silva, Maria", "Universidade Federal do Espírito Santo (UFES)", 1, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-10-23"],
            ["EB-1-A2", "EB-1", 2, "Carlos Lima", "Lima, Carlos", "Doutorando em Ciência da Informação - UFES", 1, "oai_marcxml", None, None, "2026-10-23"],
            # Maria Silva 1 novamente (MESMO ORCID -> deve fundir deterministicamente) + Carlos Lima (mesmo coautor + UFES -> candidato multi-evidência, NÃO fundido automaticamente!)
            ["EB-2-A1", "EB-2", 1, "Maria Silva", "Silva, Maria", "UFES", 1, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-10-23"],
            ["EB-2-A2", "EB-2", 2, "Carlos Lima", "Lima, Carlos", "Universidade Federal do Espírito Santo (UFES)", 1, "oai_marcxml", None, None, "2026-10-23"],
            # Homônima Maria Silva 2 com OUTRO ORCID válido -> bloqueio rígido contra fusão!
            ["EB-3-A1", "EB-3", 1, "Maria Silva", "Silva, Maria", "Universidade de São Paulo (USP)", 1, "oai_marcxml", "0000-0001-5109-3700", "pagina", "2026-10-23"],
            ["EB-3-A2", "EB-3", 2, "João Pereira", "Pereira, João", "Universidade de São Paulo (USP)", 1, "oai_marcxml", None, None, "2026-10-23"],
            # Homônimo João Pereira sem ORCID e em instituição diferente (UFRGS) -> candidato apenas nominal com alerta
            ["EB-4-A1", "EB-4", 1, "João Pereira", "Pereira, João", "Universidade Federal do Rio Grande do Sul (UFRGS)", 1, "oai_marcxml", None, None, "2026-10-23"],
        ],
        kw_rows=[
            ["EB-1", 1, "Redes sociais", "pt-BR", "oai_dc", "2026-10-23"],
            ["EB-2", 1, "Co-autoria", "pt-BR", "oai_dc", "2026-10-23"],
            ["EB-3", 1, "Coautoria", "pt-BR", "oai_dc", "2026-10-23"],
            ["EB-4", 1, "Redes sociais; Coautoria", "pt-BR", "oai_dc", "2026-10-23"],
        ],
        edicoes_rows=[
            ["v. 23 n. 1 (2018)", "https://ufsc/1", 1],
            ["v. 25 n. 1 (2020)", "https://ufsc/2", 1],
            ["v. 26 n. 1 (2021)", "https://ufsc/3", 1],
            ["v. 27 n. 1 (2022)", "https://ufsc/4", 1],
        ],
    )

    db_path = tmp_path / "s2.db"
    run_sprint1_pipeline([folder], db_path, tmp_path / "rep1")
    s2 = run_sprint2_pipeline(db_path, tmp_path / "review", tmp_path / "openrefine", tmp_path / "rep2")

    assert s2["authors"]["autores_confirmados_orcid"] == 2  # Maria 1 (2 ocorrências) + Maria 2 (1 ocorrência)
    assert s2["authors"]["autores_provisorios_sem_orcid"] == 4  # 2 Carlos + 2 João (NÃO fundidos só por nome!)
    assert s2["authors"]["homonimos_bloqueados_orcid_distinto"] >= 1
    assert s2["authors"]["candidatos_multi_evidencia"] >= 1  # Carlos Lima (coautor Maria + UFES)
    assert s2["authors"]["candidatos_apenas_nominal_revisao"] >= 1  # João Pereira (USP vs UFRGS, sem evidência)

    # Normalização de instituições detecta vínculo discente e gera candidato UFES
    assert s2["institutions"]["vinculos_discentes_sinalizados"] == 1
    assert s2["institutions"]["candidatos_reconciliacao_instituicao"] >= 1

    # Normalização de palavras-chave preserva composto e detecta co-autoria <-> coautoria
    assert s2["keywords"]["termos_compostos_preservados_sem_split"] == 1
    assert s2["keywords"]["candidatos_equivalencia_termo"] >= 1

    # Pacote de revisão humana e OpenRefine gerados
    assert Path(s2["human_review_package"]["xlsx_path"]).exists()
    assert Path(s2["openrefine_export"]["files"]["autores"]["path"]).exists()
    assert Path(s2["openrefine_export"]["files"]["instituicoes"]["path"]).exists()
    assert Path(s2["openrefine_export"]["files"]["palavras_chave"]["path"]).exists()


def test_reversible_curation_and_openrefine_roundtrip(tmp_path: Path, app_config: AppConfig) -> None:
    folder = tmp_path / "rev_test"
    folder.mkdir()
    build_sample_workbook(
        folder / "PBL3_eb_2015-2025_parcial.xlsx",
        artigos_rows=[
            [
                "EB-10", "Estudo A", "Ana Costa; Rui Vaz", 2, "Redes", None,
                "https://doi.org/10.5007/10", "2019-01-01", "Artigos", "v. 24 (2019)", None,
                "https://ufsc/10", 2019, "24", "1", "1-10", "por", None, "https://ufsc/a10", "oai:10", "oai_dc", "2026-10-23", "oai_dc",
            ],
            [
                "EB-11", "Estudo B", "Ana Costa; Rui Vaz", 2, "Redes", None,
                "https://doi.org/10.5007/11", "2020-01-01", "Artigos", "v. 25 (2020)", None,
                "https://ufsc/11", 2020, "25", "1", "1-10", "por", None, "https://ufsc/a11", "oai:11", "oai_dc", "2026-10-23", "oai_dc",
            ],
        ],
        autorias_rows=[
            ["EB-10-A1", "EB-10", 1, "Ana Costa", "Costa, Ana", "UFES", 1, "oai_marcxml", None, None, "2026-10-23"],
            ["EB-10-A2", "EB-10", 2, "Rui Vaz", "Vaz, Rui", "Universidade Federal do Espírito Santo", 1, "oai_marcxml", None, None, "2026-10-23"],
            ["EB-11-A1", "EB-11", 1, "Ana Costa", "Costa, Ana", "UFES", 1, "oai_marcxml", None, None, "2026-10-23"],
            ["EB-11-A2", "EB-11", 2, "Rui Vaz", "Vaz, Rui", "UFES", 1, "oai_marcxml", None, None, "2026-10-23"],
        ],
        kw_rows=[
            ["EB-10", 1, "Redes", "pt-BR", "oai_dc", "2026-10-23"],
            ["EB-11", 1, "Redes", "pt-BR", "oai_dc", "2026-10-23"],
        ],
        edicoes_rows=[
            ["v. 24 (2019)", "https://ufsc/10", 1],
            ["v. 25 (2020)", "https://ufsc/11", 1],
        ],
    )

    db_path = tmp_path / "cur.db"
    run_sprint1_pipeline([folder], db_path, tmp_path / "r1")
    run_sprint2_pipeline(db_path, tmp_path / "rev", tmp_path / "or_dir", tmp_path / "r2")

    conn = connect_db(db_path)

    # 1. Decisão metodológica registrada formalmente
    record_methodological_decision(conn, "DIV-M3", "Submeter Ciência da Informação a nova auditoria", responsavel="Eduardo")
    div_row = conn.execute("SELECT status, decisao_pesquisador FROM divergencia_metodologica WHERE codigo = 'DIV-M3'").fetchone()
    assert div_row["status"] == "decidida_pesquisador"
    assert "nova auditoria" in div_row["decisao_pesquisador"]

    # 2. Aprova fusão de candidato de autor e depois REVERTE (Princípio 9)
    cand = conn.execute(
        "SELECT cand_id, entidade_a_id, entidade_b_id FROM candidato_reconciliacao WHERE tipo_reconciliacao = 'desambiguacao_autor' LIMIT 1"
    ).fetchone()
    assert cand is not None
    a_id, b_id = cand["entidade_a_id"], cand["entidade_b_id"]

    dec_id = apply_candidate_decision(
        conn, cand["cand_id"], "aprovado", "Mesmo coautor e mesma afiliação UFES", responsavel="Eduardo"
    )
    assert conn.execute("SELECT ativo FROM autor WHERE aut_id = ?", (b_id,)).fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM ocorrencia_autoria WHERE aut_id = ?", (a_id,)).fetchone()[0] == 2

    # Reversão restaura exatamente o estado anterior
    rev_id = revert_curation_decision(conn, dec_id, "Reversão para revisão com segundo revisor", responsavel="Eduardo")
    assert rev_id.startswith("DEC-")
    assert conn.execute("SELECT ativo FROM autor WHERE aut_id = ?", (b_id,)).fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM ocorrencia_autoria WHERE aut_id = ?", (b_id,)).fetchone()[0] == 1
    assert conn.execute("SELECT revertida FROM decisao_curadoria WHERE decisao_id = ?", (dec_id,)).fetchone()[0] == 1

    # 3. Round-trip OpenRefine (histórico JSON + CSV reconciliado de instituições)
    or_hist = tmp_path / "or_history.json"
    or_hist.write_text(json.dumps([{"op": "core/mass-edit", "description": "Unificar UFES"}]), encoding="utf-8")
    h1 = import_openrefine_history(conn, "PBL3_Instituicoes", "instituicao", or_hist, responsavel="Igor")
    assert h1["already_imported"] is False
    h2 = import_openrefine_history(conn, "PBL3_Instituicoes", "instituicao", or_hist, responsavel="Igor")
    assert h2["already_imported"] is True  # Idempotente por SHA-256

    or_csv = tmp_path / "or_dir" / "openrefine_instituicoes.csv"
    with or_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    rows[0]["nome_instituicao_curado"] = "Universidade Federal do Espírito Santo"
    rows[0]["sigla_curada"] = "UFES"
    rows[0]["ror_id_curado"] = "https://ror.org/05sxfhd08"
    rows[0]["justificativa_openrefine"] = "Reconciliado via ROR"

    curated_csv = tmp_path / "openrefine_instituicoes_curado.csv"
    with curated_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    imp = import_openrefine_institutions_csv(conn, curated_csv, responsavel="Igor")
    assert imp["updated"] == 1
    ins_check = conn.execute(
        "SELECT i.ror_id, oi.metodo_reconciliacao FROM ocorrencia_instituicao oi JOIN instituicao i ON i.ins_id = oi.ins_id WHERE oi.oco_ins_id = ?",
        (rows[0]["oco_ins_id"],),
    ).fetchone()
    assert ins_check["ror_id"] == "https://ror.org/05sxfhd08"
    assert ins_check["metodo_reconciliacao"] == "openrefine"
    conn.close()
