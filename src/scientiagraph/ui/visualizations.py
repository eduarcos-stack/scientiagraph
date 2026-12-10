"""Visualizações científicas interativas (Plotly) e de alta resolução (Matplotlib) para o ScientiaGraph."""

from __future__ import annotations

import math
import sqlite3
from pathlib import Path
from typing import Any, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from scientiagraph.gold.movements import ensure_fixed_node_layout
from scientiagraph.gold.presence import distinct_articles_by_journal_period, load_periodization_scheme


def _load_transition_networks_from_db(
    conn: sqlite3.Connection,
    esquema_id: str,
) -> tuple[list[dict[str, Any]], int, int]:
    """Carrega nós (com coordenadas fixas e artigos distintos) e arestas das transições do esquema."""
    scheme = load_periodization_scheme(conn, esquema_id)
    coords = ensure_fixed_node_layout(conn, scheme)
    art_counts = distinct_articles_by_journal_period(conn, scheme)

    journals = conn.execute(
        """
        SELECT per_id, sigla, titulo, qualis_2021_2024, in_strict_6_subset
        FROM periodico
        WHERE in_corpus_17 = 1
        ORDER BY per_id
        """
    ).fetchall()

    period_codes = [p.code for p in scheme.periods]
    period_labels = {p.code: p.label for p in scheme.periods}
    transitions = [(period_codes[i], period_codes[i + 1]) for i in range(len(period_codes) - 1)]

    max_node_articles = 0
    max_edge_weight = 0
    nets: list[dict[str, Any]] = []

    for po, pd_code in transitions:
        nodes = []
        for j in journals:
            pid = j["per_id"]
            n_both = art_counts.get((pid, po), 0) + art_counts.get((pid, pd_code), 0)
            max_node_articles = max(max_node_articles, n_both)
            x, y = coords[pid]
            nodes.append(
                {
                    "per_id": pid,
                    "sigla": j["sigla"],
                    "titulo": j["titulo"],
                    "n_artigos": n_both,
                    "x": x,
                    "y": y,
                }
            )

        erows = conn.execute(
            """
            SELECT per_origem_id, per_destino_id,
                   COUNT(*) AS peso,
                   SUM(eh_circulacao_nova) AS novas
            FROM gold_movimentacao
            WHERE esquema_id = ? AND entidade_tipo = 'autor'
              AND periodo_origem = ? AND periodo_destino = ?
            GROUP BY per_origem_id, per_destino_id
            ORDER BY peso DESC
            """,
            (esquema_id, po, pd_code),
        ).fetchall()

        edges = []
        for er in erows:
            w = int(er["peso"])
            max_edge_weight = max(max_edge_weight, w)
            edges.append(
                {
                    "source": er["per_origem_id"],
                    "target": er["per_destino_id"],
                    "peso": w,
                    "novas": int(er["novas"] or 0),
                }
            )

        nets.append(
            {
                "transicao": f"{po}_{pd_code}",
                "titulo": f"{po} ({period_labels[po]}) → {pd_code} ({period_labels[pd_code]})",
                "nodes": nodes,
                "edges": edges,
            }
        )
    return nets, max(1, max_node_articles), max(1, max_edge_weight)


