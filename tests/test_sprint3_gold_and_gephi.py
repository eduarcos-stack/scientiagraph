"""Testes matemáticos e de exportação da Camada Gold (Sprint 3)."""

from __future__ import annotations

import csv
import xml.etree.ElementTree as ET
from pathlib import Path

import networkx as nx
import pandas as pd

from scientiagraph.cli import (
    run_sprint1_pipeline,
    run_sprint2_pipeline,
    run_sprint3_gold_pipeline,
)
from scientiagraph.db.connection import connect_db
from tests.conftest import build_sample_workbook


def _build_gold_fixture_folder(base: Path) -> Path:
    """Cria 2 periódicos (EB e II) com trajetórias conhecidas em 2015–2025 para validar contas exatas.

    Autor A (ORCID ...0097):
      - 2015 (fora do bienal 2016-2025, mas preservado na Silver): EB-1
      - P1 (2016-2017): EB-2 (2016) e EB-3 (2017) -> 2 artigos em EB em P1
      - P2 (2018-2019): II-1 (2018), II-2 (2019) e EB-4 (2018) -> deve contar 1x EB->II (nova) e 0 autolaço EB->EB!
      - P3 (2020-2021): EB-5 (2020) -> II->EB (recorrente, pois já esteve em EB em P1!)
    Autor B (ORCID ...3700):
      - P1 (2016-2017): EB-2 (coautor em 2016)
      - P2 (2018-2019): II-1 (2018) -> 1x EB->II (nova)
      - P4 (2022-2023): II-3 (2022)
      - P5 (2024-2025): EB-6 (2024) -> 1x II->EB (recorrente)
    Autor C (ORCID ...233X):
      - P1 (2016-2017): II-0 (2017) -> exclusivo de II (2016-2025)
    """
    folder = base / "gold_fixture"
    folder.mkdir()

    build_sample_workbook(
        folder / "PBL3_eb_2015-2025_parcial.xlsx",
        artigos_rows=[
            ["EB-1", "Artigo 2015 fora do bienal", "Autor A", 1, "Redes", None, "10.5007/eb.1", "2015-03-01", "Artigos", "v. 20 (2015)", None, "https://eb/2015", 2015, "20", "1", "1-10", "por", None, "https://eb/1", "oai:eb:1", "oai_dc", "2026-10-23", "oai_dc"],
            ["EB-2", "Artigo 2016 P1", "Autor A; Autor B", 2, "Redes", None, "10.5007/eb.2", "2016-03-01", "Artigos", "v. 21 (2016)", None, "https://eb/2016", 2016, "21", "1", "1-10", "por", None, "https://eb/2", "oai:eb:2", "oai_dc", "2026-10-23", "oai_dc"],
            ["EB-3", "Artigo 2017 P1", "Autor A", 1, "Redes", None, "10.5007/eb.3", "2017-03-01", "Artigos", "v. 22 (2017)", None, "https://eb/2017", 2017, "22", "1", "1-10", "por", None, "https://eb/3", "oai:eb:3", "oai_dc", "2026-10-23", "oai_dc"],
            ["EB-4", "Artigo 2018 P2", "Autor A", 1, "Redes", None, "10.5007/eb.4", "2018-03-01", "Artigos", "v. 23 (2018)", None, "https://eb/2018", 2018, "23", "1", "1-10", "por", None, "https://eb/4", "oai:eb:4", "oai_dc", "2026-10-23", "oai_dc"],
            ["EB-5", "Artigo 2020 P3", "Autor A", 1, "Redes", None, "10.5007/eb.5", "2020-03-01", "Artigos", "v. 25 (2020)", None, "https://eb/2020", 2020, "25", "1", "1-10", "por", None, "https://eb/5", "oai:eb:5", "oai_dc", "2026-10-23", "oai_dc"],
            ["EB-6", "Artigo 2024 P5", "Autor B", 1, "Redes", None, "10.5007/eb.6", "2024-03-01", "Artigos", "v. 29 (2024)", None, "https://eb/2024", 2024, "29", "1", "1-10", "por", None, "https://eb/6", "oai:eb:6", "oai_dc", "2026-10-23", "oai_dc"],
        ],
        autorias_rows=[
            ["EB-1-A1", "EB-1", 1, "Autor A", "A, Autor", "UFSC", 1, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-10-23"],
            ["EB-2-A1", "EB-2", 1, "Autor A", "A, Autor", "UFSC", 1, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-10-23"],
            ["EB-2-A2", "EB-2", 2, "Autor B", "B, Autor", "UFES", 1, "oai_marcxml", "0000-0001-5109-3700", "pagina", "2026-10-23"],
            ["EB-3-A1", "EB-3", 1, "Autor A", "A, Autor", "UFSC", 1, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-10-23"],
            ["EB-4-A1", "EB-4", 1, "Autor A", "A, Autor", "UFSC", 1, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-10-23"],
            ["EB-5-A1", "EB-5", 1, "Autor A", "A, Autor", "UFSC", 1, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-10-23"],
            ["EB-6-A1", "EB-6", 1, "Autor B", "B, Autor", "UFES", 1, "oai_marcxml", "0000-0001-5109-3700", "pagina", "2026-10-23"],
        ],
        kw_rows=[["EB-2", 1, "Redes", "pt-BR", "oai_dc", "2026-10-23"]],
        edicoes_rows=[
            ["v. 20 (2015)", "https://eb/2015", 1],
            ["v. 21 (2016)", "https://eb/2016", 1],
            ["v. 22 (2017)", "https://eb/2017", 1],
            ["v. 23 (2018)", "https://eb/2018", 1],
            ["v. 25 (2020)", "https://eb/2020", 1],
            ["v. 29 (2024)", "https://eb/2024", 1],
        ],
    )

    build_sample_workbook(
        folder / "PBL3_ii_2015-2025_parcial.xlsx",
        artigos_rows=[
            ["II-0", "Artigo II 2017 P1", "Autor C", 1, "Redes", None, "10.5433/ii.0", "2017-03-01", "Artigos", "v. 22 (2017)", None, "https://ii/2017", 2017, "22", "1", "1-10", "por", None, "https://ii/0", "oai:ii:0", "oai_dc", "2026-10-23", "oai_dc"],
            ["II-1", "Artigo II 2018 P2", "Autor A; Autor B", 2, "Redes", None, "10.5433/ii.1", "2018-03-01", "Artigos", "v. 23 (2018)", None, "https://ii/2018", 2018, "23", "1", "1-10", "por", None, "https://ii/1", "oai:ii:1", "oai_dc", "2026-10-23", "oai_dc"],
            ["II-2", "Artigo II 2019 P2", "Autor A", 1, "Redes", None, "10.5433/ii.2", "2019-03-01", "Artigos", "v. 24 (2019)", None, "https://ii/2019", 2019, "24", "1", "1-10", "por", None, "https://ii/2", "oai:ii:2", "oai_dc", "2026-10-23", "oai_dc"],
            ["II-3", "Artigo II 2022 P4", "Autor B", 1, "Redes", None, "10.5433/ii.3", "2022-03-01", "Artigos", "v. 27 (2022)", None, "https://ii/2022", 2022, "27", "1", "1-10", "por", None, "https://ii/3", "oai:ii:3", "oai_dc", "2026-10-23", "oai_dc"],
        ],
        autorias_rows=[
            ["II-0-A1", "II-0", 1, "Autor C", "C, Autor", "UEL", 1, "oai_marcxml", "0000-0002-1694-233X", "pagina", "2026-10-23"],
            ["II-1-A1", "II-1", 1, "Autor A", "A, Autor", "UFSC", 1, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-10-23"],
            ["II-1-A2", "II-1", 2, "Autor B", "B, Autor", "UFES", 1, "oai_marcxml", "0000-0001-5109-3700", "pagina", "2026-10-23"],
            ["II-2-A1", "II-2", 1, "Autor A", "A, Autor", "UFSC", 1, "oai_marcxml", "0000-0002-1825-0097", "pagina", "2026-10-23"],
            ["II-3-A1", "II-3", 1, "Autor B", "B, Autor", "UFES", 1, "oai_marcxml", "0000-0001-5109-3700", "pagina", "2026-10-23"],
        ],
        kw_rows=[["II-1", 1, "Redes", "pt-BR", "oai_dc", "2026-10-23"]],
        edicoes_rows=[
            ["v. 22 (2017)", "https://ii/2017", 1],
            ["v. 23 (2018)", "https://ii/2018", 1],
            ["v. 24 (2019)", "https://ii/2019", 1],
            ["v. 27 (2022)", "https://ii/2022", 1],
        ],
    )
    return folder


def test_gold_movements_node_sizing_layout_jaccard_and_gephi(tmp_path: Path) -> None:
    folder = _build_gold_fixture_folder(tmp_path)
    db_path = tmp_path / "gold.db"

    run_sprint1_pipeline([folder], db_path, tmp_path / "r1")
    run_sprint2_pipeline(db_path, tmp_path / "rev", tmp_path / "or", tmp_path / "r2")
    res = run_sprint3_gold_pipeline(db_path, tmp_path / "gold", tmp_path / "r3", esquema_id="bienal_2016_2025")

    # 1. Registro de 2015 preservado na Silver e fora da presença bienal 2016-2025
    assert res["presence"]["ocorrencias_fora_do_esquema_preservadas_na_silver"] == 1
    conn = connect_db(db_path)
    assert conn.execute("SELECT COUNT(*) FROM artigo WHERE ano = 2015").fetchone()[0] == 1

    # 2. 4 transições geradas (P1->P2, P2->P3, P3->P4, P4->P5), zero autolaços
    tr_map = {t["transicao"]: t for t in res["movements"]["transitions_summary"]}
    assert list(tr_map.keys()) == ["P1_P2", "P2_P3", "P3_P4", "P4_P5"]
    # P1->P2: Autor A (2 arts EB P1 -> 2 arts II P2) conta 1x + Autor B (EB->II) conta 1x => peso 2, circulação nova 2
    assert tr_map["P1_P2"]["total_movimentacoes"] == 2
    assert tr_map["P1_P2"]["circulacao_nova"] == 2
    # P2->P3: Autor A vai II->EB (recorrente, pois já esteve em EB em P1 => circulação nova = 0)
    assert tr_map["P2_P3"]["total_movimentacoes"] == 1
    assert tr_map["P2_P3"]["circulacao_nova"] == 0
    # P3->P4: nenhuma transição
    assert tr_map["P3_P4"]["total_movimentacoes"] == 0
    # P4->P5: Autor B vai II->EB (recorrente, pois já esteve em EB em P1 => circulação nova = 0)
    assert tr_map["P4_P5"]["total_movimentacoes"] == 1
    assert tr_map["P4_P5"]["circulacao_nova"] == 0

    # Zero autolaços no banco
    assert conn.execute("SELECT COUNT(*) FROM gold_movimentacao WHERE per_origem_id = per_destino_id").fetchone()[0] == 0

    # 3. Dimensionamento de nós por artigos distintos nos dois períodos + coordenadas fixas idênticas nas 4 redes
    coords_per_network = []
    for net in res["exports"]["networks_gephi"]:
        gexf_path = Path(net["gexf"])
        graphml_path = Path(net["graphml"])
        assert gexf_path.exists()
        assert graphml_path.exists()

        # Valida XML GEXF 1.2 + viz:position + viz:size
        root = ET.parse(gexf_path).getroot()
        ns = {"g": "http://www.gexf.net/1.2draft", "viz": "http://www.gexf.net/1.2draft/viz"}
        nodes_xml = root.findall(".//g:node", ns)
        assert len(nodes_xml) == 17  # Todos os 17 periódicos do corpus

        net_coords = {}
        for n in nodes_xml:
            pos = n.find("viz:position", ns)
            sz = n.find("viz:size", ns)
            assert pos is not None and sz is not None
            net_coords[n.attrib["id"]] = (pos.attrib["x"], pos.attrib["y"])
        coords_per_network.append(net_coords)

        # Valida GraphML via NetworkX
        g = nx.read_graphml(graphml_path)
        assert g.number_of_nodes() == 17
        if net["transicao"] == "P1_P2":
            # EB teve 2 artigos em P1 (EB-2, EB-3) + 1 em P2 (EB-4) = 3 artigos distintos (EB-1 de 2015 NÃO entra!)
            assert g.nodes["PER-02"]["n_artigos_dois_periodos"] == 3
            # II teve 1 artigo em P1 (II-0) + 2 em P2 (II-1, II-2) = 3 artigos distintos
            assert g.nodes["PER-01"]["n_artigos_dois_periodos"] == 3
            assert g["PER-02"]["PER-01"]["weight"] == 2.0

    # Coordenadas 100% idênticas entre as 4 redes
    for c in coords_per_network[1:]:
        assert c == coords_per_network[0]

    # 4. Matriz de Jaccard 17×17 (2016–2025): EB = {A, B} (n=2), II = {A, B, C} (n=3) -> inter=2, uniao=3, J=2/3
    assert res["jaccard"]["dimensao_matriz"] == "17x17"
    jac_df = pd.read_parquet(res["exports"]["parquet"]["jaccard"])
    assert len(jac_df) == 17 * 17
    row_eb_ii = jac_df[(jac_df["sigla_a"] == "eb") & (jac_df["sigla_b"] == "ii")].iloc[0]
    row_ii_eb = jac_df[(jac_df["sigla_a"] == "ii") & (jac_df["sigla_b"] == "eb")].iloc[0]
    assert row_eb_ii["n_a"] == 2
    assert row_eb_ii["n_b"] == 3
    assert row_eb_ii["intersecao"] == 2
    assert row_eb_ii["uniao"] == 3
    assert abs(row_eb_ii["jaccard"] - (2.0 / 3.0)) < 1e-5
    assert abs(row_eb_ii["coeficiente_sobreposicao"] - 1.0) < 1e-5
    assert row_eb_ii["jaccard"] == row_ii_eb["jaccard"]  # Simetria exata

    # 5. Configurabilidade: rodar esquema alternativo qualis_2015_2025 sem mudar código
    res_q = run_sprint3_gold_pipeline(db_path, tmp_path / "gold", tmp_path / "r3", esquema_id="qualis_2015_2025")
    assert [t["transicao"] for t in res_q["movements"]["transitions_summary"]] == ["P0_Q1", "Q1_Q2", "Q2_P3"]
    # No esquema qualis_2015_2025, 2015 entra em P0 -> 0 ocorrências fora do esquema
    assert res_q["presence"]["ocorrencias_fora_do_esquema_preservadas_na_silver"] == 0
    conn.close()
