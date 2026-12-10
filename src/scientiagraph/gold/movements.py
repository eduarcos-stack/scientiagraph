"""Redes direcionadas de movimentação de autores entre períodos consecutivos + layout fixo de nós.

Regras obrigatórias (§10):
- Gerar transições consecutivas do esquema configurado (padrão: P1→P2, P2→P3, P3→P4, P4→P5).
- Excluir autolaços (per_origem_id != per_destino_id).
- Contabilizar cada autor uma única vez por par de periódicos e transição.
- Dimensionar os nós pelo número de artigos distintos publicados nos dois períodos envolvidos,
  calculado diretamente da base bibliográfica (`artigo`).
- Preservar coordenadas fixas dos nós (`gold_layout_no`) e escalas visuais comparáveis nas 4 redes.
- Calcular também indicadores relativos (circulação nova vs recorrente, Observado ÷ Esperado).
"""

from __future__ import annotations

import hashlib
import math
import sqlite3
from collections import defaultdict
from typing import Any

from scientiagraph.gold.presence import SchemeSpec, distinct_articles_by_journal_period


def _mov_id(esquema_id: str, aut_id: str, p_orig: str, p_dest: str, per_o: str, per_d: str) -> str:
    h = hashlib.sha256(
        f"{esquema_id}::autor::{aut_id}::{p_orig}::{p_dest}::{per_o}::{per_d}".encode("utf-8")
    ).hexdigest()[:14]
    return f"MOV-{h}"


def ensure_fixed_node_layout(
    conn: sqlite3.Connection,
    scheme: SchemeSpec,
    radius: float = 500.0,
    seed: int = 42,
) -> dict[str, tuple[float, float]]:
    """Garante coordenadas (x, y) fixas e determinísticas para os 17 periódicos do corpus."""
    existing = conn.execute(
        "SELECT per_id, x, y FROM gold_layout_no WHERE esquema_id = ? AND locked = 1",
        (scheme.esquema_id,),
    ).fetchall()

    journals = conn.execute(
        "SELECT per_id, sigla FROM periodico WHERE in_corpus_17 = 1 ORDER BY per_id"
    ).fetchall()
    expected_ids = [j["per_id"] for j in journals]

    coords: dict[str, tuple[float, float]] = {r["per_id"]: (float(r["x"]), float(r["y"])) for r in existing}
    if set(expected_ids).issubset(coords.keys()):
        return coords

    # Layout circular regular (17 vértices igualmente espaçados no sentido horário a partir do topo)
    # Garante legibilidade máxima e comparação visual perfeita entre P1→P2, P2→P3, P3→P4 e P4→P5 no Gephi.
    n = len(expected_ids)
    for idx, per_id in enumerate(expected_ids):
        if per_id in coords:
            continue
        angle = (math.pi / 2.0) - (2.0 * math.pi * idx / max(1, n))
        x = round(radius * math.cos(angle), 4)
        y = round(radius * math.sin(angle), 4)
        coords[per_id] = (x, y)
        layout_id = f"LAY-{hashlib.sha256(f'{scheme.esquema_id}::{per_id}'.encode('utf-8')).hexdigest()[:12]}"
        conn.execute(
            """
            INSERT INTO gold_layout_no (layout_id, esquema_id, per_id, x, y, algoritmo, seed, locked)
            VALUES (?, ?, ?, ?, ?, 'circular_corpus17_equiespacado', ?, 1)
            ON CONFLICT(esquema_id, per_id) DO NOTHING
            """,
            (layout_id, scheme.esquema_id, per_id, x, y, seed),
        )
    conn.commit()
    return coords


