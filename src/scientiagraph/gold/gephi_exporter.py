"""Exportação da camada Gold para Gephi (GEXF 1.2 com viz, GraphML, CSVs) e formatos analíticos (CSV/Parquet)."""

from __future__ import annotations

import csv
import sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import networkx as nx
import pandas as pd

from scientiagraph.db.connection import utc_now_iso


GEXF_NS = "http://www.gexf.net/1.2draft"
VIZ_NS = "http://www.gexf.net/1.2draft/viz"
ET.register_namespace("", GEXF_NS)
ET.register_namespace("viz", VIZ_NS)


def _write_gexf_12(
    path: Path,
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    *,
    directed: bool = True,
    description: str = "",
) -> None:
    """Grava arquivo GEXF 1.2 compatível com Gephi preservando coordenadas viz:position e viz:size fixos."""
    gexf = ET.Element(f"{{{GEXF_NS}}}gexf", {"version": "1.2"})
    meta = ET.SubElement(gexf, f"{{{GEXF_NS}}}meta", {"lastmodifieddate": utc_now_iso()[:10]})
    ET.SubElement(meta, f"{{{GEXF_NS}}}creator").text = "ScientiaGraph"
    ET.SubElement(meta, f"{{{GEXF_NS}}}description").text = description

    graph = ET.SubElement(
        gexf,
        f"{{{GEXF_NS}}}graph",
        {"mode": "static", "defaultedgetype": "directed" if directed else "undirected"},
    )

    # Declaração de atributos de nós
    node_attrs = ET.SubElement(graph, f"{{{GEXF_NS}}}attributes", {"class": "node"})
    node_attr_defs = [
        ("0", "sigla", "string"),
        ("1", "n_artigos_dois_periodos", "integer"),
        ("2", "n_artigos_origem", "integer"),
        ("3", "n_artigos_destino", "integer"),
        ("4", "qualis_2017_2020", "string"),
        ("5", "qualis_2021_2024", "string"),
        ("6", "in_strict_6_subset", "boolean"),
        ("7", "presente_na_base", "boolean"),
    ]
    for aid, title, atype in node_attr_defs:
        ET.SubElement(node_attrs, f"{{{GEXF_NS}}}attribute", {"id": aid, "title": title, "type": atype})

    # Declaração de atributos de arestas
    edge_attrs = ET.SubElement(graph, f"{{{GEXF_NS}}}attributes", {"class": "edge"})
    edge_attr_defs = [
        ("0", "peso_circulacao_nova", "integer"),
        ("1", "peso_recorrente", "integer"),
        ("2", "esperado_acaso", "double"),
        ("3", "razao_obs_esp", "double"),
    ]
    for aid, title, atype in edge_attr_defs:
        ET.SubElement(edge_attrs, f"{{{GEXF_NS}}}attribute", {"id": aid, "title": title, "type": atype})

    nodes_el = ET.SubElement(graph, f"{{{GEXF_NS}}}nodes")
    for nd in nodes:
        n_el = ET.SubElement(
            nodes_el,
            f"{{{GEXF_NS}}}node",
            {"id": nd["per_id"], "label": f"{nd['titulo']} ({nd['sigla'].upper()})"},
        )
        av = ET.SubElement(n_el, f"{{{GEXF_NS}}}attvalues")
        presente = nd["n_artigos_dois_periodos"] > 0
        vals = [
            ("0", str(nd["sigla"])),
            ("1", str(nd["n_artigos_dois_periodos"])),
            ("2", str(nd["n_artigos_origem"])),
            ("3", str(nd["n_artigos_destino"])),
            ("4", str(nd.get("qualis_2017_2020") or "")),
            ("5", str(nd.get("qualis_2021_2024") or "")),
            ("6", "true" if nd.get("in_strict_6_subset") else "false"),
            ("7", "true" if presente else "false"),
        ]
        for aid, val in vals:
            ET.SubElement(av, f"{{{GEXF_NS}}}attvalue", {"for": aid, "value": val})

        ET.SubElement(n_el, f"{{{VIZ_NS}}}position", {"x": str(nd["x"]), "y": str(nd["y"]), "z": "0.0"})
        ET.SubElement(n_el, f"{{{VIZ_NS}}}size", {"value": str(nd["viz_size"])})
        # Azul para periódicos com dados auditados, cinza claro para periódicos aguardando auditoria
        color = {"r": "70", "g": "130", "b": "180"} if presente else {"r": "195", "g": "195", "b": "195"}
        ET.SubElement(n_el, f"{{{VIZ_NS}}}color", color)

    edges_el = ET.SubElement(graph, f"{{{GEXF_NS}}}edges")
    for idx, ed in enumerate(edges, start=1):
        e_el = ET.SubElement(
            edges_el,
            f"{{{GEXF_NS}}}edge",
            {
                "id": f"e{idx}",
                "source": ed["source"],
                "target": ed["target"],
                "weight": str(ed["peso_autores"]),
            },
        )
        av = ET.SubElement(e_el, f"{{{GEXF_NS}}}attvalues")
        ET.SubElement(av, f"{{{GEXF_NS}}}attvalue", {"for": "0", "value": str(ed["peso_circulacao_nova"])})
        ET.SubElement(av, f"{{{GEXF_NS}}}attvalue", {"for": "1", "value": str(ed["peso_recorrente"])})
        ET.SubElement(av, f"{{{GEXF_NS}}}attvalue", {"for": "2", "value": str(ed["esperado_acaso"])})
        if ed.get("razao_obs_esp") is not None:
            ET.SubElement(av, f"{{{GEXF_NS}}}attvalue", {"for": "3", "value": str(ed["razao_obs_esp"])})

    tree = ET.ElementTree(gexf)
    ET.indent(tree, space="  ")
    tree.write(path, encoding="utf-8", xml_declaration=True)


