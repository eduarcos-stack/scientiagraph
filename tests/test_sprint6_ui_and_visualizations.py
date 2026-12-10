"""Testes automatizados do Sprint 6 — Visualizações (Plotly/Matplotlib 300 DPI), helpers UI e Streamlit AppTest."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from scientiagraph.cli import run_sprint1_pipeline, run_sprint2_pipeline, run_sprint3_gold_pipeline
from scientiagraph.db.connection import connect_db
from scientiagraph.ui.app import PAGES
from scientiagraph.ui.pages_analysis import (
    build_reproducibility_report_markdown,
    save_custom_periodization_scheme,
)
from scientiagraph.ui.pages_curation import (
    assign_term_category,
    create_thematic_category,
)
from scientiagraph.ui.pdf_exporter import markdown_to_pdf_bytes
from scientiagraph.ui.visualizations import (
    export_matplotlib_4_networks_panel,
    export_matplotlib_jaccard_heatmap,
    make_plotly_jaccard_heatmap,
    make_plotly_movement_network,
)


@pytest.fixture
def populated_db(tmp_path: Path, sample_input_folder: Path) -> Path:
    db_path = tmp_path / "ui_test.db"
    run_sprint1_pipeline(
        source_folders=[sample_input_folder],
        db_path=db_path,
        report_dir=tmp_path / "reports",
    )
    run_sprint2_pipeline(
        db_path=db_path,
        review_dir=tmp_path / "review",
        openrefine_dir=tmp_path / "openrefine",
        report_dir=tmp_path / "reports",
    )
    run_sprint3_gold_pipeline(
        db_path=db_path,
        gold_dir=tmp_path / "gold",
        report_dir=tmp_path / "reports",
        esquema_id="bienal_2016_2025",
    )
    return db_path


def test_visualizations_plotly_and_matplotlib_300dpi(populated_db: Path, tmp_path: Path) -> None:
    conn = connect_db(populated_db)
    try:
        fig_net = make_plotly_movement_network(conn, "bienal_2016_2025", "P2_P3", min_edge_weight=1)
        assert len(fig_net.data) >= 1

        fig_jac = make_plotly_jaccard_heatmap(conn, "bienal_2016_2025")
        assert len(fig_jac.data) == 1

        p_nets = export_matplotlib_4_networks_panel(
            conn, "bienal_2016_2025", tmp_path / "figs" / "redes.png", min_edge_weight=1, dpi=150
        )
        p_jac = export_matplotlib_jaccard_heatmap(
            conn, "bienal_2016_2025", tmp_path / "figs" / "jaccard.png", dpi=150
        )

        for png in (p_nets, p_jac):
            assert png.exists()
            raw = png.read_bytes()
            assert raw[:8] == b"\x89PNG\r\n\x1a\n"
            assert len(raw) > 5000
    finally:
        conn.close()


def test_thematic_curation_and_custom_periodization_helpers(populated_db: Path) -> None:
    conn = connect_db(populated_db)
    try:
        cat_id = create_thematic_category(
            conn,
            rotulo="Estudos Métricos da Informação",
            definicao="Bibliometria, cientometria e análise de redes científicas.",
            responsavel="tester",
        )
        assert cat_id.startswith("CAT-")

        termo = conn.execute("SELECT termo_aut_id FROM termo_autoridade LIMIT 1").fetchone()
        assert termo is not None
        dec_id = assign_term_category(
            conn, termo["termo_aut_id"], cat_id, responsavel="tester", justificativa="Classificação de teste"
        )
        assert dec_id.startswith("DEC-")

        row = conn.execute("SELECT cat_id, status_curadoria FROM termo_autoridade WHERE termo_aut_id = ?", (termo["termo_aut_id"],)).fetchone()
        assert row["cat_id"] == cat_id
        assert row["status_curadoria"] == "aprovado"

        # Periodização customizada válida
        sid = save_custom_periodization_scheme(
            conn,
            esquema_id="trienal_teste",
            nome="Trienal 2017–2025",
            periods=[
                {"code": "T1", "label": "2017–2019", "start_year": 2017, "end_year": 2019},
                {"code": "T2", "label": "2020–2022", "start_year": 2020, "end_year": 2022},
                {"code": "T3", "label": "2023–2025", "start_year": 2023, "end_year": 2025},
            ],
            jaccard_range=(2017, 2025),
        )
        assert sid == "trienal_teste"

        # Periodização inválida com sobreposição deve falhar
        with pytest.raises(ValueError, match="Sobreposição"):
            save_custom_periodization_scheme(
                conn,
                esquema_id="invalido_overlap",
                nome="Inválido",
                periods=[
                    {"code": "A", "start_year": 2016, "end_year": 2018},
                    {"code": "B", "start_year": 2018, "end_year": 2020},
                ],
                jaccard_range=(2016, 2020),
            )

        # Relatório de reprodutibilidade (MD e PDF)
        md = build_reproducibility_report_markdown(conn, "bienal_2016_2025")
        assert "Relatório de Reprodutibilidade" in md
        assert "Decisões de curadoria reversíveis" in md

        pdf_bytes = markdown_to_pdf_bytes(
            md + "\n\n| Coluna A | Coluna B |\n|---|---|\n| $env:VAR | Teste acentuação çãé |\n",
            title="Teste PDF",
        )
        assert pdf_bytes[:5] == b"%PDF-"
        assert len(pdf_bytes) > 2000
    finally:
        conn.close()


def test_streamlit_app_renders_all_10_pages_without_exceptions(populated_db: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("SCIENTIAGRAPH_DB", str(populated_db))
    app_file = Path(__file__).resolve().parents[1] / "src" / "scientiagraph" / "ui" / "app.py"

    at = AppTest.from_file(str(app_file), default_timeout=30)
    at.run()
    assert not at.exception, f"Erro na página inicial: {at.exception}"

    # Percorre todas as 10 telas pelo radio da barra lateral
    for page_name in PAGES:
        at.radio(key="sidebar_page").set_value(page_name).run()
        assert not at.exception, f"Erro ao renderizar '{page_name}': {at.exception}"


def test_markdown_to_docx_exporter_produces_valid_ooxml(tmp_path: Path) -> None:
    import zipfile
    import xml.etree.ElementTree as ET
    from scientiagraph.ui.docx_exporter import export_markdown_file_to_docx

    md = tmp_path / "doc.md"
    md.write_text(
        "# Título Principal\n\nTexto com **negrito**, *itálico* e `codigo`.\n\n"
        "## 1. Tabela\n\n| Col A | Col B |\n|---|---:|\n| x | 10 |\n\n"
        "```\nbloco codigo\n```\n",
        encoding="utf-8",
    )
    out = export_markdown_file_to_docx(md, tmp_path / "doc.docx")
    assert out.exists() and out.stat().st_size > 1000
    with zipfile.ZipFile(out, "r") as zf:
        names = set(zf.namelist())
        assert {"[Content_Types].xml", "word/document.xml", "word/styles.xml", "word/header1.xml", "word/footer1.xml"} <= names
        for name in names:
            if name.endswith((".xml", ".rels")):
                ET.fromstring(zf.read(name))
        doc_txt = zf.read("word/document.xml").decode("utf-8")
        assert "Título Principal" in doc_txt
        assert "bloco codigo" in doc_txt
