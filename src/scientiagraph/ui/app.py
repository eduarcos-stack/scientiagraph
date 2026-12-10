"""Aplicação local Streamlit do ScientiaGraph (§12 — todas as 10 telas)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import streamlit as st

# Garante resolução do pacote `scientiagraph` mesmo sem instalação editable
_SRC_DIR = Path(__file__).resolve().parents[2]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from scientiagraph import __version__
from scientiagraph.config import load_config
from scientiagraph.db.connection import connect_db, init_db
from scientiagraph.semantic.memory_guard import get_memory_snapshot
from scientiagraph.ui.pages_analysis import (
    render_decision_history,
    render_exports_and_reports,
    render_networks_and_matrices,
    render_temporal_config,
)
from scientiagraph.ui.pages_curation import (
    render_author_disambiguation,
    render_corpus_import,
    render_institutional_reconciliation,
    render_quality_dashboard,
    render_record_explorer,
    render_thematic_curation,
)
from scientiagraph.ui.pages_studio import render_batch_studio

PAGES = [
    "1. Dashboard de qualidade",
    "2. Importação e gestão do corpus",
    "3. Explorador de registros",
    "4. Desambiguação de autores",
    "5. Reconciliação institucional",
    "6. Curadoria temática",
    "7. Configuração da análise temporal",
    "8. Visualizações de redes e matrizes",
    "9. Histórico de decisões",
    "10. Exportação de dados e relatórios",
    "11. Estúdio de curadoria em lote & APIs",
]


def main() -> None:
    st.set_page_config(
        page_title="ScientiaGraph — Curadoria e Análise de Redes Científicas",
        page_icon="🕸️",
        layout="wide",
    )

    default_db = os.environ.get("SCIENTIAGRAPH_DB", "data/scientiagraph.db")
    with st.sidebar:
        st.title("ScientiaGraph")
        st.caption(f"PBL 3 — PPGCI/UFES | v{__version__}")
        db_str = st.text_input("Banco SQLite", value=default_db, key="sidebar_db_path")
        selected = st.radio("Navegação", PAGES, index=0, key="sidebar_page")
        st.divider()
        try:
            mem = get_memory_snapshot()
            st.caption(
                f"RAM livre: **{mem.available_ram_mb:.0f} MB** / {mem.total_ram_mb:.0f} MB "
                f"(guarda sem swap ativo)"
            )
        except Exception:
            pass
        st.caption(
            "Princípios: Bronze imutável · IA nunca edita corpus canônico · Curadoria reversível."
        )

    db_path = Path(db_str)
    conn = connect_db(db_path)
    try:
        # Inicializa schema se o banco estiver vazio (sem sobrescrever dados existentes)
        has_tables = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='periodico'"
        ).fetchone()[0]
        if not has_tables:
            init_db(conn, load_config())

        if selected == PAGES[0]:
            render_quality_dashboard(conn)
        elif selected == PAGES[1]:
            render_corpus_import(conn, db_path)
        elif selected == PAGES[2]:
            render_record_explorer(conn)
        elif selected == PAGES[3]:
            render_author_disambiguation(conn)
        elif selected == PAGES[4]:
            render_institutional_reconciliation(conn)
        elif selected == PAGES[5]:
            render_thematic_curation(conn)
        elif selected == PAGES[6]:
            render_temporal_config(conn, db_path)
        elif selected == PAGES[7]:
            render_networks_and_matrices(conn)
        elif selected == PAGES[8]:
            render_decision_history(conn)
        elif selected == PAGES[9]:
            render_exports_and_reports(conn)
        elif selected == PAGES[10]:
            render_batch_studio(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
