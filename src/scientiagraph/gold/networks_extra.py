"""Redes complementares (coautoria, colaboração institucional, afinidade temática) e detecção de comunidades."""

from __future__ import annotations

import itertools
import sqlite3
from collections import Counter, defaultdict
from typing import Any

import networkx as nx
import numpy as np
from scipy.stats import spearmanr

from scientiagraph.gold.presence import SchemeSpec


def build_coauthorship_and_circulation_correlation(
    conn: sqlite3.Connection,
    scheme: SchemeSpec,
    *,
    fractional_weight: bool = False,
) -> dict[str, Any]:
    """Constrói rede de coautoria, detecta comunidades (Louvain) e testa correlação Spearman
    entre centralidade na coautoria e circulação entre periódicos (Objetivo Específico 5)."""
    y_start, y_end = scheme.jaccard_year_range
    rows = conn.execute(
        """
        SELECT o.art_id, o.aut_id, a.per_id
        FROM ocorrencia_autoria o
        JOIN artigo a ON a.art_id = o.art_id
        JOIN periodico p ON p.per_id = a.per_id
        WHERE a.elegivel_flag = 1 AND p.in_corpus_17 = 1
          AND o.aut_id IS NOT NULL AND a.ano BETWEEN ? AND ?
        """,
        (y_start, y_end),
    ).fetchall()

    authors_by_art: dict[str, set[str]] = defaultdict(set)
    journals_by_aut: dict[str, set[str]] = defaultdict(set)
    articles_by_aut: dict[str, set[str]] = defaultdict(set)

    for r in rows:
        authors_by_art[r["art_id"]].add(r["aut_id"])
        journals_by_aut[r["aut_id"]].add(r["per_id"])
        articles_by_aut[r["aut_id"]].add(r["art_id"])

    g = nx.Graph()
    for aut_id in journals_by_aut:
        g.add_node(
            aut_id,
            n_periodicos=len(journals_by_aut[aut_id]),
            n_artigos=len(articles_by_aut[aut_id]),
        )

    for art_id, aset in authors_by_art.items():
        if len(aset) < 2:
            continue
        w = (1.0 / (len(aset) - 1)) if fractional_weight else 1.0
        for u, v in itertools.combinations(sorted(aset), 2):
            if g.has_edge(u, v):
                g[u][v]["weight"] += w
            else:
                g.add_edge(u, v, weight=w)

    n_nodes = g.number_of_nodes()
    n_edges = g.number_of_edges()
    density = round(nx.density(g), 6) if n_nodes > 1 else 0.0
    components = list(nx.connected_components(g))
    giant_size = max((len(c) for c in components), default=0)

    # Comunidades Louvain determinísticas (seed=42)
    modularity = 0.0
    n_communities = 0
    if n_edges > 0:
        comms = nx.community.louvain_communities(g, weight="weight", seed=42)
        modularity = round(float(nx.community.modularity(g, comms, weight="weight")), 4)
        n_communities = len(comms)

    # Correlação de Spearman: grau na coautoria vs nº de periódicos em que circula
    deg_vals = []
    strength_vals = []
    circ_vals = []
    for node in g.nodes():
        deg_vals.append(g.degree(node))
        strength_vals.append(g.degree(node, weight="weight"))
        circ_vals.append(g.nodes[node]["n_periodicos"])

    spearman_deg: dict[str, Any] = {"rho": None, "p_value": None}
    spearman_str: dict[str, Any] = {"rho": None, "p_value": None}
    if len(deg_vals) >= 3 and len(set(deg_vals)) > 1 and len(set(circ_vals)) > 1:
        r_d, p_d = spearmanr(deg_vals, circ_vals)
        r_s, p_s = spearmanr(strength_vals, circ_vals)
        spearman_deg = {"rho": round(float(r_d), 4), "p_value": float(p_d)}
        spearman_str = {"rho": round(float(r_s), 4), "p_value": float(p_s)}

    # Top 10 autores por grau ponderado (com nome canônico)
    top_nodes = sorted(g.nodes(), key=lambda n: (-g.degree(n, weight="weight"), -g.nodes[n]["n_periodicos"]))[:10]
    names = {
        r["aut_id"]: r["nome_canonico"]
        for r in conn.execute(
            f"SELECT aut_id, nome_canonico FROM autor WHERE aut_id IN ({','.join('?' for _ in top_nodes)})",
            top_nodes,
        ).fetchall()
    } if top_nodes else {}

    top_authors = [
        {
            "aut_id": n,
            "nome_canonico": names.get(n, n),
            "grau_coautores": int(g.degree(n)),
            "forca_ponderada": round(float(g.degree(n, weight="weight")), 3),
            "n_periodicos": int(g.nodes[n]["n_periodicos"]),
            "n_artigos": int(g.nodes[n]["n_artigos"]),
        }
        for n in top_nodes
    ]

    return {
        "escopo_anos": f"{y_start}-{y_end}",
        "peso_fracionado": fractional_weight,
        "nos_autores": n_nodes,
        "arestas_coautoria": n_edges,
        "densidade": density,
        "componentes_conexas": len(components),
        "maior_componente_nos": giant_size,
        "comunidades_louvain": n_communities,
        "modularidade_Q": modularity,
        "correlacao_spearman_grau_vs_periodicos": spearman_deg,
        "correlacao_spearman_forca_vs_periodicos": spearman_str,
        "top_10_autores_centrais": top_authors,
    }


