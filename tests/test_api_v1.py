"""Testes de integração da camada REST FastAPI (`/api/v1/...`) do ScientiaGraph."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scientiagraph.api.main import create_app
from scientiagraph.cli import run_sprint1_pipeline, run_sprint2_pipeline
from scientiagraph.db.connection import connect_db, utc_now_iso
from tests.conftest import build_sample_workbook


@pytest.fixture()
def api_db(tmp_path: Path, sample_input_folder: Path) -> Path:
    """Cria um banco SQLite isolado com Sprint 1 + Sprint 2 e um artigo RACB sem DOI/afiliação/ORCID/palavras-chave."""
    # Adiciona planilha RACB com metadados deliberadamente ausentes para testar semiótica `null` ≠ `0`/`""`
    build_sample_workbook(
        sample_input_folder / "RACB_2015_2025_auditoria.xlsx",
        artigos_rows=[
            [
                "RACB-999",
                "Artigo sem DOI nem afiliação",
                "Ana Sem Afiliação",
                1,
                None,
                None,
                None,
                "2022-05-10",
                "Artigos",
                "v. 27 n. 1 (2022)",
                None,
                None,
                2022,
                "27",
                "1",
                "1-15",
                "por",
                None,
                "https://revista.acbsc.org.br/racb/article/view/999",
                "oai:racb:article/999",
                "oai_dc",
                "2026-10-23",
                None,
            ]
        ],
        autorias_rows=[
            [
                "RACB-999-A1",
                "RACB-999",
                1,
                "Ana Sem Afiliação",
                "Afiliação, Ana Sem",
                None,
                0,
                "ausente nas fontes estruturadas",
                None,
                None,
                "2026-10-23",
            ]
        ],
        kw_rows=[],
        edicoes_rows=[["v. 27 n. 1 (2022)", 2022, "27", "1", None, None, 1]],
    )

    db_path = tmp_path / "api_test.db"
    run_sprint1_pipeline([sample_input_folder], db_path, tmp_path / "reports")
    run_sprint2_pipeline(db_path, tmp_path / "rev", tmp_path / "or", tmp_path / "reports")

    # Garante 2 variantes da UFES com ocorrências reais na Camada Silver para testar clustering + fusão + reversão via API
    conn = connect_db(db_path)
    try:
        now = utc_now_iso()
        conn.execute(
            """
            INSERT OR IGNORE INTO instituicao (
                ins_id, nome_canonico, sigla, variantes_json, pais, ativo, status_curadoria, created_at, updated_at
            ) VALUES
                ('INS-CLU-A', 'Universidade Federal do Espírito Santo', 'UFES', '[]', 'Brasil', 1, 'pendente', ?, ?),
                ('INS-CLU-B', 'UNIVERSIDADE FEDERAL DO ESPIRITO SANTO', NULL, '[]', 'Brasil', 1, 'pendente', ?, ?)
            """,
            (now, now, now, now),
        )
        oco_rows = conn.execute("SELECT oco_id FROM ocorrencia_autoria ORDER BY oco_id LIMIT 2").fetchall()
        assert len(oco_rows) == 2
        conn.execute(
            """
            INSERT OR REPLACE INTO ocorrencia_instituicao (
                oco_ins_id, oco_id, ordem_afiliacao, afiliacao_segmento_original,
                afiliacao_normalizada, ins_id, metodo_reconciliacao, origem_camada, status_validacao
            ) VALUES
                ('OCOINS-TEST-A', ?, 98, 'Universidade Federal do Espírito Santo', 'Universidade Federal do Espírito Santo', 'INS-CLU-A', 'exata', 'normalizado', 'pendente'),
                ('OCOINS-TEST-B', ?, 99, 'UNIVERSIDADE FEDERAL DO ESPIRITO SANTO', 'UNIVERSIDADE FEDERAL DO ESPIRITO SANTO', 'INS-CLU-B', 'exata', 'normalizado', 'pendente')
            """,
            (oco_rows[0]["oco_id"], oco_rows[1]["oco_id"]),
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


@pytest.fixture()
def client_modo_a(api_db: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("SCIENTIAGRAPH_DB", str(api_db))
    monkeypatch.delenv("SCIENTIAGRAPH_DATABASE_URL", raising=False)
    monkeypatch.delenv("SCIENTIAGRAPH_APP_PASSWORD", raising=False)
    return TestClient(create_app())


def test_health_modo_a(client_modo_a: TestClient) -> None:
    res = client_modo_a.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["backend"] == "sqlite"
    assert body["auth_required"] is False
    assert body["articles_count"] >= 2
    assert body["journals_active"] >= 2


def test_modo_b_auth_gate_and_login(api_db: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SCIENTIAGRAPH_DB", str(api_db))
    monkeypatch.delenv("SCIENTIAGRAPH_DATABASE_URL", raising=False)
    monkeypatch.setenv("SCIENTIAGRAPH_APP_PASSWORD", "segredo-pbl3-teste")
    client = TestClient(create_app())

    # Health sempre público, sinalizando auth_required=True
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["auth_required"] is True

    # Sem token -> 401 sanitizado
    unauth = client.get("/api/v1/dashboard/quality")
    assert unauth.status_code == 401
    assert "error" in unauth.json()
    assert "Traceback" not in unauth.text

    # Senha errada -> 401
    bad = client.post("/api/v1/auth/login", json={"reviewer": "Eduardo", "password": "errada"})
    assert bad.status_code == 401

    # Senha correta -> token válido
    ok = client.post(
        "/api/v1/auth/login",
        json={"reviewer": "Eduardo", "password": "segredo-pbl3-teste"},
    )
    assert ok.status_code == 200
    token = ok.json()["token"]
    assert ok.json()["reviewer"] == "Eduardo"

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["reviewer"] == "Eduardo"

    dash = client.get("/api/v1/dashboard/quality", headers={"Authorization": f"Bearer {token}"})
    assert dash.status_code == 200


def test_dashboard_quality_and_absent_fields_are_null(client_modo_a: TestClient) -> None:
    res = client_modo_a.get("/api/v1/dashboard/quality")
    assert res.status_code == 200
    data = res.json()

    assert data["totals"]["periodicos"] == 17
    assert data["totals"]["regras_validacao"] == 14
    assert len(data["journals"]) == 17
    assert len(data["rules"]) == 14

    # Periódico RACB tem 1 artigo sem DOI/afiliação/ORCID: cobertura_* DEVE ser null (nunca 0)
    racb = next(j for j in data["journals"] if j["sigla"] == "RACB")
    assert racb["artigos"] == 1
    assert racb["cobertura_doi_pct"] is None
    assert racb["cobertura_institucional_pct"] is None
    assert racb["cobertura_orcid_pct"] is None


def test_articles_pagination_and_null_semiotics(client_modo_a: TestClient) -> None:
    # Paginação page_size=1
    p1 = client_modo_a.get("/api/v1/articles?page=1&page_size=1")
    assert p1.status_code == 200
    b1 = p1.json()
    assert b1["page"] == 1
    assert b1["page_size"] == 1
    assert b1["total"] >= 2
    assert b1["total_pages"] == b1["total"]
    assert len(b1["items"]) == 1

    # Artigo RACB sem metadados: ausências trafegam estritamente como `None` (`null`), nunca `""` ou `0`
    res = client_modo_a.get("/api/v1/articles?journal=RACB&page=1&page_size=10")
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) == 1
    art = items[0]
    assert art["doi_observado"] is None
    assert art["doi_normalizado"] is None
    assert art["afiliacao_observada"] is None
    assert art["afiliacao_normalizada"] is None
    assert art["orcid_observado"] is None
    assert art["orcid_normalizado"] is None
    assert art["palavras_chave_observadas"] is None
    assert art["palavras_chave_normalizadas"] is None

    # Proveniência real com Bloco II + payload Bronze + 404 sanitizado
    prov = client_modo_a.get(f"/api/v1/articles/{art['art_id']}/provenance")
    assert prov.status_code == 200
    prov_body = prov.json()
    assert prov_body["art_id"] == art["art_id"]
    assert prov_body["proveniencia_bloco2"]["arquivo_origem"] is not None
    assert isinstance(prov_body["payload_bronze_json"], dict)

    not_found = client_modo_a.get("/api/v1/articles/ART-INEXISTENTE/provenance")
    assert not_found.status_code == 404
    assert "error" in not_found.json()
    assert "Traceback" not in not_found.text


def test_curation_cluster_decision_and_revert_flow(client_modo_a: TestClient, api_db: Path) -> None:
    # 1. Lista clusters e verifica read_only=True na sugestão externa
    cl_res = client_modo_a.get("/api/v1/curation/clusters?tipo=instituicao&metodo=fingerprint")
    assert cl_res.status_code == 200
    clusters = cl_res.json()
    assert len(clusters) >= 1
    ufes_cluster = next(
        (
            c
            for c in clusters
            if "espirito santo" in c["canonico_proposto"].lower()
            or "espírito santo" in c["canonico_proposto"].lower()
        ),
        clusters[0],
    )
    assert ufes_cluster["sugestao_externa"]["read_only"] is True
    variant_ids = [v["id"] for v in ufes_cluster["variantes"]]
    assert len(variant_ids) >= 2

    # 2. Justificativa curta/vazia é rejeitada (422)
    bad_dec = client_modo_a.post(
        f"/api/v1/curation/clusters/{ufes_cluster['cluster_id']}/decide",
        json={
            "tipo": "instituicao",
            "canonical_id": ufes_cluster["canonico_id"],
            "selected_variant_ids": variant_ids,
            "canonical_label": ufes_cluster["canonico_proposto"],
            "reviewer": "Eduardo",
            "justification": "ok",
        },
    )
    assert bad_dec.status_code == 422

    # 3. Decisão válida retorna DEC-xxxx
    dec = client_modo_a.post(
        f"/api/v1/curation/clusters/{ufes_cluster['cluster_id']}/decide",
        json={
            "tipo": "instituicao",
            "canonical_id": ufes_cluster["canonico_id"],
            "selected_variant_ids": variant_ids,
            "canonical_label": "Universidade Federal do Espírito Santo",
            "reviewer": "Eduardo",
            "justification": "Variantes confirmadas como grafias equivalentes da UFES na Camada Silver.",
        },
    )
    assert dec.status_code == 200
    dec_body = dec.json()
    dec_id = dec_body["dec_id"]
    assert dec_id.startswith("DEC-")
    assert dec_body["merged_count"] >= 1

    # 4. Decisão aparece no histórico /decisions como ativa
    hist = client_modo_a.get("/api/v1/decisions")
    assert hist.status_code == 200
    found = next(d for d in hist.json() if d["dec_id"] == dec_id)
    assert found["status"] == "ativa"
    assert found["revisor"] == "Eduardo"

    # 5. Reversão em 1 clique restaura instituições inativadas
    rev = client_modo_a.post(
        f"/api/v1/decisions/{dec_id}/revert",
        json={
            "reviewer": "Eduardo",
            "justification": "Reversão de teste automatizado para comprovar integridade.",
        },
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "revertida"

    conn = connect_db(api_db)
    try:
        inactive = conn.execute(
            "SELECT COUNT(*) FROM instituicao WHERE ins_id IN ('INS-CLU-A', 'INS-CLU-B') AND ativo = 0"
        ).fetchone()[0]
        assert inactive == 0
    finally:
        conn.close()


def test_gold_endpoints_and_reproducibility_export(client_modo_a: TestClient) -> None:
    cfg = client_modo_a.get("/api/v1/gold/config")
    assert cfg.status_code == 200
    assert len(cfg.json()["schemes"]) >= 1

    run = client_modo_a.post("/api/v1/gold/run", json={"esquema_id": "P1–P5"})
    assert run.status_code == 200
    assert run.json()["esquema_id"] == "bienal_2016_2025"

    net = client_modo_a.get("/api/v1/gold/networks?esquema_id=P1–P5&subset=all17")
    assert net.status_code == 200
    assert len(net.json()["nodes"]) == 17

    jac = client_modo_a.get("/api/v1/gold/jaccard?esquema_id=P1–P5")
    assert jac.status_code == 200
    jac_body = jac.json()
    for idx in range(len(jac_body["journals"])):
        assert jac_body["matrix"][idx][idx]["value"] is None

    abd = client_modo_a.get("/api/v1/gold/abductive")
    assert abd.status_code == 200
    assert len(abd.json()["blocks"]) == 4

    exp = client_modo_a.get("/api/v1/exports/reproducibility-md")
    assert exp.status_code == 200
    assert "ScientiaGraph" in exp.text


def test_remaining_six_screens_endpoints(client_modo_a: TestClient) -> None:
    # Tela 2 — Bronze & Portais OJS
    br = client_modo_a.get("/api/v1/bronze/overview")
    assert br.status_code == 200
    br_body = br.json()
    assert br_body["total_files"] >= 1
    assert len(br_body["portals"]) == 17

    # Tela 4 — Fila VAL-008
    v8 = client_modo_a.get("/api/v1/curation/authors/val008")
    assert v8.status_code == 200
    assert isinstance(v8.json(), list)

    # Tela 5 — Instituições & Endogenia (RACB sem afiliação -> cobertura_institucional_pct is None)
    ins = client_modo_a.get("/api/v1/curation/institutions?page=1&page_size=10")
    assert ins.status_code == 200
    ins_body = ins.json()
    assert ins_body["total_active"] >= 2
    assert len(ins_body["endogeny"]) == 17
    racb_end = next(e for e in ins_body["endogeny"] if e["sigla"] == "RACB")
    assert racb_end["cobertura_institucional_pct"] is None
    assert racb_end["ressalva_lt_50"] is True

    # Tela 6 — Curadoria Temática (criar categoria + listar termos + atribuir com DEC)
    cat = client_modo_a.post(
        "/api/v1/curation/thematic/categories",
        json={"rotulo": "Estudos Métricos da Informação", "definicao": "Bibliometria e redes", "reviewer": "Eduardo"},
    )
    assert cat.status_code == 200
    cat_id = cat.json()["cat_id"]

    thm = client_modo_a.get("/api/v1/curation/thematic/overview?page=1&page_size=10")
    assert thm.status_code == 200
    thm_body = thm.json()
    assert any(c["cat_id"] == cat_id for c in thm_body["categories"])
    if thm_body["terms"]["items"]:
        tid = thm_body["terms"]["items"][0]["termo_aut_id"]
        asg = client_modo_a.post(
            f"/api/v1/curation/thematic/terms/{tid}/assign",
            json={"cat_id": cat_id, "reviewer": "Eduardo", "justification": "Classificação de teste no TBCI."},
        )
        assert asg.status_code == 200
        assert asg.json()["dec_id"].startswith("DEC-")

    # Tela 7 — Sensibilidade & Modelo Nulo
    client_modo_a.post("/api/v1/gold/run", json={"esquema_id": "bienal_2016_2025"})
    sens = client_modo_a.get("/api/v1/gold/sensitivity?esquema_id=bienal_2016_2025")
    assert sens.status_code == 200
    assert "corpus_atual_completo" in sens.json()["cenarios"]

    nm = client_modo_a.post(
        "/api/v1/gold/null-model",
        json={"esquema_id": "bienal_2016_2025", "n_permutations": 20, "seed": 42},
    )
    assert nm.status_code == 200
    assert "por_transicao" in nm.json()
    assert "top_15_fluxos_direcionados" in nm.json()

    # Tela 10 — Catálogo, DOCX Word A4 e Manifesto JSON
    ecat = client_modo_a.get("/api/v1/exports/catalog?esquema_id=bienal_2016_2025")
    assert ecat.status_code == 200
    assert ecat.json()["artigos"] >= 2

    docx = client_modo_a.get("/api/v1/exports/reproducibility-docx?esquema_id=bienal_2016_2025")
    assert docx.status_code == 200
    assert docx.content[:2] == b"PK"

    man = client_modo_a.get("/api/v1/exports/manifest-json?esquema_id=bienal_2016_2025")
    assert man.status_code == 200
    assert man.json()["platform"] == "ScientiaGraph"


def test_spa_static_serving_and_api_404_isolation(api_db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><html><body>ScientiaGraph SPA</body></html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log('ok');", encoding="utf-8")

    monkeypatch.setenv("SCIENTIAGRAPH_DB", str(api_db))
    monkeypatch.delenv("SCIENTIAGRAPH_DATABASE_URL", raising=False)
    monkeypatch.delenv("SCIENTIAGRAPH_APP_PASSWORD", raising=False)
    monkeypatch.setenv("SCIENTIAGRAPH_FRONTEND_DIST", str(dist))

    client = TestClient(create_app())
    root = client.get("/")
    assert root.status_code == 200
    assert "ScientiaGraph SPA" in root.text

    asset = client.get("/assets/app.js")
    assert asset.status_code == 200
    assert "console.log" in asset.text

    # Rota desconhecida sob /api/ continua devolvendo 404 JSON (nunca HTML do SPA)
    api_404 = client.get("/api/v1/nao-existe")
    assert api_404.status_code == 404
    assert "error" in api_404.json()