def make_plotly_movement_network(
    conn: sqlite3.Connection,
    esquema_id: str,
    transicao_codigo: str,
    min_edge_weight: int = 1,
) -> go.Figure:
    """Gera figura Plotly interativa de uma rede direcionada preservando coordenadas fixas e escala global."""
    nets, max_art, max_w = _load_transition_networks_from_db(conn, esquema_id)
    target = next((n for n in nets if n["transicao"] == transicao_codigo), nets[0] if nets else None)
    if target is None:
        return go.Figure()

    node_map = {n["per_id"]: n for n in target["nodes"]}
    fig = go.Figure()

    # Arestas direcionadas com anotações de seta
    annotations = []
    for ed in target["edges"]:
        if ed["peso"] < min_edge_weight:
            continue
        s = node_map[ed["source"]]
        t = node_map[ed["target"]]
        width = 0.8 + 5.2 * (ed["peso"] / max_w)
        alpha = 0.25 + 0.65 * (ed["peso"] / max_w)
        fig.add_trace(
            go.Scatter(
                x=[s["x"], (s["x"] + t["x"]) / 2.0, t["x"]],
                y=[s["y"], (s["y"] + t["y"]) / 2.0, t["y"]],
                mode="lines",
                line=dict(width=width, color=f"rgba(31, 78, 120, {alpha:.2f})"),
                hoverinfo="text",
                hovertext=(
                    f"{s['sigla'].upper()} → {t['sigla'].upper()}<br>"
                    f"Autores distintos: {ed['peso']}<br>"
                    f"Circulação nova: {ed['novas']}"
                ),
                showlegend=False,
            )
        )
        # Encurta seta para parar na borda do nó destino
        dx, dy = t["x"] - s["x"], t["y"] - s["y"]
        dist = math.hypot(dx, dy) or 1.0
        shrink = 48.0 / dist
        annotations.append(
            dict(
                ax=s["x"] + dx * 0.15,
                ay=s["y"] + dy * 0.15,
                x=t["x"] - dx * shrink,
                y=t["y"] - dy * shrink,
                xref="x",
                yref="y",
                axref="x",
                ayref="y",
                showarrow=True,
                arrowhead=2,
                arrowsize=1.1,
                arrowwidth=max(1.0, width * 0.5),
                arrowcolor=f"rgba(31, 78, 120, {alpha:.2f})",
            )
        )

    # Nós com tamanho proporcional à raiz quadrada dos artigos distintos nos dois períodos (escala global)
    xs, ys, sizes, colors, labels, hovers = [], [], [], [], [], []
    sqrt_max = math.sqrt(max_art)
    for nd in target["nodes"]:
        xs.append(nd["x"])
        ys.append(nd["y"])
        n_a = nd["n_artigos"]
        sz = 16.0 if n_a <= 0 else (18.0 + 38.0 * (math.sqrt(n_a) / sqrt_max))
        sizes.append(round(sz, 1))
        colors.append("#4682B4" if n_a > 0 else "#CCCCCC")
        labels.append(f"{nd['sigla'].upper()}\n({n_a})")
        hovers.append(
            f"<b>{nd['titulo']} ({nd['sigla'].upper()})</b><br>"
            f"Artigos distintos nos 2 períodos: {n_a}"
            + ("" if n_a > 0 else "<br><i>Aguardando auditoria prévia</i>")
        )

    fig.add_trace(
        go.Scatter(
            x=xs,
            y=ys,
            mode="markers+text",
            text=labels,
            textposition="middle center",
            textfont=dict(size=9, color="#111111"),
            marker=dict(size=sizes, color=colors, line=dict(width=1.5, color="#1F3A52")),
            hoverinfo="text",
            hovertext=hovers,
            showlegend=False,
        )
    )

    fig.update_layout(
        title=dict(text=f"Rede Direcionada de Movimentação — {target['titulo']}", x=0.5),
        annotations=annotations,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[-650, 650]),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[-650, 650], scaleanchor="x"),
        height=640,
        margin=dict(l=20, r=20, t=55, b=20),
        plot_bgcolor="white",
    )
    return fig


