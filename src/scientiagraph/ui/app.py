"""Aplicação Streamlit do ScientiaGraph — Dual Backend (SQLite local + PostgreSQL/Supabase) e Modo B (Cloud)."""

from __future__ import annotations

import hmac
import os
import sys
from pathlib import Path

import streamlit as st

# Garante resolução do pacote `scientiagraph` mesmo sem instalação editable (incl. Streamlit Cloud)
_SRC_DIR = Path(__file__).resolve().parents[2]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from scientiagraph import __version__
from scientiagraph.config import load_config
from scientiagraph.db.backend import is_postgres_url, table_exists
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


def _get_secret_or_env(key: str, default: str = "") -> str:
    val = os.environ.get(key, "").strip()
    if val:
        return val
    try:
        sec_val = st.secrets.get(key, "")
        if sec_val:
            return str(sec_val).strip()
    except Exception:
        pass
    return default


def _require_cloud_login_if_configured() -> bool:
    """Modo B (Streamlit Cloud): exibe tela de acesso por senha + nome do revisor quando `SCIENTIAGRAPH_APP_PASSWORD` está definido."""
    expected_pw = _get_secret_or_env("SCIENTIAGRAPH_APP_PASSWORD")
    if not expected_pw:
        return True
    if st.session_state.get("sg_authenticated"):
        return True

    st.title("ScientiaGraph — Acesso do Grupo PBL 3")
    st.caption("Ambiente colaborativo com persistência PostgreSQL/Supabase. Identifique-se para registrar autoria das decisões de curadoria.")
    with st.form("form_cloud_login"):
        reviewer = st.text_input("Seu nome / identificador de revisor", placeholder="Ex.: Eduardo / Maria / João")
        password = st.text_input("Senha do grupo", type="password")
        submitted = st.form_submit_button("Entrar", type="primary")
        if submitted:
            if not reviewer.strip():
                st.error("Informe seu nome de revisor para rastreabilidade das decisões.")
            elif hmac.compare_digest(password.strip(), expected_pw):
                st.session_state["sg_authenticated"] = True
                st.session_state["sg_reviewer"] = reviewer.strip()
                st.rerun()
            else:
                st.error("Senha incorreta.")
    return False


def main() -> None:
    st.set_page_config(
        page_title="ScientiaGraph — Curadoria e Análise de Redes Científicas",
        page_icon="🕸️",
        layout="wide",
    )

    if not _require_cloud_login_if_configured():
        return

    pg_url = _get_secret_or_env("SCIENTIAGRAPH_DATABASE_URL")
    default_db = _get_secret_or_env("SCIENTIAGRAPH_DB", "data/scientiagraph.db")
    use_cloud_pg = is_postgres_url(pg_url)

    with st.sidebar:
        st.title("ScientiaGraph")
        st.caption(f"PBL 3 — PPGCI/UFES | v{__version__}")

        if use_cloud_pg:
            st.success("Backend: PostgreSQL (Supabase)")
            db_target: Path | str = pg_url
        else:
            db_str = st.text_input("Banco SQLite", value=default_db, key="sidebar_db_path")
            db_target = Path(db_str)

        reviewer_default = st.session_state.get("sg_reviewer", "pesquisador")
        st.session_state["sg_reviewer"] = st.text_input("Revisor ativo", value=reviewer_default, key="sidebar_reviewer")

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

    conn = connect_db(db_target)
    try:
        if not table_exists(conn, "periodico"):
            init_db(conn, load_config())

        if selected == PAGES[0]:
            render_quality_dashboard(conn)
        elif selected == PAGES[1]:
            render_corpus_import(conn, db_target)
        elif selected == PAGES[2]:
            render_record_explorer(conn)
        elif selected == PAGES[3]:
            render_author_disambiguation(conn)
        elif selected == PAGES[4]:
            render_institutional_reconciliation(conn)
        elif selected == PAGES[5]:
            render_thematic_curation(conn)
        elif selected == PAGES[6]:
            render_temporal_config(conn, db_target)
        elif selected == PAGES[7]:
            render_networks_and_matrices(conn, db_target)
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
