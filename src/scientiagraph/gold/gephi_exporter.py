"""Exportação da camada Gold para Gephi (GEXF 1.2 com viz, GraphML, CSVs) e formatos analíticos (CSV/Parquet)."""

from __future__ import annotations

import csv
import math
import sqlite3
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any

import networkx as nx
import pandas as pd

from scientiagraph.db.connection import utc_now_iso
from scientiagraph.gold.movements import ensure_fixed_node_layout
from scientiagraph.gold.presence import distinct_articles_by_journal_period, load_periodization_scheme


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

    # 2. Tabela de Presença (CSV + Parquet) — consulta portável SQLite/PostgreSQL
    pres_rows = conn.execute(
        """
        SELECT gp.entidade_id AS "idAutor", au.nome_canonico AS "nomeAutor",
               au.desambiguacao_metodo, p.per_id, p.sigla AS "periodicoSigla",
               p.titulo AS "periodicoTitulo", gp.periodo_codigo AS periodo,
               gp.n_artigos, gp.n_ocorrencias
        FROM gold_presenca gp
        JOIN periodico p ON p.per_id = gp.per_id
        JOIN autor au ON au.aut_id = gp.entidade_id
        WHERE gp.esquema_id = ? AND gp.entidade_tipo = 'autor'
        ORDER BY gp.periodo_codigo, p.per_id, gp.entidade_id
        """,
        (esquema_id,),
    ).fetchall()
    pres_cols = [
        "idAutor", "nomeAutor", "desambiguacao_metodo", "per_id",
        "periodicoSigla", "periodicoTitulo", "periodo", "n_artigos", "n_ocorrencias",
    ]
    pres_df = pd.DataFrame([dict(r) for r in pres_rows], columns=pres_cols)
    pres_csv = tables_dir / "presenca_autores_periodico_periodo.csv"
    pres_pq = parquet_dir / "gold_presenca.parquet"
    pres_df.to_csv(pres_csv, index=False, encoding="utf-8-sig")
    pres_df.to_parquet(pres_pq, index=False)

    # 3. Tabela de Movimentações Individuais (formato da figura ilustrativa + ehCirculacaoNova)
    mov_rows = conn.execute(
        """
        SELECT gm.entidade_id AS "idAutor", au.nome_canonico AS "nomeAutor",
               gm.periodo_origem AS "periodoOrigem", gm.periodo_destino AS "periodoDestino",
               po.titulo AS "periodicoOrigem", pd.titulo AS "periodicoDestino",
               po.sigla AS "siglaOrigem", pd.sigla AS "siglaDestino",
               gm.eh_circulacao_nova AS "ehCirculacaoNova"
        FROM gold_movimentacao gm
        JOIN autor au ON au.aut_id = gm.entidade_id
        JOIN periodico po ON po.per_id = gm.per_origem_id
        JOIN periodico pd ON pd.per_id = gm.per_destino_id
        WHERE gm.esquema_id = ? AND gm.entidade_tipo = 'autor'
        ORDER BY gm.periodo_origem, gm.periodo_destino, po.per_id, pd.per_id, gm.entidade_id
        """,
        (esquema_id,),
    ).fetchall()
    mov_cols = [
        "idAutor", "nomeAutor", "periodoOrigem", "periodoDestino",
        "periodicoOrigem", "periodicoDestino", "siglaOrigem", "siglaDestino", "ehCirculacaoNova",
    ]
    mov_df = pd.DataFrame([dict(r) for r in mov_rows], columns=mov_cols)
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


