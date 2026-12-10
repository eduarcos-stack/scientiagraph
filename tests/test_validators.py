"""Testes das regras determinísticas de validação (ORCID ISO 7064, DOI, ano, ordem, elegibilidade, cobertura)."""

from __future__ import annotations

from pathlib import Path

from scientiagraph.bronze.compatibility import inspect_compatibility
from scientiagraph.bronze.ingestor import ingest_bronze
from scientiagraph.bronze.scanner import scan_folder
from scientiagraph.config import AppConfig
from scientiagraph.contracts import ScanRequest
from scientiagraph.db.connection import connect_db, init_db, start_run
from scientiagraph.silver.loader import load_to_silver
from scientiagraph.silver.parser import normalize_orcid, parse_principal_workbook, validate_orcid_iso7064
from scientiagraph.silver.validators import run_deterministic_validation
from tests.conftest import build_sample_workbook


def test_orcid_iso7064_checksum_and_url_normalization() -> None:
    # ORCIDs válidos (incluindo dígito verificador 'X')
    assert validate_orcid_iso7064("0000-0002-1825-0097") is True
    assert validate_orcid_iso7064("0000-0001-5109-3700") is True
    assert validate_orcid_iso7064("0000-0002-1694-233X") is True
    # Dígito verificador adulterado
    assert validate_orcid_iso7064("0000-0002-1825-0098") is False

    bare, ok = normalize_orcid("https://orcid.org/0000-0002-1694-233x")
    assert bare == "0000-0002-1694-233X"
    assert ok is True

    bare_bad, ok_bad = normalize_orcid("http://orcid.org/0000-0002-1825-0099")
    assert bare_bad == "0000-0002-1825-0099"
    assert ok_bad is False


def test_deterministic_validators_catch_all_expected_anomalies(tmp_path: Path, app_config: AppConfig) -> None:
    folder = tmp_path / "anomalies"
    folder.mkdir()

    build_sample_workbook(
        folder / "PBL3_rbbd_2015-2025_parcial.xlsx",
        artigos_rows=[
            # Artigo 1: ano fora do recorte (2014), DOI inválido, n_autores=3 mas só 2 autorias, seção inelegível
            [
                "RBBD-1", "Editorial de abertura", "Autor 1; Autor 2", 3,
                None, None, "doi-invalido-123", "2015-02-01",
                "Editorial", "v. 10 n. 1 (2014)", None,
                "https://rbbd.febab.org.br/rbbd/issue/view/1", 2014, "10", "1", "1-3",
                "por", None, "https://rbbd.febab.org.br/rbbd/article/view/1",
                "oai:rbbd:1", "oai_dc", "2026-11-04", None,
            ],
            # Artigo 2: seção fronteiriça (revisão humana), data_publicacao ano seguinte (info), ano ok
            [
                "RBBD-2", "Relato de experiência em bibliotecas", "Autor 3; Autor 4", 2,
                "Bibliotecas. Informação. Redes.", None, "https://doi.org/10.58876/rbbd.2023.2", "2024-01-05",
                "Melhores Trabalhos do CBBD 2024", "v. 19 n. 1 (2023)", None,
                "https://rbbd.febab.org.br/rbbd/issue/view/2", 2023, "19", "1", "10-20",
                "por", None, "https://rbbd.febab.org.br/rbbd/article/view/2",
                "oai:rbbd:2", "oai_dc", "2026-11-04", "crossref",
            ],
        ],
        autorias_rows=[
            # Artigo 1: ordem com salto (1, 3) + ORCID inválido ISO 7064 + ausência de afiliação
            ["RBBD-1-A1", "RBBD-1", 1, "Autor 1", "1, Autor", None, 0, "ausente nas fontes consultadas", "0000-0002-1825-0098", "pagina", "2026-11-04"],
            ["RBBD-1-A3", "RBBD-1", 3, "Autor 2", "2, Autor", None, 0, "ausente nas fontes consultadas", None, None, "2026-11-04"],
            # Artigo 2: mesmo ORCID repetido em dois autores + multi-afiliação com pipe
            ["RBBD-2-A1", "RBBD-2", 1, "Autor 3", "3, Autor", "UFF | Superintendência de Documentação", 2, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-11-04"],
            ["RBBD-2-A2", "RBBD-2", 2, "Autor 4", "4, Autor", None, 0, "ausente nas fontes consultadas", "0000-0002-1825-0097", "pagina", "2026-11-04"],
        ],
        kw_rows=[
            ["RBBD-2", 1, "Bibliotecas. Informação. Redes.", "pt-BR", "oai_dc", "2026-11-04"],
        ],
        edicoes_rows=[
            ["v. 10 n. 1 (2014)", "https://rbbd.febab.org.br/rbbd/issue/view/1", 1],
            ["v. 19 n. 1 (2023)", "https://rbbd.febab.org.br/rbbd/issue/view/2", 1],
        ],
    )

    conn = connect_db(tmp_path / "val.db")
    init_db(conn, app_config)
    run_id = start_run(conn, stage="validate", config_hash=app_config.config_hash)

    scan_res = scan_folder(ScanRequest(source_folder=folder), app_config.journals)
    compat = inspect_compatibility(scan_res, app_config)
    ingest_bronze(conn, run_id, scan_res, compat)

    ds = parse_principal_workbook(scan_res.files[0], app_config)
    load_to_silver(conn, run_id, [ds], app_config)
    report = run_deterministic_validation(conn, run_id, app_config)

    rules_fired = set(report.by_rule.keys())
    # Todas as regras críticas devem disparar
    assert "VAL-002" in rules_fired  # Ano fora de 2015–2025
    assert "VAL-004" in rules_fired  # Data eletrônica != ano do fascículo
    assert "VAL-005" in rules_fired  # n_autores_informado != observado
    assert "VAL-006" in rules_fired  # Ordem não contígua [1, 3]
    assert "VAL-007" in rules_fired  # ORCID inválido ISO 7064
    assert "VAL-008" in rules_fired  # ORCID duplicado no mesmo artigo
    assert "VAL-009" in rules_fired  # DOI com sintaxe inválida
    assert "VAL-010" in rules_fired  # Seção inelegível (Editorial)
    assert "VAL-011" in rules_fired  # Seção fronteiriça (Melhores Trabalhos)
    assert "VAL-012" in rules_fired  # Palavra-chave composta preservada sem split
    assert "VAL-013" in rules_fired  # Multi-afiliação ambígua (pipe)
    assert "VAL-014" in rules_fired  # Cobertura afiliação 25% < 50% (marca viés institucional)

    jm = report.journal_metrics[0]
    assert jm.marca_vies_institucional is True
    assert jm.autorias_com_afiliacao == 1
    assert jm.autorias_orcid_invalido == 1
    conn.close()
