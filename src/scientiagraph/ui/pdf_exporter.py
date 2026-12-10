"""Exportador determinístico de relatórios Markdown para PDF (A4) usando Matplotlib PdfPages.

Não introduz infraestrutura ou dependências externas além da pilha obrigatória (§4).
Suporta títulos (#, ##, ###), listas, blocos de código, tabelas Markdown com quebra de linha,
regras horizontais e caracteres Unicode/português com paginação automática.
"""

from __future__ import annotations

import io
import re
import textwrap
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle


A4_W, A4_H = 8.27, 11.69  # polegadas (210 × 297 mm)
MARGIN_X = 0.65 / A4_W
MARGIN_TOP = 1.0 - (0.68 / A4_H)
MARGIN_BOTTOM = 0.65 / A4_H
CONTENT_W = 1.0 - 2.0 * MARGIN_X

NAVY = "#1F4E78"
SLATE = "#2E5B88"
DARK = "#1E1E1E"
MUTED = "#555555"
BORDER = "#CBD5E1"
ZEBRA = "#F4F7FA"
CODE_BG = "#F1F5F9"


def _clean_inline_markdown(text: str) -> str:
    """Remove marcação inline Markdown preservando texto limpo e símbolos Unicode legíveis."""
    s = text.strip()
    # Converte links Markdown [rotulo](url) -> rotulo
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    # Converte fórmulas LaTeX simples comuns nos relatórios para Unicode limpo
    s = s.replace(r"\subset", "⊂").replace(r"\cap", "∩").replace(r"\cup", "∪")
    s = s.replace(r"\rho", "ρ").replace(r"\times", "×").replace(r"\div", "÷")
    s = s.replace(r"\text{", "").replace("$$", "")
    # Remove negrito/itálico/código inline
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"__([^_]+)__", r"\1", s)
    s = re.sub(r"\*([^*]+)\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    # Remove chaves residuais de \text{...}
    s = s.replace("{", "").replace("}", "")
    return s


def _is_table_separator(line: str) -> bool:
    stripped = line.strip()
    if not stripped.startswith("|"):
        return False
    cells = [c.strip() for c in stripped.strip("|").split("|")]
    return all(bool(re.fullmatch(r":?-{2,}:?", c)) for c in cells if c != "")


def _parse_table_row(line: str) -> list[str]:
    stripped = line.strip().strip("|")
    return [_clean_inline_markdown(c) for c in stripped.split("|")]


def _parse_markdown_blocks(md_text: str) -> list[dict[str, Any]]:
    """Converte Markdown em lista estruturada de blocos renderizáveis."""
    lines = md_text.splitlines()
    blocks: list[dict[str, Any]] = []
    i = 0
    n = len(lines)

    while i < n:
        raw = lines[i]
        stripped = raw.strip()

        if not stripped:
            i += 1
            continue

        # Bloco de código cercado ```
        if stripped.startswith("```"):
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            blocks.append({"type": "code", "lines": code_lines})
            continue

        # Regra horizontal ---
        if re.fullmatch(r"-{3,}|\*{3,}|_{3,}", stripped):
            blocks.append({"type": "hr"})
            i += 1
            continue

        # Títulos
        if stripped.startswith("### "):
            blocks.append({"type": "h3", "text": _clean_inline_markdown(stripped[4:])})
            i += 1
            continue
        if stripped.startswith("## "):
            blocks.append({"type": "h2", "text": _clean_inline_markdown(stripped[3:])})
            i += 1
            continue
        if stripped.startswith("# "):
            blocks.append({"type": "h1", "text": _clean_inline_markdown(stripped[2:])})
            i += 1
            continue

        # Tabela Markdown
        if stripped.startswith("|") and (i + 1 < n) and _is_table_separator(lines[i + 1]):
            header = _parse_table_row(stripped)
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(_parse_table_row(lines[i]))
                i += 1
            blocks.append({"type": "table", "header": header, "rows": rows})
            continue

        # Item de lista (com recuo)
        m_ul = re.match(r"^(\s*)[-*]\s+(.*)$", raw)
        if m_ul:
            indent = len(m_ul.group(1)) // 2
            blocks.append({"type": "li", "indent": indent, "bullet": "•", "text": _clean_inline_markdown(m_ul.group(2))})
            i += 1
            continue

        m_ol = re.match(r"^(\s*)(\d+\.)\s+(.*)$", raw)
        if m_ol:
            indent = len(m_ol.group(1)) // 2
            blocks.append({"type": "li", "indent": indent, "bullet": m_ol.group(2), "text": _clean_inline_markdown(m_ol.group(3))})
            i += 1
            continue

        # Parágrafo normal (agrupa linhas contíguas)
        para_lines = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith("#")
                or nxt.startswith("```")
                or nxt.startswith("|")
                or re.fullmatch(r"-{3,}|\*{3,}", nxt)
                or re.match(r"^[-*]\s+", nxt)
                or re.match(r"^\d+\.\s+", nxt)
            ):
                break
            para_lines.append(nxt)
            i += 1
        blocks.append({"type": "p", "text": _clean_inline_markdown(" ".join(para_lines))})

    return blocks