def build_institutional_collaboration_network(
    conn: sqlite3.Connection,
    scheme: SchemeSpec,
    *,
    include_student_ties: bool = True,
) -> dict[str, Any]:
    """Constrói rede de colaboração interinstitucional (arestas = artigos compartilhados entre instituições)."""
    y_start, y_end = scheme.jaccard_year_range
    sql = """
        SELECT DISTINCT a.art_id, oi.ins_id
        FROM ocorrencia_instituicao oi
        JOIN ocorrencia_autoria o ON o.oco_id = oi.oco_id
        JOIN artigo a ON a.art_id = o.art_id
        JOIN periodico p ON p.per_id = a.per_id
        WHERE a.elegivel_flag = 1 AND p.in_corpus_17 = 1
          AND oi.ins_id IS NOT NULL AND a.ano BETWEEN ? AND ?
    """
    if not include_student_ties:
        sql += " AND oi.eh_vinculo_discente = 0"

    ins_by_art: dict[str, set[str]] = defaultdict(set)
    for r in conn.execute(sql, (y_start, y_end)).fetchall():
        ins_by_art[r["art_id"]].add(r["ins_id"])

    g = nx.Graph()
    for art_id, iset in ins_by_art.items():
        for iid in iset:
            g.add_node(iid)
        if len(iset) >= 2:
            for u, v in itertools.combinations(sorted(iset), 2):
                if g.has_edge(u, v):
                    g[u][v]["weight"] += 1
                else:
                    g.add_edge(u, v, weight=1)

    n_nodes = g.number_of_nodes()
    n_edges = g.number_of_edges()
    modularity = 0.0
    n_comms = 0
    if n_edges > 0:
        comms = nx.community.louvain_communities(g, weight="weight", seed=42)
        modularity = round(float(nx.community.modularity(g, comms, weight="weight")), 4)
        n_comms = len(comms)

    top_edges = sorted(g.edges(data=True), key=lambda e: -e[2]["weight"])[:10]
    ins_ids = list({e[0] for e in top_edges} | {e[1] for e in top_edges})
    ins_names = {
        r["ins_id"]: r["nome_canonico"]
        for r in conn.execute(
            f"SELECT ins_id, nome_canonico FROM instituicao WHERE ins_id IN ({','.join('?' for _ in ins_ids)})",
            ins_ids,
        ).fetchall()
    } if ins_ids else {}

    return {
        "escopo_anos": f"{y_start}-{y_end}",
        "include_student_ties": include_student_ties,
        "nos_instituicoes": n_nodes,
        "arestas_colaboracao": n_edges,
        "densidade": round(nx.density(g), 6) if n_nodes > 1 else 0.0,
        "comunidades_louvain": n_comms,
        "modularidade_Q": modularity,
        "top_10_pares_institucionais": [
            {
                "instituicao_a": ins_names.get(u, u),
                "instituicao_b": ins_names.get(v, v),
                "artigos_em_colaboracao": int(d["weight"]),
            }
            for u, v, d in top_edges
        ],
    }