def build_movement_networks(
    conn: sqlite3.Connection,
    run_id: str,
    scheme: SchemeSpec,
    *,
    only_strict_6: bool = False,
) -> dict[str, Any]:
    """Constrói e persiste movimentações individuais (`gold_movimentacao`) e redes agregadas por transição."""
    conn.execute(
        "DELETE FROM gold_movimentacao WHERE esquema_id = ? AND entidade_tipo = 'autor'",
        (scheme.esquema_id,),
    )

    # Lê presença já materializada para o esquema
    pres_rows = conn.execute(
        """
        SELECT entidade_id AS aut_id, per_id, periodo_codigo
        FROM gold_presenca
        WHERE esquema_id = ? AND entidade_tipo = 'autor'
        """,
        (scheme.esquema_id,),
    ).fetchall()

    # per_by_author_period[(aut_id, periodo_codigo)] = set(per_id)
    per_by_aut_period: dict[tuple[str, str], set[str]] = defaultdict(set)
    # Histórico cumulativo de periódicos visitados por autor antes de cada período (para circulação nova)
    all_authors: set[str] = set()
    for r in pres_rows:
        per_by_aut_period[(r["aut_id"], r["periodo_codigo"])].add(r["per_id"])
        all_authors.add(r["aut_id"])

    period_codes = [p.code for p in scheme.periods]
    period_labels = {p.code: p.label for p in scheme.periods}
    transitions = [(period_codes[i], period_codes[i + 1]) for i in range(len(period_codes) - 1)]

    # Artigos distintos por (per_id, periodo) calculados diretamente da base bibliográfica
    art_counts = distinct_articles_by_journal_period(conn, scheme, only_strict_6=only_strict_6)
    coords = ensure_fixed_node_layout(conn, scheme)

    journals = conn.execute(
        """
        SELECT per_id, sigla, titulo, qualis_2017_2020, qualis_2021_2024, in_strict_6_subset
        FROM periodico
        WHERE in_corpus_17 = 1
        ORDER BY per_id
        """
    ).fetchall()
    if only_strict_6:
        journals = [j for j in journals if j["in_strict_6_subset"] == 1]

    # Gera movimentações individuais (deduplicadas por autor, transição, origem, destino; sem autolaços)
    mov_batch: list[tuple] = []
    # Estrutura agregada por transição
    edges_agg: dict[tuple[str, str], dict[tuple[str, str], dict[str, int]]] = {
        tr: defaultdict(lambda: {"peso_autores": 0, "peso_circulacao_nova": 0, "peso_recorrente": 0})
        for tr in transitions
    }

    visited_before: dict[str, set[str]] = defaultdict(set)
    for t_idx, (p_orig, p_dest) in enumerate(transitions):
        # Acumula periódicos visitados até p_orig (inclusive) para classificar chegada inédita em p_dest
        for aut_id in all_authors:
            visited_before[aut_id] |= per_by_aut_period.get((aut_id, p_orig), set())

        for aut_id in sorted(all_authors):
            orig_set = per_by_aut_period.get((aut_id, p_orig), set())
            dest_set = per_by_aut_period.get((aut_id, p_dest), set())
            if not orig_set or not dest_set:
                continue

            prior_set = visited_before[aut_id]
            for per_o in sorted(orig_set):
                for per_d in sorted(dest_set):
                    if per_o == per_d:
                        continue  # Exclui autolaços (§10)
                    eh_nova = 0 if per_d in prior_set else 1
                    mid = _mov_id(scheme.esquema_id, aut_id, p_orig, p_dest, per_o, per_d)
                    mov_batch.append(
                        (mid, run_id, scheme.esquema_id, "autor", aut_id, p_orig, p_dest, per_o, per_d, eh_nova)
                    )
                    cell = edges_agg[(p_orig, p_dest)][(per_o, per_d)]
                    cell["peso_autores"] += 1
                    if eh_nova:
                        cell["peso_circulacao_nova"] += 1
                    else:
                        cell["peso_recorrente"] += 1

    conn.executemany(
        """
        INSERT INTO gold_movimentacao (
            mov_id, run_id, esquema_id, entidade_tipo, entidade_id,
            periodo_origem, periodo_destino, per_origem_id, per_destino_id, eh_circulacao_nova
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        mov_batch,
    )
    conn.commit()

    # Calcula escalas visuais globais comparáveis entre todas as transições
    global_max_node_articles = 0
    global_max_edge_weight = 0

    transition_payloads: list[dict[str, Any]] = []
    for p_orig, p_dest in transitions:
        node_list = []
        for j in journals:
            pid = j["per_id"]
            n_orig = art_counts.get((pid, p_orig), 0)
            n_dest = art_counts.get((pid, p_dest), 0)
            # Artigos distintos nos dois períodos (períodos são disjuntos por ano, logo soma == união distinta)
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

        # Calcula Observado ÷ Esperado ao acaso para cada aresta (A -> B, A != B)
        # E(A->B) = out_total(A) * in_total(B) / sum_{k != A} in_total(k)
        tr_edges = edges_agg[(p_orig, p_dest)]
        out_total: dict[str, int] = defaultdict(int)
        in_total: dict[str, int] = defaultdict(int)
        for (per_o, per_d), stats in tr_edges.items():
            w = stats["peso_autores"]
            out_total[per_o] += w
            in_total[per_d] += w
            global_max_edge_weight = max(global_max_edge_weight, w)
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

    # Atribui tamanho visual comparável (viz_size proporcional à raiz quadrada dos artigos distintos na mesma escala global)
    # Área do círculo proporcional a n_artigos_dois_periodos -> raio proporcional a sqrt(n).
    min_size, max_size = 12.0, 60.0
    sqrt_max = math.sqrt(global_max_node_articles) if global_max_node_articles > 0 else 1.0
    for tp in transition_payloads:
        for nd in tp["nodes"]:
            n_art = nd["n_artigos_dois_periodos"]
            if n_art <= 0:
                nd["viz_size"] = round(min_size * 0.75, 2)
            else:
                nd["viz_size"] = round(min_size + (max_size - min_size) * (math.sqrt(n_art) / sqrt_max), 2)

    return {
        "esquema_id": scheme.esquema_id,
        "total_movimentacoes_individuais": len(mov_batch),
        "global_scales": {
            "max_node_articles": global_max_node_articles,
            "max_edge_weight": global_max_edge_weight,
            "viz_node_size_range": [min_size, max_size],
            "formula_esperado_acaso": "E(A->B) = out_deg(A) * in_deg(B) / sum_{k != A} in_deg(k)",
        },
        "transitions": transition_payloads,
    }