class _PdfPaginator:
    def __init__(self, doc_title: str) -> None:
        self.doc_title = doc_title
        self.pages: list[tuple[plt.Figure, plt.Axes]] = []
        self.y = MARGIN_TOP
        self._new_page()

    def _new_page(self) -> None:
        fig = plt.figure(figsize=(A4_W, A4_H))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

        # Cabeçalho discreto a partir da página 2
        if self.pages:
            hdr_txt = self.doc_title
            if len(hdr_txt) > 85:
                hdr_txt = hdr_txt[:84].rsplit(" ", 1)[0] + "…"
            ax.text(
                MARGIN_X,
                1.0 - 0.36 / A4_H,
                hdr_txt,
                fontsize=7.5,
                color=MUTED,
                va="center",
                parse_math=False,
            )
            ax.plot(
                [MARGIN_X, 1.0 - MARGIN_X],
                [1.0 - 0.48 / A4_H, 1.0 - 0.48 / A4_H],
                color=BORDER,
                linewidth=0.6,
            )
        self.pages.append((fig, ax))
        self.y = MARGIN_TOP

    @property
    def ax(self) -> plt.Axes:
        return self.pages[-1][1]

    def ensure_space(self, needed_h: float) -> None:
        if self.y - needed_h < MARGIN_BOTTOM:
            self._new_page()

    def draw_h1(self, text: str) -> None:
        wrapped = textwrap.wrap(text, width=62) or [text]
        line_h = 0.025
        total_h = len(wrapped) * line_h + 0.018
        self.ensure_space(total_h)
        for ln in wrapped:
            self.ax.text(MARGIN_X, self.y, ln, fontsize=14.5, fontweight="bold", color=NAVY, va="top", parse_math=False)
            self.y -= line_h
        self.y -= 0.004
        self.ax.plot([MARGIN_X, 1.0 - MARGIN_X], [self.y, self.y], color=NAVY, linewidth=1.4)
        self.y -= 0.014

    def draw_h2(self, text: str) -> None:
        wrapped = textwrap.wrap(text, width=76) or [text]
        line_h = 0.021
        self.y -= 0.008
        self.ensure_space(len(wrapped) * line_h + 0.016)
        for ln in wrapped:
            self.ax.text(MARGIN_X, self.y, ln, fontsize=11.5, fontweight="bold", color=SLATE, va="top", parse_math=False)
            self.y -= line_h
        self.y -= 0.006

    def draw_h3(self, text: str) -> None:
        wrapped = textwrap.wrap(text, width=86) or [text]
        line_h = 0.018
        self.y -= 0.005
        self.ensure_space(len(wrapped) * line_h + 0.01)
        for ln in wrapped:
            self.ax.text(MARGIN_X, self.y, ln, fontsize=9.8, fontweight="bold", color=DARK, va="top", parse_math=False)
            self.y -= line_h
        self.y -= 0.004

    def draw_paragraph(self, text: str) -> None:
        wrapped = textwrap.wrap(text, width=96) or [text]
        line_h = 0.0155
        for ln in wrapped:
            self.ensure_space(line_h + 0.004)
            self.ax.text(MARGIN_X, self.y, ln, fontsize=8.8, color=DARK, va="top", parse_math=False)
            self.y -= line_h
        self.y -= 0.007

    def draw_list_item(self, bullet: str, text: str, indent: int) -> None:
        x_bullet = MARGIN_X + indent * 0.022
        x_text = x_bullet + 0.022
        avail_chars = max(45, int(92 - indent * 4))
        wrapped = textwrap.wrap(text, width=avail_chars) or [text]
        line_h = 0.015
        for idx, ln in enumerate(wrapped):
            self.ensure_space(line_h + 0.003)
            if idx == 0:
                self.ax.text(x_bullet, self.y, bullet, fontsize=8.6, fontweight="bold", color=SLATE, va="top", parse_math=False)
            self.ax.text(x_text, self.y, ln, fontsize=8.6, color=DARK, va="top", parse_math=False)
            self.y -= line_h
        self.y -= 0.0035

    def draw_code(self, code_lines: list[str]) -> None:
        line_h = 0.0135
        wrapped_all: list[str] = []
        for cl in code_lines:
            if not cl:
                wrapped_all.append("")
            else:
                wrapped_all.extend(textwrap.wrap(cl, width=96, replace_whitespace=False, drop_whitespace=False) or [""])
        if not wrapped_all:
            return
        # Quebra bloco longo entre páginas se necessário
        chunk_start = 0
        while chunk_start < len(wrapped_all):
            max_lines = max(3, int((self.y - MARGIN_BOTTOM - 0.014) / line_h))
            if max_lines < 4:
                self._new_page()
                max_lines = max(3, int((self.y - MARGIN_BOTTOM - 0.014) / line_h))
            chunk = wrapped_all[chunk_start : chunk_start + max_lines]
            box_h = len(chunk) * line_h + 0.012
            rect = Rectangle(
                (MARGIN_X, self.y - box_h),
                CONTENT_W,
                box_h,
                facecolor=CODE_BG,
                edgecolor=BORDER,
                linewidth=0.5,
            )
            self.ax.add_patch(rect)
            cy = self.y - 0.006
            for ln in chunk:
                self.ax.text(MARGIN_X + 0.008, cy, ln, fontsize=7.3, family="DejaVu Sans Mono", color=DARK, va="top", parse_math=False)
                cy -= line_h
            self.y -= box_h + 0.008
            chunk_start += len(chunk)

    def draw_hr(self) -> None:
        self.ensure_space(0.016)
        self.y -= 0.004
        self.ax.plot([MARGIN_X, 1.0 - MARGIN_X], [self.y, self.y], color=BORDER, linewidth=0.8)
        self.y -= 0.010

    def draw_table(self, header: list[str], rows: list[list[str]]) -> None:
        ncols = max(len(header), max((len(r) for r in rows), default=0))
        if ncols == 0:
            return
        hdr = header + [""] * (ncols - len(header))
        norm_rows = [r + [""] * (ncols - len(r)) for r in rows]

        # Calcula largura proporcional das colunas baseada no comprimento médio/máximo (com piso e teto)
        col_scores = []
        for c in range(ncols):
            lens = [len(hdr[c])] + [len(r[c]) for r in norm_rows[:30]]
            col_scores.append(max(6.0, min(42.0, max(lens) * 0.65 + (sum(lens) / len(lens)) * 0.35)))
        total_score = sum(col_scores) or 1.0
        col_widths = [CONTENT_W * (s / total_score) for s in col_scores]
        col_xs = [MARGIN_X]
        for w in col_widths[:-1]:
            col_xs.append(col_xs[-1] + w)

        font_sz = 7.4 if ncols <= 6 else (6.4 if ncols <= 9 else 5.2)
        chars_per_unit = 112.0 if font_sz >= 7.0 else (122.0 if font_sz >= 6.0 else 136.0)
        line_h = 0.0128 if font_sz >= 7.0 else (0.0112 if font_sz >= 6.0 else 0.0102)

        def _wrap_row(cells: list[str]) -> tuple[list[list[str]], float]:
            wrapped_cols = []
            max_l = 1
            for c, val in enumerate(cells):
                w_chars = max(5, int(col_widths[c] * chars_per_unit))
                wl = textwrap.wrap(val, width=w_chars, break_long_words=True, break_on_hyphens=True) or [""]
                wrapped_cols.append(wl)
                max_l = max(max_l, len(wl))
            return wrapped_cols, max_l * line_h + 0.008

        def _render_header() -> None:
            w_hdr, h_hdr = _wrap_row(hdr)
            self.ensure_space(h_hdr + 0.02)
            self.ax.add_patch(
                Rectangle((MARGIN_X, self.y - h_hdr), CONTENT_W, h_hdr, facecolor=NAVY, edgecolor=NAVY, linewidth=0.5)
            )
            for c, lines_c in enumerate(w_hdr):
                cy = self.y - 0.004
                for ln in lines_c:
                    self.ax.text(
                        col_xs[c] + 0.004,
                        cy,
                        ln,
                        fontsize=font_sz,
                        fontweight="bold",
                        color="white",
                        va="top",
                        parse_math=False,
                    )
                    cy -= line_h
            self.y -= h_hdr

        self.y -= 0.004
        _render_header()
        for r_idx, r in enumerate(norm_rows):
            w_row, h_row = _wrap_row(r)
            if self.y - h_row < MARGIN_BOTTOM:
                self._new_page()
                _render_header()
            bg = ZEBRA if (r_idx % 2 == 1) else "white"
            self.ax.add_patch(
                Rectangle((MARGIN_X, self.y - h_row), CONTENT_W, h_row, facecolor=bg, edgecolor=BORDER, linewidth=0.4)
            )
            for c, lines_c in enumerate(w_row):
                cy = self.y - 0.004
                for ln in lines_c:
                    self.ax.text(
                        col_xs[c] + 0.004,
                        cy,
                        ln,
                        fontsize=font_sz,
                        color=DARK,
                        va="top",
                        parse_math=False,
                    )
                    cy -= line_h
            self.y -= h_row
        self.y -= 0.010

    def finalize_to_bytes(self) -> bytes:
        total = len(self.pages)
        buf = io.BytesIO()
        with PdfPages(buf) as pdf:
            for idx, (fig, ax) in enumerate(self.pages, start=1):
                ax.plot([MARGIN_X, 1.0 - MARGIN_X], [0.48 / A4_H, 0.48 / A4_H], color=BORDER, linewidth=0.6)
                ax.text(
                    MARGIN_X,
                    0.32 / A4_H,
                    "ScientiaGraph — Plataforma de Curadoria e Análise de Redes Científicas (PBL 3 / PPGCI-UFES)",
                    fontsize=7.2,
                    color=MUTED,
                    va="center",
                    parse_math=False,
                )
                ax.text(
                    1.0 - MARGIN_X,
                    0.32 / A4_H,
                    f"Página {idx} de {total}",
                    fontsize=7.2,
                    color=MUTED,
                    ha="right",
                    va="center",
                    parse_math=False,
                )
                pdf.savefig(fig)
                plt.close(fig)
        return buf.getvalue()


