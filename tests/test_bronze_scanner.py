"""Testes do scanner Bronze (XLSX, CSV, JSON, ZIP, SHA-256 e classificação de papéis)."""

from __future__ import annotations

from pathlib import Path

from scientiagraph.bronze.scanner import scan_folder
from scientiagraph.config import AppConfig
from scientiagraph.contracts import ScanRequest


def test_scanner_detects_all_types_and_deduplicates_zip_copy(
    sample_input_folder: Path, app_config: AppConfig
) -> None:
    res = scan_folder(ScanRequest(source_folder=sample_input_folder, inspect_zips=True), app_config.journals)

    roles = {f.caminho_relativo: f.papel_detectado for f in res.files}
    assert roles["PBL3_eb_2015-2025_parcial.xlsx"] == "planilha_principal"
    assert roles["PBL3_atoz_2015-2025_parcial.xlsx"] == "planilha_principal"
    assert roles["PBL3_consolidado_2015-2025.csv"] == "csv_consolidado"
    assert roles["PBL3_eb_2015-2025_pacote_parcial.zip"] == "pacote_zip"
    assert roles["PBL3_eb_2015-2025_pacote_parcial.zip::entrada/Encontros Bibli(1).xlsx"] == "entrada_pre_auditoria"
    assert roles["PBL3_eb_2015-2025_pacote_parcial.zip::controles/decisoes.csv"] == "controle_auditoria"
    assert roles["PBL3_eb_2015-2025_pacote_parcial.zip::config.json"] == "config_json"

    # A cópia interna do XLSX EB no ZIP tem o mesmo SHA-256 da planilha solta -> marcada como duplicata
    loose_eb = next(f for f in res.files if f.caminho_relativo == "PBL3_eb_2015-2025_parcial.xlsx")
    zip_eb = next(
        f for f in res.files if f.caminho_relativo == "PBL3_eb_2015-2025_pacote_parcial.zip::PBL3_eb_2015-2025_parcial.xlsx"
    )
    assert loose_eb.eh_duplicata_conteudo is False
    assert zip_eb.eh_duplicata_conteudo is True
    assert zip_eb.canonical_arquivo_id == loose_eb.arquivo_id
    assert zip_eb.sha256 == loose_eb.sha256
    assert loose_eb.periodico_inferido == "eb"


def test_journal_inference_handles_underscored_filenames(app_config: AppConfig) -> None:
    assert app_config.journals.infer_sigla("PBL3_Em_Questao_2015-2025.xlsx") == "emq"
    assert app_config.journals.infer_sigla("PBL3_Perspectivas_em_CI_2015-2025.xlsx") == "pci"
    assert app_config.journals.infer_sigla("PBL3_Informacao_e_Sociedade_2015-2025.xlsx") == "ies"
    assert app_config.journals.infer_sigla("PBL3_Transinformacao_2015-2025.xlsx") == "transinfo"