def export_matplotlib_4_networks_panel(
    conn: sqlite3.Connection,
    esquema_id: str,
    dest_png: Path,
    min_edge_weight: int = 5,
    dpi: int = 300,
) -> Path:
    """Gera figura comparativa 2×2 em Matplotlib (300 DPI) com coordenadas fixas e escalas idênticas."""
    nets, max_art, max_w = _load_transition_networks_from_db(conn, esquema_id)
    n_panels = max(1, len(nets))
    ncols = 2 if n_panels > 1 else 1
    nrows = math.ceil(n_panels / ncols)

    fig, axes = plt.subplots(nrows, ncols, figsize=(7.5 * ncols, 6.8 * nrows), dpi=dpi)
    axes_flat = np.atleast_1d(axes).ravel()
    sqrt_max = math.sqrt(max_art)

    for idx, net in enumerate(nets):
        ax = axes_flat[idx]
        node_map = {n["per_id"]: n for n in net["nodes"]}

        # Arestas
        for ed in net["edges"]:
            if ed["peso"] < min_edge_weight:
                continue
            s = node_map[ed["source"]]
            t = node_map[ed["target"]]
            lw = 0.5 + 3.8 * (ed["peso"] / max_w)
            alpha = 0.25 + 0.65 * (ed["peso"] / max_w)
            ax.annotate(
                "",
                xy=(t["x"], t["y"]),
                xytext=(s["x"], s["y"]),
                arrowprops=dict(
                    arrowstyle="-|>",
                    lw=lw,
                    color="#1F4E78",
                    alpha=alpha,
                    shrinkA=18,
                    shrinkB=20,
                    connectionstyle="arc3,rad=0.08",
                ),
                zorder=1,
            )

        # Nós
        for nd in net["nodes"]:
            n_a = nd["n_artigos"]
            area = 260 if n_a <= 0 else (350 + 2400 * (n_a / max_art))
            fc = "#5D99C6" if n_a > 0 else "#D3D3D3"
            ax.scatter([nd["x"]], [nd["y"]], s=area, c=fc, edgecolors="#1F3A52", linewidths=1.2, zorder=3)
            ax.text(
                nd["x"],
                nd["y"],
                f"{nd['sigla'].upper()}\n{n_a}",
                ha="center",
                va="center",
                fontsize=7.5,
                fontweight="bold",
                color="#111111",
                zorder=4,
            )

        ax.set_title(net["titulo"], fontsize=11, fontweight="bold", pad=10)
        ax.set_xlim(-640, 640)
        ax.set_ylim(-640, 640)
        ax.set_aspect("equal")
        ax.axis("off")

    for j in range(len(nets), len(axes_flat)):
        axes_flat[j].axis("off")

    fig.suptitle(
        f"Redes Direcionadas de Movimentação de Autores ({esquema_id}) — Layout Fixo e Escala Comparável (arestas ≥ {min_edge_weight})",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    dest_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest_png, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return dest_png


def make_plotly_jaccard_heatmap(
    conn: sqlite3.Connection,
    esquema_id: str,
) -> go.Figure:
    """Gera mapa de calor interativo da Matriz de Similaridade de Jaccard 17 × 17 (diagonal '—')."""
    rows = conn.execute(
        """
        SELECT j.per_a_id, pa.sigla AS sa, pa.titulo AS ta,
               j.per_b_id, pb.sigla AS sb, pb.titulo AS tb,
               j.n_a, j.n_b, j.intersecao, j.uniao, j.jaccard, j.coeficiente_sobreposicao,
               j.periodo_escopo
        FROM gold_jaccard j
        JOIN periodico pa ON pa.per_id = j.per_a_id
        JOIN periodico pb ON pb.per_id = j.per_b_id
        WHERE j.esquema_id = ? AND j.entidade_tipo = 'autor'
        ORDER BY j.per_a_id, j.per_b_id
        """,
        (esquema_id,),
    ).fetchall()
    if not rows:
        return go.Figure()

    escopo = rows[0]["periodo_escopo"]
    siglas = []
    seen = set()
    for r in rows:
        if r["sa"] not in seen:
            siglas.append(r["sa"])
            seen.add(r["sa"])

    n = len(siglas)
    idx = {s: i for i, s in enumerate(siglas)}
    z = np.full((n, n), np.nan, dtype=float)
    text_mat = [["" for _ in range(n)] for _ in range(n)]
    hover_mat = [["" for _ in range(n)] for _ in range(n)]

    for r in rows:
        i, j = idx[r["sa"]], idx[r["sb"]]
        if i == j:
            text_mat[i][j] = "—"
            hover_mat[i][j] = f"<b>{r['ta']} ({r['sa'].upper()})</b><br>Autores distintos ({escopo}): {r['n_a']}"
        else:
            pct = round(float(r["jaccard"]) * 100.0, 1)
            z[i, j] = pct
            text_mat[i][j] = f"{pct:.1f}%" if (r["n_a"] > 0 and r["n_b"] > 0) else "s/d"
            hover_mat[i][j] = (
                f"<b>{r['sa'].upper()} ↔ {r['sb'].upper()}</b><br>"
                f"Jaccard: {pct:.2f}%<br>"
                f"Interseção: {r['intersecao']} | União: {r['uniao']}<br>"
                f"N({r['sa'].upper()})={r['n_a']} | N({r['sb'].upper()})={r['n_b']}<br>"
                f"Sobreposição: {round(float(r['coeficiente_sobreposicao'] or 0) * 100.0, 2)}%"
            )

    labels_up = [s.upper() for s in siglas]
    fig = go.Figure(
        data=go.Heatmap(
            z=z,
            x=labels_up,
            y=labels_up,
            text=text_mat,
            texttemplate="%{text}",
            textfont=dict(size=9),
            hovertext=hover_mat,
            hoverinfo="text",
            colorscale="Viridis",
            colorbar=dict(title="Similaridade (%)"),
            zmin=0,
        )
    )
    fig.update_layout(
        title=dict(text=f"Similaridade entre Periódicos — Coeficiente de Jaccard (%) ({escopo})", x=0.5),
        yaxis=dict(autorange="reversed"),
        height=680,
        margin=dict(l=80, r=40, t=60, b=80),
    )
    return fig


def export_matplotlib_jaccard_heatmap(
    conn: sqlite3.Connection,
    esquema_id: str,
    dest_png: Path,
    dpi: int = 300,
) -> Path:
    """Exporta mapa de calor 17 × 17 em Matplotlib (300 DPI) no padrão da figura ilustrativa (§10)."""
    rows = conn.execute(
        """
        SELECT j.per_a_id, pa.sigla AS sa, j.per_b_id, pb.sigla AS sb,
               j.n_a, j.n_b, j.jaccard, j.periodo_escopo
        FROM gold_jaccard j
        JOIN periodico pa ON pa.per_id = j.per_a_id
        JOIN periodico pb ON pb.per_id = j.per_b_id
        WHERE j.esquema_id = ? AND j.entidade_tipo = 'autor'
        ORDER BY j.per_a_id, j.per_b_id
        """,
        (esquema_id,),
    ).fetchall()
    escopo = rows[0]["periodo_escopo"] if rows else ""
    siglas = []
    seen = set()
    for r in rows:
        if r["sa"] not in seen:
            siglas.append(r["sa"])
            seen.add(r["sa"])

    n = len(siglas)
    idx = {s: i for i, s in enumerate(siglas)}
    mat = np.full((n, n), np.nan, dtype=float)
    meta = {}
    for r in rows:
        i, j = idx[r["sa"]], idx[r["sb"]]
        meta[(i, j)] = (r["n_a"], r["n_b"])
        if i != j and r["n_a"] > 0 and r["n_b"] > 0:
            mat[i, j] = float(r["jaccard"]) * 100.0

    fig, ax = plt.subplots(figsize=(11, 9.5), dpi=dpi)
    cmap = plt.get_cmap("viridis").with_extremes(bad="white")
    vmax = float(np.nanmax(mat)) if not np.all(np.isnan(mat)) else 10.0
    im = ax.imshow(mat, cmap=cmap, vmin=0, vmax=max(vmax, 1.0))

    labels = [s.upper() for s in siglas]
    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8.5)
    ax.set_yticklabels(labels, fontsize=8.5)

    for i in range(n):
        for j in range(n):
            if i == j:
                ax.text(j, i, "—", ha="center", va="center", fontsize=9, fontweight="bold", color="#333333")
            else:
                na, nb = meta.get((i, j), (0, 0))
                if na == 0 or nb == 0:
                    ax.text(j, i, "s/d", ha="center", va="center", fontsize=6.5, color="#888888")
                else:
                    val = mat[i, j]
                    txt_color = "black" if val > vmax * 0.58 else "white"
                    ax.text(j, i, f"{val:.1f}%", ha="center", va="center", fontsize=6.8, fontweight="bold", color=txt_color)

    cbar = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
    cbar.set_label("Similaridade de Jaccard (%)", fontsize=10)
    ax.set_title(f"Similaridade entre Periódicos — Coeficiente de Jaccard ({escopo})", fontsize=13, fontweight="bold", pad=14)
    plt.tight_layout()
    dest_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest_png, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return dest_png