def markdown_to_pdf_bytes(md_text: str, title: str = "ScientiaGraph — Relatório") -> bytes:
    """Converte uma string Markdown em bytes PDF (A4) prontos para gravação ou download."""
    blocks = _parse_markdown_blocks(md_text)
    doc_title = title
    for b in blocks:
        if b["type"] == "h1":
            doc_title = b["text"]
            break

    pag = _PdfPaginator(doc_title=doc_title)
    for blk in blocks:
        btype = blk["type"]
        if btype == "h1":
            pag.draw_h1(blk["text"])
        elif btype == "h2":
            pag.draw_h2(blk["text"])
        elif btype == "h3":
            pag.draw_h3(blk["text"])
        elif btype == "p":
            pag.draw_paragraph(blk["text"])
        elif btype == "li":
            pag.draw_list_item(blk["bullet"], blk["text"], blk["indent"])
        elif btype == "code":
            pag.draw_code(blk["lines"])
        elif btype == "hr":
            pag.draw_hr()
        elif btype == "table":
            pag.draw_table(blk["header"], blk["rows"])
    return pag.finalize_to_bytes()


def export_markdown_file_to_pdf(md_path: Path, pdf_path: Path) -> Path:
    """Converte um arquivo `.md` em `.pdf` preservando o título e estrutura."""
    md_text = md_path.read_text(encoding="utf-8")
    pdf_bytes = markdown_to_pdf_bytes(md_text, title=md_path.stem)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(pdf_bytes)
    return pdf_path


def export_all_project_reports_to_pdf(
    docs_dir: Path,
    reports_dir: Path,
    pdf_docs_dir: Path,
) -> list[dict[str, str]]:
    """Exporta todos os relatórios `.md` em `docs/` e `data/reports/` para versões `.pdf`."""
    exported: list[dict[str, str]] = []
    if docs_dir.exists():
        for md in sorted(docs_dir.glob("*.md")):
            dest = pdf_docs_dir / f"{md.stem}.pdf"
            export_markdown_file_to_pdf(md, dest)
            exported.append({"source_md": str(md.resolve()), "dest_pdf": str(dest.resolve())})

    if reports_dir.exists():
        for md in sorted(reports_dir.glob("*.md")):
            dest = reports_dir / f"{md.stem}.pdf"
            export_markdown_file_to_pdf(md, dest)
            exported.append({"source_md": str(md.resolve()), "dest_pdf": str(dest.resolve())})
    return exported