def export_gold_products_from_db(
    conn: Any,
    esquema_id: str,
    output_dir: Path,
) -> dict[str, Any]:
    """Reconstrói e exporta todos os artefatos Gold + Gephi diretamente das tabelas persistidas no banco.

    Ideal para ambientes em nuvem (Streamlit Cloud + Supabase PostgreSQL), onde as tabelas `gold_*`
    já estão materializadas no banco mas o disco efêmero ainda não contém `data/gold/<esquema_id>/`.
    """
    n_mov = conn.execute(
        "SELECT COUNT(*) FROM gold_movimentacao WHERE esquema_id = ? AND entidade_tipo = 'autor'",
        (esquema_id,),
    ).fetchone()[0]
    n_jac = conn.execute(
        "SELECT COUNT(*) FROM gold_jaccard WHERE esquema_id = ? AND entidade_tipo = 'autor'",
        (esquema_id,),
    ).fetchone()[0]
    if n_mov == 0 and n_jac == 0:
        raise ValueError(
            f"As tabelas Gold ainda não foram calculadas no banco para o esquema '{esquema_id}'. "
            "Execute a Camada Gold na Tela 7."
        )

    scheme = load_periodization_scheme(conn, esquema_id)
    period_codes = [p.code for p in scheme.periods]
    period_labels = {p.code: p.label for p in scheme.periods}
    transitions = [(period_codes[i], period_codes[i + 1]) for i in range(len(period_codes) - 1)]

    art_counts = distinct_articles_by_journal_period(conn, scheme)
    coords = ensure_fixed_node_layout(conn, scheme)

    journals = conn.execute(
        """
        SELECT per_id, sigla, titulo, qualis_2017_2020, qualis_2021_2024, in_strict_6_subset
        FROM periodico
        WHERE in_corpus_17 = 1
        ORDER BY per_id
        """
    ).fetchall()

    edge_rows = conn.execute(
        """
        SELECT periodo_origem, periodo_destino, per_origem_id, per_destino_id,
               COUNT(*) AS peso_autores,
               SUM(CASE WHEN eh_circulacao_nova = 1 THEN 1 ELSE 0 END) AS peso_circulacao_nova
        FROM gold_movimentacao
        WHERE esquema_id = ? AND entidade_tipo = 'autor'
        GROUP BY periodo_origem, periodo_destino, per_origem_id, per_destino_id
        """,
        (esquema_id,),
    ).fetchall()

    edges_agg: dict[tuple[str, str], dict[tuple[str, str], dict[str, int]]] = {
        tr: {} for tr in transitions
    }
    for r in edge_rows:
        tr = (r["periodo_origem"], r["periodo_destino"])
        if tr not in edges_agg:
            continue
        w = int(r["peso_autores"])
        nova = int(r["peso_circulacao_nova"] or 0)
        edges_agg[tr][(r["per_origem_id"], r["per_destino_id"])] = {
            "peso_autores": w,
            "peso_circulacao_nova": nova,
            "peso_recorrente": max(0, w - nova),
        }

    global_max_node_articles = 0
    transition_payloads: list[dict[str, Any]] = []
    for p_orig, p_dest in transitions:
        node_list = []
        for j in journals:
            pid = j["per_id"]
            n_orig = art_counts.get((pid, p_orig), 0)
            n_dest = art_counts.get((pid, p_dest), 0)
            n_both = n_orig + n_dest
            global_max_node_articles = max(global_max_node_articles, n_both)
            x, y = coords[pid]
            node_list.append(
                {
                    "per_id": pid,
                    "sigla": j["sigla"],
                    "titulo": j["titulo"],
                    "qualis_2017_2020": j["qualis_2017_2020"],
                    "qualis_2021_2024": j["qualis_2021_2024"],
                    "in_strict_6_subset": bool(j["in_strict_6_subset"]),
                    "n_artigos_origem": n_orig,
                    "n_artigos_destino": n_dest,
                    "n_artigos_dois_periodos": n_both,
                    "x": x,
                    "y": y,
                }
            )

        tr_edges = edges_agg[(p_orig, p_dest)]
        out_total: dict[str, int] = defaultdict(int)
        in_total: dict[str, int] = defaultdict(int)
        for (per_o, per_d), stats in tr_edges.items():
            w = stats["peso_autores"]
            out_total[per_o] += w
            in_total[per_d] += w
        total_in_all = sum(in_total.values())

        edge_list = []
        for (per_o, per_d), stats in sorted(tr_edges.items()):
            obs = stats["peso_autores"]
            denom_in = total_in_all - in_total[per_o]
            expected = (out_total[per_o] * in_total[per_d] / denom_in) if denom_in > 0 else 0.0
            ratio = (obs / expected) if expected > 0 else None
            edge_list.append(
                {
                    "source": per_o,
                    "target": per_d,
                    "peso_autores": obs,
                    "peso_circulacao_nova": stats["peso_circulacao_nova"],
                    "peso_recorrente": stats["peso_recorrente"],
                    "esperado_acaso": round(expected, 4),
                    "razao_obs_esp": round(ratio, 4) if ratio is not None else None,
                }
            )

        transition_payloads.append(
            {
                "periodo_origem": p_orig,
                "periodo_destino": p_dest,
                "label_origem": period_labels[p_orig],
                "label_destino": period_labels[p_dest],
                "transicao_codigo": f"{p_orig}_{p_dest}",
                "total_movimentacoes_autores": sum(e["peso_autores"] for e in edge_list),
                "total_circulacao_nova": sum(e["peso_circulacao_nova"] for e in edge_list),
                "total_arestas": len(edge_list),
                "nodes": node_list,
                "edges": edge_list,
            }
        )

    min_size, max_size = 12.0, 55.0
    sqrt_max = math.sqrt(max(1, global_max_node_articles))
    for tr in transition_payloads:
        for nd in tr["nodes"]:
            n_art = nd["n_artigos_dois_periodos"]
            if n_art <= 0:
                nd["viz_size"] = round(min_size * 0.75, 2)
            else:
                nd["viz_size"] = round(min_size + (max_size - min_size) * (math.sqrt(n_art) / sqrt_max), 2)

    jac_rows = conn.execute(
        """
        SELECT j.per_a_id, pa.sigla AS sigla_a, pa.titulo AS titulo_a,
               j.per_b_id, pb.sigla AS sigla_b, pb.titulo AS titulo_b,
               j.n_a, j.n_b, j.intersecao, j.uniao,
               j.jaccard, j.coeficiente_sobreposicao, j.periodo_escopo
        FROM gold_jaccard j
        JOIN periodico pa ON pa.per_id = j.per_a_id
        JOIN periodico pb ON pb.per_id = j.per_b_id
        WHERE j.esquema_id = ? AND j.entidade_tipo = 'autor'
        ORDER BY j.per_a_id, j.per_b_id
        """,
        (esquema_id,),
    ).fetchall()
    jac_pairs = [
        {
            "per_a_id": r["per_a_id"],
            "sigla_a": r["sigla_a"],
            "titulo_a": r["titulo_a"],
            "per_b_id": r["per_b_id"],
            "sigla_b": r["sigla_b"],
            "titulo_b": r["titulo_b"],
            "n_a": int(r["n_a"]),
            "n_b": int(r["n_b"]),
            "intersecao": int(r["intersecao"]),
            "uniao": int(r["uniao"]),
            "jaccard": round(float(r["jaccard"]), 6),
            "jaccard_pct": round(float(r["jaccard"]) * 100.0, 2),
            "coeficiente_sobreposicao": round(float(r["coeficiente_sobreposicao"] or 0.0), 6),
            "periodo_escopo": r["periodo_escopo"],
        }
        for r in jac_rows
    ]
    journals_order = [{"per_id": j["per_id"], "sigla": j["sigla"], "titulo": j["titulo"]} for j in journals]

    return export_gold_products(
        conn,
        esquema_id,
        {"transitions": transition_payloads},
        {"pairs": jac_pairs, "journals_order": journals_order},
        output_dir,
    )