def build_thematic_affinity_and_journal_communities(
    conn: sqlite3.Connection,
    scheme: SchemeSpec,
) -> dict[str, Any]:
    """Calcula afinidade temática entre periódicos (via categoria controlada ou termo normalizado)
    e detecta comunidades de periódicos na rede agregada de circulação (Louvain)."""
    y_start, y_end = scheme.jaccard_year_range

    # 1. Verifica se existem categorias temáticas curadas; caso contrário usa termo_autoridade normalizado (declarando explicitamente!)
    has_cats = conn.execute(
        "SELECT COUNT(*) FROM palavra_chave WHERE cat_id IS NOT NULL"
    ).fetchone()[0] > 0

    if has_cats:
        level = "categoria_tematica_controlada"
        rows = conn.execute(
            """
            SELECT DISTINCT a.per_id, a.art_id, k.cat_id AS tema_id
            FROM palavra_chave k
            JOIN artigo a ON a.art_id = k.art_id
            JOIN periodico p ON p.per_id = a.per_id
            WHERE a.elegivel_flag = 1 AND p.in_corpus_17 = 1
              AND k.cat_id IS NOT NULL AND a.ano BETWEEN ? AND ?
            """,
            (y_start, y_end),
        ).fetchall()
    else:
        level = "termo_autoridade_normalizado_provisorio"
        rows = conn.execute(
            """
            SELECT DISTINCT a.per_id, a.art_id, k.termo_aut_id AS tema_id
            FROM palavra_chave k
            JOIN artigo a ON a.art_id = k.art_id
            JOIN periodico p ON p.per_id = a.per_id
            WHERE a.elegivel_flag = 1 AND p.in_corpus_17 = 1
              AND k.termo_aut_id IS NOT NULL AND k.flag_termo_composto = 0
              AND a.ano BETWEEN ? AND ?
            """,
            (y_start, y_end),
        ).fetchall()

    # Cada tema conta no máximo uma vez por artigo (DISTINCT a.art_id, tema_id — regra Bloco II)
    counts_by_per: dict[str, Counter[str]] = defaultdict(Counter)
    all_themes: set[str] = set()
    for r in rows:
        counts_by_per[r["per_id"]][r["tema_id"]] += 1
        all_themes.add(r["tema_id"])

    siglas = {
        r["per_id"]: r["sigla"]
        for r in conn.execute("SELECT per_id, sigla FROM periodico WHERE in_corpus_17 = 1 ORDER BY per_id").fetchall()
    }
    active_pers = sorted(counts_by_per.keys())
    theme_idx = {t: i for i, t in enumerate(sorted(all_themes))}

    # Similaridade cosseno entre perfis temáticos dos periódicos
    vecs: dict[str, np.ndarray] = {}
    for pid in active_pers:
        v = np.zeros(len(theme_idx), dtype=float)
        for tid, c in counts_by_per[pid].items():
            v[theme_idx[tid]] = float(c)
        norm = np.linalg.norm(v)
        vecs[pid] = (v / norm) if norm > 0 else v

    top_thematic_pairs = []
    for i in range(len(active_pers)):
        for j in range(i + 1, len(active_pers)):
            pa, pb = active_pers[i], active_pers[j]
            cos_sim = float(np.dot(vecs[pa], vecs[pb]))
            shared_terms = len(set(counts_by_per[pa]) & set(counts_by_per[pb]))
            top_thematic_pairs.append(
                {
                    "sigla_a": siglas[pa],
                    "sigla_b": siglas[pb],
                    "similaridade_cosseno": round(cos_sim, 4),
                    "temas_compartilhados": shared_terms,
                }
            )
    top_thematic_pairs.sort(key=lambda x: -x["similaridade_cosseno"])

    # 2. Detecção de comunidades entre periódicos na rede agregada de movimentações (simetrizada)
    mov_rows = conn.execute(
        """
        SELECT per_origem_id, per_destino_id, COUNT(*) AS w
        FROM gold_movimentacao
        WHERE esquema_id = ? AND entidade_tipo = 'autor'
        GROUP BY per_origem_id, per_destino_id
        """,
        (scheme.esquema_id,),
    ).fetchall()

    gj = nx.Graph()
    for pid, sig in siglas.items():
        gj.add_node(pid, sigla=sig)
    for r in mov_rows:
        u, v, w = r["per_origem_id"], r["per_destino_id"], int(r["w"])
        if gj.has_edge(u, v):
            gj[u][v]["weight"] += w
        else:
            gj.add_edge(u, v, weight=w)

    journal_comms = []
    j_modularity = 0.0
    if gj.number_of_edges() > 0:
        comms = nx.community.louvain_communities(gj, weight="weight", seed=42)
        j_modularity = round(float(nx.community.modularity(gj, comms, weight="weight")), 4)
        for idx, cset in enumerate(sorted(comms, key=lambda c: -len(c)), start=1):
            journal_comms.append(
                {
                    "comunidade_id": idx,
                    "periodicos": sorted(siglas[pid] for pid in cset),
                    "n_periodicos": len(cset),
                }
            )

    return {
        "escopo_anos": f"{y_start}-{y_end}",
        "nivel_tematico_utilizado": level,
        "temas_distintos": len(all_themes),
        "top_10_pares_afinidade_tematica": top_thematic_pairs[:10],
        "comunidades_periodicos_circulacao": {
            "algoritmo": "Louvain (seed=42, rede agregada simetrizada de movimentações)",
            "modularidade_Q": j_modularity,
            "comunidades": journal_comms,
        },
    }
