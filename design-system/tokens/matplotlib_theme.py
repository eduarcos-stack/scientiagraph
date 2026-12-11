"""ScientiaGraph Design System v1.0 — Espelho Matplotlib/Seaborn (300 DPI)."""
import matplotlib as mpl
from matplotlib.colors import LinearSegmentedColormap

SG_COLORS = {
    "navy": "#1B365D",
    "navy_dark": "#132642",
    "teal": "#0F766E",
    "teal_graphic": "#0D9488",
    "slate_text": "#0F172A",
    "slate_muted": "#475569",
    "grid": "#E2E8F0",
    "border": "#CBD5E1",
    "bronze": "#9A5B25",
    "gold": "#A16207",
    "error": "#B91C1C",
    "warn": "#B45309",
    "ok": "#166534",
    "ai": "#3730A3",
    "diagonal_bg": "#F1F5F9",
}

SG_JACCARD_CMAP = LinearSegmentedColormap.from_list(
    "sg_teal_navy",
    ["#F8FAFC", "#CCFBF1", "#5EEAD4", "#0D9488", "#1F4E78", "#132642"],
)

SG_DIVERGING_CMAP = LinearSegmentedColormap.from_list(
    "sg_zscore",
    ["#B91C1C", "#FCA5A5", "#F1F5F9", "#5EEAD4", "#0F766E"],
)

SG_CATEGORICAL_SAFE = ["#1B365D", "#0F766E", "#B45309", "#6366F1", "#9A5B25", "#475569"]


def apply_scientiagraph_style() -> None:
    """Aplica o estilo editorial 300 DPI do ScientiaGraph globalmente no Matplotlib."""
    mpl.rcParams.update({
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
        "axes.edgecolor": SG_COLORS["border"],
        "axes.linewidth": 0.8,
        "axes.labelcolor": SG_COLORS["slate_text"],
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.grid": True,
        "grid.color": SG_COLORS["grid"],
        "grid.linewidth": 0.6,
        "xtick.color": SG_COLORS["slate_muted"],
        "ytick.color": SG_COLORS["slate_muted"],
        "font.family": "sans-serif",
        "font.sans-serif": ["Calibri", "Carlito", "IBM Plex Sans", "DejaVu Sans"],
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
    })


def add_cartographic_footer(fig, corpus_label: str, scheme: str, config_hash: str, utc_iso: str) -> None:
    """Adiciona metadado de proveniência (marginalia) no rodapé de figuras exportadas."""
    text = f"ScientiaGraph · {corpus_label} · ESQUEMA: {scheme} · HASH: {config_hash} · UTC: {utc_iso}"
    fig.text(0.01, 0.005, text, fontsize=7.5, color=SG_COLORS["slate_muted"], family="monospace")
