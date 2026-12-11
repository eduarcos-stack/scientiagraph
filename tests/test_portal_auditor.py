"""Testes unitários da camada determinística de auditoria de acervos OJS / OAI-PMH."""

from __future__ import annotations

from pathlib import Path

from scientiagraph.bronze.portal_auditor import (
    compare_portal_issues_with_db,
    derive_oai_identify_url,
    derive_ojs_archive_url,
    derive_ojs_current_url,
    fetch_oai_pmh_audit_sample,
    fetch_ojs_archive_issues,
)
from scientiagraph.config import load_config
from scientiagraph.db.connection import connect_db, init_db, utc_now_iso


def test_derive_ojs_and_oai_urls() -> None:
    base = "https://ojs.uel.br/revistas/uel/index.php/informacao"
    assert derive_ojs_archive_url(base) == "https://ojs.uel.br/revistas/uel/index.php/informacao/issue/archive"
    assert derive_ojs_archive_url(base + "/") == "https://ojs.uel.br/revistas/uel/index.php/informacao/issue/archive"
    assert derive_ojs_current_url(base) == "https://ojs.uel.br/revistas/uel/index.php/informacao/issue/current"
    assert derive_oai_identify_url(base + "/oai") == "https://ojs.uel.br/revistas/uel/index.php/informacao/oai?verb=Identify"
    assert derive_ojs_archive_url(None) is None


def test_fetch_ojs_archive_issues_and_compare_with_db(tmp_path: Path) -> None:
    page1 = """
    <html><body>
      <div class="obj_issue_summary">
        <h2><a href="/revistas/uel/index.php/informacao/issue/view/2501">Informação &amp; Informação</a></h2>
        <div class="series">v. 31 n. 3 (2026)</div>
      </div>
      <div class="obj_issue_summary">
        <h2><a href="/revistas/uel/index.php/informacao/issue/view/2404">Informação &amp; Informação</a></h2>
        <div class="series">v. 30 n. 4 (2025)</div>
      </div>
      <div class="obj_issue_summary">
        <h2><a href="/revistas/uel/index.php/informacao/issue/view/2403">Informação &amp; Informação</a></h2>
        <div class="series">v. 30 n. 3 (2025)</div>
      </div>
      <a class="next" href="/revistas/uel/index.php/informacao/issue/archive/2">Próxima</a>
    </body></html>
    """
    page2 = """
    <html><body>
      <div class="obj_issue_summary">
        <h2><a href="/revistas/uel/index.php/informacao/issue/view/2301">Informação &amp; Informação — v. 29 n. 1 (2024)</a></h2>
      </div>
    </body></html>
    """

    def _mock_get(url: str, timeout: float) -> tuple[int, str]:
        if url.endswith("/archive/2"):
            return 200, page2
        return 200, page1

    arch = "https://ojs.uel.br/revistas/uel/index.php/informacao/issue/archive"
    fetched = fetch_ojs_archive_issues(arch, max_pages=3, http_get_text=_mock_get)
    assert fetched["pages_fetched"] == 2
    assert fetched["total_issues_found"] == 4
    assert not fetched["errors"]

    # Monta banco SQLite com 1 fascículo casando por URL (v.30 n.4 2025) e 1 somente no banco (v.28 n.1 2023)
    conn = connect_db(tmp_path / "audit.db")
    init_db(conn, load_config())
    now = utc_now_iso()
    conn.execute(
        "INSERT INTO fasciculo (fas_id, per_id, fas_chave_natural, rotulo_original, ano, volume, numero, url_edicao, created_at) "
        "VALUES ('FAS-1', 'PER-01', '2025-30-4', 'v. 30 n. 4 (2025)', 2025, '30', '4', "
        "'https://ojs.uel.br/revistas/uel/index.php/informacao/issue/view/2404', ?)",
        (now,),
    )
    conn.execute(
        "INSERT INTO fasciculo (fas_id, per_id, fas_chave_natural, rotulo_original, ano, volume, numero, url_edicao, created_at) "
        "VALUES ('FAS-2', 'PER-01', '2023-28-1', 'v. 28 n. 1 (2023)', 2023, '28', '1', "
        "'https://ojs.uel.br/revistas/uel/index.php/informacao/issue/view/2201', ?)",
        (now,),
    )
    conn.execute(
        "INSERT INTO artigo (art_id, per_id, fas_id, id_editorial_principal, ano, titulo_original, titulo_normalizado, elegivel_flag, status_validacao, created_at, updated_at) "
        "VALUES ('ART-1', 'PER-01', 'FAS-1', 'II-1', 2025, 'Artigo Teste', 'artigo teste', 1, 'confirmado', ?, ?)",
        (now, now),
    )
    conn.commit()

    # No recorte 2015-2025: 2026 é ignorado; 2025 v30n4 casa; 2025 v30n3 e 2024 v29n1 ficam somente_no_portal; 2023 fica somente_no_banco
    comp = compare_portal_issues_with_db(conn, "PER-01", fetched["issues"], min_year=2015, max_year=2025)
    assert comp["counts"]["presente_em_ambos"] == 1
    assert comp["counts"]["somente_no_portal"] == 2
    assert comp["counts"]["somente_no_banco"] == 1
    conn.close()


def test_fetch_oai_pmh_audit_sample() -> None:
    xml_id = """<?xml version="1.0" encoding="UTF-8"?>
    <OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">
      <Identify>
        <repositoryName>Informação &amp; Informação</repositoryName>
        <earliestDatestamp>2007-01-01T00:00:00Z</earliestDatestamp>
      </Identify>
    </OAI-PMH>"""
    xml_ls = """<?xml version="1.0" encoding="UTF-8"?>
    <OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">
      <ListIdentifiers>
        <header><identifier>oai:ojs.uel.br:article/1</identifier></header>
        <header><identifier>oai:ojs.uel.br:article/2</identifier></header>
        <header status="deleted"><identifier>oai:ojs.uel.br:article/3</identifier></header>
        <resumptionToken completeListSize="1102">tok123</resumptionToken>
      </ListIdentifiers>
    </OAI-PMH>"""

    def _mock_oai(url: str, timeout: float) -> tuple[int, str]:
        return (200, xml_id) if "verb=Identify" in url else (200, xml_ls)

    res = fetch_oai_pmh_audit_sample(
        "https://ojs.uel.br/revistas/uel/index.php/informacao/oai",
        http_get_text=_mock_oai,
    )
    assert res["identify_ok"] is True
    assert res["repository_name"] == "Informação & Informação"
    assert res["earliest_datestamp"] == "2007-01-01T00:00:00Z"
    assert res["sample_identifiers_count"] == 2
    assert res["complete_list_size"] == 1102
    assert res["has_resumption_token"] is True
    assert not res["errors"]