def _write_graphml(
    path: Path,
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    *,
    directed: bool = True,
) -> None:
    g = nx.DiGraph() if directed else nx.Graph()
    for nd in nodes:
        g.add_node(
            nd["per_id"],
            label=nd["titulo"],
            sigla=nd["sigla"],
            n_artigos_dois_periodos=int(nd["n_artigos_dois_periodos"]),
            n_artigos_origem=int(nd["n_artigos_origem"]),
            n_artigos_destino=int(nd["n_artigos_destino"]),
            qualis_2017_2020=str(nd.get("qualis_2017_2020") or ""),
            qualis_2021_2024=str(nd.get("qualis_2021_2024") or ""),
            in_strict_6_subset=bool(nd.get("in_strict_6_subset")),
            x=float(nd["x"]),
            y=float(nd["y"]),
            viz_size=float(nd["viz_size"]),
        )
    for ed in edges:
        g.add_edge(
            ed["source"],
            ed["target"],
            weight=float(ed["peso_autores"]),
            peso_circulacao_nova=int(ed["peso_circulacao_nova"]),
            peso_recorrente=int(ed["peso_recorrente"]),
            esperado_acaso=float(ed["esperado_acaso"]),
            razao_obs_esp=float(ed["razao_obs_esp"]) if ed.get("razao_obs_esp") is not None else -1.0,
        )
    nx.write_graphml(g, path)


