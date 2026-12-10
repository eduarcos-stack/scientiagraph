"""Testes da deduplicação bibliográfica conservadora (preserva originais e gera candidatos)."""

from __future__ import annotations

from pathlib import Path

from scientiagraph.bronze.compatibility import inspect_compatibility
from scientiagraph.bronze.ingestor import ingest_bronze
from scientiagraph.bronze.scanner import scan_folder
from scientiagraph.config import AppConfig
from scientiagraph.contracts import ScanRequest
from scientiagraph.db.connection import connect_db, init_db, start_run
from scientiagraph.silver.deduplicator import detect_bibliographic_duplicates
from scientiagraph.silver.loader import load_to_silver
from scientiagraph.silver.parser import parse_principal_workbook
from tests.conftest import build_sample_workbook


def test_deduplicator_preserves_originals_and_flags_doi_and_title_conflicts(
    tmp_path: Path, app_config: AppConfig
) -> None:
    folder = tmp_path / "dedup"
    folder.mkdir()

    build_sample_workbook(
        folder / "PBL3_ciinf_2015-2025_parcial.xlsx",
        artigos_rows=[
            [
                "CIINF-100", "Organização do conhecimento e redes científicas no Brasil",
                "Autor A", 1, "Redes", None, "https://doi.org/10.18225/ci.inf.v50.100", "2021-03-01",
                "Artigos científicos", "v. 50 n. 1 (2021)", None, "https://revista.ibict.br/ciinf/issue/view/1",
                2021, "50", "1", "1-15", "por", None, "https://revista.ibict.br/ciinf/article/view/100",
                "oai:ciinf:100", "oai_dc", "2026-11-29", "oai_dc",
            ],
            # Mesmo DOI (formato bare) -> conflito doi_exato
            [
                "CIINF-101", "Organizacao do conhecimento e redes cientificas no Brasil",
                "Autor A", 1, "Redes", None, "10.18225/ci.inf.v50.100", "2021-03-02",
                "Artigos científicos", "v. 50 n. 1 (2021)", None, "https://revista.ibict.br/ciinf/issue/view/1",
                2021, "50", "1", "1-15", "por", None, "https://revista.ibict.br/ciinf/article/view/101",
                "oai:ciinf:101", "oai_dc", "2026-11-29", "oai_dc",
            ],
            # Título quase idêntico sem DOI -> conflito titulo_similar_mesmo_periodico
            [
                "CIINF-102", "Organização do conhecimento e redes científicas no Brasil atual",
                "Autor A", 1, "Redes", None, None, "2021-04-01",
                "Artigos científicos", "v. 50 n. 2 (2021)", None, "https://revista.ibict.br/ciinf/issue/view/2",
                2021, "50", "2", "20-35", "por", None, "https://revista.ibict.br/ciinf/article/view/102",
                "oai:ciinf:102", "oai_dc", "2026-11-29", None,
            ],
        ],
        autorias_rows=[
            ["CIINF-100-A1", "CIINF-100", 1, "Autor A", "A, Autor", "IBICT", 1, "oai_marcxml", None, None, "2026-11-29"],
            ["CIINF-101-A1", "CIINF-101", 1, "Autor A", "A, Autor", "IBICT", 1, "oai_marcxml", None, None, "2026-11-29"],
            ["CIINF-102-A1", "CIINF-102", 1, "Autor A", "A, Autor", "IBICT", 1, "oai_marcxml", None, None, "2026-11-29"],
        ],
        kw_rows=[
            ["CIINF-100", 1, "Redes", "pt-BR", "oai_dc", "2026-11-29"],
            ["CIINF-101", 1, "Redes", "pt-BR", "oai_dc", "2026-11-29"],
            ["CIINF-102", 1, "Redes", "pt-BR", "oai_dc", "2026-11-29"],
        ],
        edicoes_rows=[
            ["v. 50 n. 1 (2021)", "https://revista.ibict.br/ciinf/issue/view/1", 2],
            ["v. 50 n. 2 (2021)", "https://revista.ibict.br/ciinf/issue/view/2", 1],
        ],
    )

    conn = connect_db(tmp_path / "dedup.db")
    init_db(conn, app_config)
    run_id = start_run(conn, stage="deduplicate", config_hash=app_config.config_hash)

    scan_res = scan_folder(ScanRequest(source_folder=folder), app_config.journals)
    compat = inspect_compatibility(scan_res, app_config)
    ingest_bronze(conn, run_id, scan_res, compat)
    ds = parse_principal_workbook(scan_res.files[0], app_config)
    load_to_silver(conn, run_id, [ds], app_config)

    rep = detect_bibliographic_duplicates(conn, run_id, app_config)

    # Todos os 3 registros originais preservados (zero exclusão)
    assert conn.execute("SELECT COUNT(*) FROM artigo").fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM registro_editorial_original").fetchone()[0] == 3
    assert rep.exact_doi_candidates >= 1
    assert rep.total_candidates_registered >= 2
    assert conn.execute("SELECT COUNT(*) FROM artigo WHERE em_revisao_duplicata = 1").fetchone()[0] == 3
    conn.close()
