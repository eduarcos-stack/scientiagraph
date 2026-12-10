"""Testes do relatório de compatibilidade de esquemas e resolução de aliases."""

from __future__ import annotations

from pathlib import Path

import openpyxl

from scientiagraph.bronze.compatibility import inspect_compatibility
from scientiagraph.bronze.scanner import scan_folder
from scientiagraph.config import AppConfig
from scientiagraph.contracts import ScanRequest
from tests.conftest import build_sample_workbook


def test_compatibility_resolves_standard_and_atoz_aliases(
    sample_input_folder: Path, app_config: AppConfig
) -> None:
    scan_res = scan_folder(ScanRequest(source_folder=sample_input_folder), app_config.journals)
    report = inspect_compatibility(scan_res, app_config)

    assert report.incompatible_files == 0
    assert "eb" in report.journal_coverage_detected
    assert "atoz" in report.journal_coverage_detected
    assert len(report.missing_corpus_17_journals) == 15

    atoz_art = next(
        s for s in report.sheets if s.nome_arquivo == "PBL3_atoz_2015-2025_parcial.xlsx" and s.papel_aba == "artigos"
    )
    assert atoz_art.status_compatibilidade == "compativel_com_aliases"
    assert atoz_art.mapeamento_resolvido["Palavras-chave em português"] == "kw_pt"
    assert atoz_art.colunas_obrigatorias_faltantes == []


def test_compatibility_flags_missing_required_columns(tmp_path: Path, app_config: AppConfig) -> None:
    bad_xlsx = tmp_path / "PBL3_eb_quebrada.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Artigos"
    ws.append(["ID", "Título"])  # Falta 'Ano' (obrigatório)
    ws.append(["EB-1", "Artigo sem ano"])
    wb.save(bad_xlsx)

    scan_res = scan_folder(ScanRequest(source_folder=tmp_path), app_config.journals)
    report = inspect_compatibility(scan_res, app_config)
    assert report.incompatible_files == 1
    assert report.sheets[0].status_compatibilidade == "incompativel"
    assert "ano" in report.sheets[0].colunas_obrigatorias_faltantes


def test_compatibility_preserves_extra_columns(tmp_path: Path, app_config: AppConfig) -> None:
    build_sample_workbook(
        tmp_path / "PBL3_ciinf_2015-2025_parcial.xlsx",
        extra_artigo_cols=["Coluna Customizada Extra"],
        artigos_rows=[
            [
                "CIINF-1", "Estudo teste", "Autor A", 1, "Teste", None,
                "10.18225/ci.inf.v50i1.1", "2021-05-01", "Artigos científicos",
                "v. 50 n. 1 (2021)", None, "https://revista.ibict.br/ciinf/issue/view/1",
                2021, "50", "1", "1-10", "por", None,
                "https://revista.ibict.br/ciinf/article/view/1", "oai:1", "oai_dc", "2026-11-29", "oai_dc",
                "valor extra",
            ]
        ],
    )
    scan_res = scan_folder(ScanRequest(source_folder=tmp_path), app_config.journals)
    report = inspect_compatibility(scan_res, app_config)
    art_sheet = next(s for s in report.sheets if s.papel_aba == "artigos")
    assert art_sheet.status_compatibilidade == "compativel_com_aliases"
    assert "Coluna Customizada Extra" in art_sheet.colunas_nao_mapeadas