def export_gold_products(
    conn: sqlite3.Connection,
    esquema_id: str,
    movements_result: dict[str, Any],
    jaccard_result: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    """Exporta todos os produtos Gold obrigatórios (Gephi GEXF/GraphML/CSV, tabelas CSV e Parquet)."""
    scheme_dir = output_dir / esquema_id
    gephi_dir = scheme_dir / "gephi"
    tables_dir = scheme_dir / "tabelas"
    parquet_dir = scheme_dir / "parquet"
    for d in (gephi_dir, tables_dir, parquet_dir):
        d.mkdir(parents=True, exist_ok=True)

    exported_networks: list[dict[str, str]] = []

    # 1. Exporta cada rede direcionada de movimentação (P1→P2, P2→P3, P3→P4, P4→P5)
    for tr in movements_result["transitions"]:
        code = tr["transicao_codigo"]
        desc = f"Movimentação de autores {tr['periodo_origem']} ({tr['label_origem']}) -> {tr['periodo_destino']} ({tr['label_destino']})"

        gexf_path = gephi_dir / f"rede_movimentacao_{code}.gexf"
        graphml_path = gephi_dir / f"rede_movimentacao_{code}.graphml"
        nodes_csv = gephi_dir / f"rede_movimentacao_{code}_nodes.csv"
        edges_csv = gephi_dir / f"rede_movimentacao_{code}_edges.csv"

        _write_gexf_12(gexf_path, tr["nodes"], tr["edges"], directed=True, description=desc)
        _write_graphml(graphml_path, tr["nodes"], tr["edges"], directed=True)

        # CSVs Gephi Data Laboratory
        with nodes_csv.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(
                fh,
                fieldnames=[
                    "Id", "Label", "sigla", "n_artigos_dois_periodos",
                    "n_artigos_origem", "n_artigos_destino",
                    "qualis_2017_2020", "qualis_2021_2024", "in_strict_6_subset",
                    "x", "y", "viz_size",
                ],
            )
            w.writeheader()
            for nd in tr["nodes"]:
                w.writerow(
                    {
                        "Id": nd["per_id"],
                        "Label": nd["titulo"],
                        "sigla": nd["sigla"],
                        "n_artigos_dois_periodos": nd["n_artigos_dois_periodos"],
                        "n_artigos_origem": nd["n_artigos_origem"],
                        "n_artigos_destino": nd["n_artigos_destino"],
                        "qualis_2017_2020": nd["qualis_2017_2020"] or "",
                        "qualis_2021_2024": nd["qualis_2021_2024"] or "",
                        "in_strict_6_subset": nd["in_strict_6_subset"],
                        "x": nd["x"],
                        "y": nd["y"],
                        "viz_size": nd["viz_size"],
                    }
                )

        with edges_csv.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(
                fh,
                fieldnames=[
                    "Source", "Target", "Type", "Weight",
                    "peso_circulacao_nova", "peso_recorrente",
                    "esperado_acaso", "razao_obs_esp",
                ],
            )
            w.writeheader()
            for ed in tr["edges"]:
                w.writerow(
                    {
                        "Source": ed["source"],
                        "Target": ed["target"],
                        "Type": "Directed",
                        "Weight": ed["peso_autores"],
                        "peso_circulacao_nova": ed["peso_circulacao_nova"],
                        "peso_recorrente": ed["peso_recorrente"],
                        "esperado_acaso": ed["esperado_acaso"],
                        "razao_obs_esp": "" if ed["razao_obs_esp"] is None else ed["razao_obs_esp"],
                    }
                )

        exported_networks.append(
            {
                "transicao": code,
                "gexf": str(gexf_path.resolve()),
                "graphml": str(graphml_path.resolve()),
                "nodes_csv": str(nodes_csv.resolve()),
                "edges_csv": str(edges_csv.resolve()),
            }
        )

    # 2. Tabela de Presença (CSV + Parquet)
    pres_df = pd.read_sql_query(
        """
        SELECT gp.entidade_id AS idAutor, au.nome_canonico AS nomeAutor,
               au.desambiguacao_metodo, p.per_id, p.sigla AS periodicoSigla,
               p.titulo AS periodicoTitulo, gp.periodo_codigo AS periodo,
               gp.n_artigos, gp.n_ocorrencias
        FROM gold_presenca gp
        JOIN periodico p ON p.per_id = gp.per_id
        JOIN autor au ON au.aut_id = gp.entidade_id
        WHERE gp.esquema_id = ? AND gp.entidade_tipo = 'autor'
        ORDER BY gp.periodo_codigo, p.per_id, gp.entidade_id
        """,
        conn,
        params=(esquema_id,),
    )
    pres_csv = tables_dir / "presenca_autores_periodico_periodo.csv"
    pres_pq = parquet_dir / "gold_presenca.parquet"
    pres_df.to_csv(pres_csv, index=False, encoding="utf-8-sig")
    pres_df.to_parquet(pres_pq, index=False)

    # 3. Tabela de Movimentações Individuais (formato da figura ilustrativa + ehCirculacaoNova)
    mov_df = pd.read_sql_query(
        """
        SELECT gm.entidade_id AS idAutor, au.nome_canonico AS nomeAutor,
               gm.periodo_origem AS periodoOrigem, gm.periodo_destino AS periodoDestino,
               po.titulo AS periodicoOrigem, pd.titulo AS periodicoDestino,
               po.sigla AS siglaOrigem, pd.sigla AS siglaDestino,
               gm.eh_circulacao_nova AS ehCirculacaoNova
        FROM gold_movimentacao gm
        JOIN autor au ON au.aut_id = gm.entidade_id
        JOIN periodico po ON po.per_id = gm.per_origem_id
        JOIN periodico pd ON pd.per_id = gm.per_destino_id
        WHERE gm.esquema_id = ? AND gm.entidade_tipo = 'autor'
        ORDER BY gm.periodo_origem, gm.periodo_destino, po.per_id, pd.per_id, gm.entidade_id
        """,
        conn,
        params=(esquema_id,),
    )
    mov_csv = tables_dir / "movimentacoes_autores.csv"
    mov_pq = parquet_dir / "gold_movimentacao.parquet"
    mov_df.to_csv(mov_csv, index=False, encoding="utf-8-sig")
    mov_df.to_parquet(mov_pq, index=False)

    # 4. Matriz de Similaridade de Jaccard 17 × 17 (pares longos + matrizes pivotadas + Parquet)
    jac_df = pd.DataFrame(jaccard_result["pairs"])
    jac_pairs_csv = tables_dir / "jaccard_17x17_pares.csv"
    jac_pq = parquet_dir / "gold_jaccard.parquet"
    jac_df.to_csv(jac_pairs_csv, index=False, encoding="utf-8-sig")
    jac_df.to_parquet(jac_pq, index=False)

    order_siglas = [j["sigla"] for j in jaccard_result["journals_order"]]
    jac_mat = jac_df.pivot(index="sigla_a", columns="sigla_b", values="jaccard").reindex(
        index=order_siglas, columns=order_siglas
    )
    inter_mat = jac_df.pivot(index="sigla_a", columns="sigla_b", values="intersecao").reindex(
        index=order_siglas, columns=order_siglas
    )
    union_mat = jac_df.pivot(index="sigla_a", columns="sigla_b", values="uniao").reindex(
        index=order_siglas, columns=order_siglas
    )

    jac_mat_csv = tables_dir / "jaccard_17x17_matriz.csv"
    inter_mat_csv = tables_dir / "jaccard_17x17_intersecao.csv"
    union_mat_csv = tables_dir / "jaccard_17x17_uniao.csv"
    jac_mat.to_csv(jac_mat_csv, encoding="utf-8-sig")
    inter_mat.to_csv(inter_mat_csv, encoding="utf-8-sig")
    union_mat.to_csv(union_mat_csv, encoding="utf-8-sig")

    return {
        "output_dir": str(scheme_dir.resolve()),
        "networks_gephi": exported_networks,
        "tables": {
            "presenca_csv": str(pres_csv.resolve()),
            "movimentacoes_csv": str(mov_csv.resolve()),
            "jaccard_pares_csv": str(jac_pairs_csv.resolve()),
            "jaccard_matriz_csv": str(jac_mat_csv.resolve()),
            "jaccard_intersecao_csv": str(inter_mat_csv.resolve()),
            "jaccard_uniao_csv": str(union_mat_csv.resolve()),
        },
        "parquet": {
            "presenca": str(pres_pq.resolve()),
            "movimentacao": str(mov_pq.resolve()),
            "jaccard": str(jac_pq.resolve()),
        },
    }
