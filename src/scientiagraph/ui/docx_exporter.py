"""Exportador nativo Markdown -> Word (.docx / OOXML) 100% Python puro (zero dependências externas).

Produz arquivos `.docx` compatíveis com Microsoft Word, LibreOffice Writer e Google Docs:
- Página A4 (210 × 297 mm) com margens de 2,5 cm;
- Estilos nativos Heading1 / Heading2 / Heading3 (compatíveis com Painel de Navegação e Sumário do Word);
- Cabeçalho corrente e rodapé com numeração dinâmica de páginas (PAGE / NUMPAGES);
- Tabelas reais com cabeçalho azul-marinho (#1F4E78), zebrado suave, bordas, `tblHeader` e `cantSplit`;
- Blocos de código/diagramas monoespaçados (Consolas) com fundo cinza claro;
- Formatação inline de **negrito**, *itálico* e `código inline`.
"""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XML_NS = "http://www.w3.org/XML/1998/namespace"

ET.register_namespace("w", W_NS)
ET.register_namespace("r", R_NS)


def _w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def _sub(parent: ET.Element, tag: str, attrib: dict[str, str] | None = None) -> ET.Element:
    el = ET.SubElement(parent, _w(tag))
    if attrib:
        for k, v in attrib.items():
            if k.startswith("xml:"):
                el.set(f"{{{XML_NS}}}{k[4:]}", v)
            elif k.startswith("r:"):
                el.set(f"{{{R_NS}}}{k[2:]}", v)
            else:
                el.set(_w(k), v)
    return el


# ---------------------------------------------------------------------------
# Inline Markdown parser (**bold**, *italic*, `code`)
# ---------------------------------------------------------------------------

_INLINE_RE = re.compile(
    r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*\n]+\*)"
)


def _append_inline_runs(
    p: ET.Element,
    text: str,
    *,
    base_size_half_pt: int = 21,
    base_color: str = "1E293B",
    base_bold: bool = False,
    base_italic: bool = False,
    font_name: str = "Calibri",
) -> None:
    """Adiciona runs OOXML respeitando **negrito**, *itálico* e `código`."""
    pos = 0
    for m in _INLINE_RE.finditer(text):
        if m.start() > pos:
            _add_run(
                p,
                text[pos : m.start()],
                size_half_pt=base_size_half_pt,
                color=base_color,
                bold=base_bold,
                italic=base_italic,
                font_name=font_name,
            )
        token = m.group(0)
        if token.startswith("`") and token.endswith("`"):
            _add_run(
                p,
                token[1:-1],
                size_half_pt=max(16, base_size_half_pt - 2),
                color="0F172A",
                bold=base_bold,
                italic=False,
                font_name="Consolas",
                shading_fill="EEF2F6",
            )
        elif token.startswith("**") and token.endswith("**"):
            _add_run(
                p,
                token[2:-2],
                size_half_pt=base_size_half_pt,
                color=base_color,
                bold=True,
                italic=base_italic,
                font_name=font_name,
            )
        elif token.startswith("*") and token.endswith("*"):
            _add_run(
                p,
                token[1:-1],
                size_half_pt=base_size_half_pt,
                color=base_color,
                bold=base_bold,
                italic=True,
                font_name=font_name,
            )
        pos = m.end()

    if pos < len(text):
        _add_run(
            p,
            text[pos:],
            size_half_pt=base_size_half_pt,
            color=base_color,
            bold=base_bold,
            italic=base_italic,
            font_name=font_name,
        )


def _add_run(
    p: ET.Element,
    text: str,
    *,
    size_half_pt: int = 21,
    color: str = "1E293B",
    bold: bool = False,
    italic: bool = False,
    font_name: str = "Calibri",
    shading_fill: str | None = None,
) -> ET.Element:
    r = _sub(p, "r")
    rPr = _sub(r, "rPr")
    _sub(rPr, "rFonts", {"ascii": font_name, "hAnsi": font_name, "cs": font_name})
    if bold:
        _sub(rPr, "b")
    if italic:
        _sub(rPr, "i")
    _sub(rPr, "color", {"val": color})
    _sub(rPr, "sz", {"val": str(size_half_pt)})
    _sub(rPr, "szCs", {"val": str(size_half_pt)})
    if shading_fill:
        _sub(rPr, "shd", {"val": "clear", "color": "auto", "fill": shading_fill})
    t = _sub(r, "t", {"xml:space": "preserve"})
    t.text = text
    return r


# ---------------------------------------------------------------------------
# Block builders (Paragraphs, Headings, Lists, Code Blocks, Tables)
# ---------------------------------------------------------------------------


def _add_paragraph(
    body: ET.Element,
    text: str,
    *,
    style: str | None = None,
    space_before: int = 0,
    space_after: int = 120,
    line_spacing: int = 276,
    left_indent: int = 0,
    hanging_indent: int = 0,
    keep_next: bool = False,
    border_bottom: str | None = None,
    base_size_half_pt: int = 21,
    base_color: str = "1E293B",
    base_bold: bool = False,
    align: str | None = None,
) -> ET.Element:
    p = _sub(body, "p")
    pPr = _sub(p, "pPr")
    if style:
        _sub(pPr, "pStyle", {"val": style})
    if keep_next:
        _sub(pPr, "keepNext")
    if border_bottom:
        pBdr = _sub(pPr, "pBdr")
        _sub(pBdr, "bottom", {"val": "single", "sz": "6", "space": "4", "color": border_bottom})
    _sub(
        pPr,
        "spacing",
        {
            "before": str(space_before),
            "after": str(space_after),
            "line": str(line_spacing),
            "lineRule": "auto",
        },
    )
    if left_indent or hanging_indent:
        ind_attr = {"left": str(left_indent)}
        if hanging_indent:
            ind_attr["hanging"] = str(hanging_indent)
        _sub(pPr, "ind", ind_attr)
    if align:
        _sub(pPr, "jc", {"val": align})
    if text:
        _append_inline_runs(
            p,
            text,
            base_size_half_pt=base_size_half_pt,
            base_color=base_color,
            base_bold=base_bold,
        )
    return p


def _add_code_block(body: ET.Element, code_lines: list[str]) -> None:
    """Bloco monoespaçado em tabela de 1 célula para borda e sombreamento uniforme sem quebras."""
    tbl = _sub(body, "tbl")
    tblPr = _sub(tbl, "tblPr")
    _sub(tblPr, "tblW", {"w": "9072", "type": "dxa"})
    borders = _sub(tblPr, "tblBorders")
    _sub(borders, "top", {"val": "single", "sz": "4", "space": "0", "color": "CBD5E1"})
    _sub(borders, "bottom", {"val": "single", "sz": "4", "space": "0", "color": "CBD5E1"})
    _sub(borders, "right", {"val": "single", "sz": "4", "space": "0", "color": "CBD5E1"})
    _sub(borders, "left", {"val": "single", "sz": "18", "space": "0", "color": "1F4E78"})

    tr = _sub(tbl, "tr")
    trPr = _sub(tr, "trPr")
    _sub(trPr, "cantSplit")
    tc = _sub(tr, "tc")
    tcPr = _sub(tc, "tcPr")
    _sub(tcPr, "tcW", {"w": "9072", "type": "dxa"})
    _sub(tcPr, "shd", {"val": "clear", "color": "auto", "fill": "F4F6F9"})
    tcMar = _sub(tcPr, "tcMar")
    _sub(tcMar, "top", {"w": "120", "type": "dxa"})
    _sub(tcMar, "bottom", {"w": "120", "type": "dxa"})
    _sub(tcMar, "left", {"w": "160", "type": "dxa"})
    _sub(tcMar, "right", {"w": "140", "type": "dxa"})

    for ln in code_lines:
        p = _sub(tc, "p")
        pPr = _sub(p, "pPr")
        _sub(pPr, "spacing", {"before": "0", "after": "0", "line": "220", "lineRule": "auto"})
        _add_run(p, ln if ln else " ", size_half_pt=15, color="0F172A", font_name="Consolas")

    # Espaçamento após o bloco
    _add_paragraph(body, "", space_before=0, space_after=80, line_spacing=120)


def _split_md_table_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _is_md_table_sep(line: str) -> bool:
    cells = _split_md_table_row(line)
    return bool(cells) and all(re.match(r"^:?-{2,}:?$", c.replace(" ", "")) for c in cells)


def _add_table(body: ET.Element, headers: list[str], rows: list[list[str]], alignments: list[str]) -> None:
    ncols = max(1, len(headers))
    total_w = 9072  # Largura útil A4 (21cm - 5cm margens = 16cm ≈ 9072 twips)

    # Calcula larguras proporcionais pelo comprimento típico de cada coluna (com piso e teto)
    col_lens = [max(4, len(h)) for h in headers]
    for row in rows:
        for i in range(min(ncols, len(row))):
            col_lens[i] = max(col_lens[i], min(55, len(row[i])))
    weights = [max(1.0, (ln ** 0.72)) for ln in col_lens]
    w_sum = sum(weights)
    col_widths = [max(680, int(total_w * w / w_sum)) for w in weights]
    diff = total_w - sum(col_widths)
    col_widths[-1] = max(680, col_widths[-1] + diff)

    tbl = _sub(body, "tbl")
    tblPr = _sub(tbl, "tblPr")
    _sub(tblPr, "tblW", {"w": str(total_w), "type": "dxa"})
    _sub(tblPr, "tblLayout", {"type": "fixed"})
    borders = _sub(tblPr, "tblBorders")
    for side in ("top", "bottom", "left", "right", "insideH", "insideV"):
        _sub(borders, side, {"val": "single", "sz": "4", "space": "0", "color": "CBD5E1"})

    tblGrid = _sub(tbl, "tblGrid")
    for w in col_widths:
        _sub(tblGrid, "gridCol", {"w": str(w)})

    def _build_row(cells: list[str], *, is_header: bool, zebra: bool) -> None:
        tr = _sub(tbl, "tr")
        trPr = _sub(tr, "trPr")
        _sub(trPr, "cantSplit")
        if is_header:
            _sub(trPr, "tblHeader")

        fill = "1F4E78" if is_header else ("F5F8FC" if zebra else "FFFFFF")
        txt_color = "FFFFFF" if is_header else "1E293B"
        sz = 18 if ncols <= 4 else 17

        for ci in range(ncols):
            val = cells[ci] if ci < len(cells) else ""
            tc = _sub(tr, "tc")
            tcPr = _sub(tc, "tcPr")
            _sub(tcPr, "tcW", {"w": str(col_widths[ci]), "type": "dxa"})
            _sub(tcPr, "shd", {"val": "clear", "color": "auto", "fill": fill})
            tcMar = _sub(tcPr, "tcMar")
            _sub(tcMar, "top", {"w": "70", "type": "dxa"})
            _sub(tcMar, "bottom", {"w": "70", "type": "dxa"})
            _sub(tcMar, "left", {"w": "95", "type": "dxa"})
            _sub(tcMar, "right", {"w": "95", "type": "dxa"})
            _sub(tcPr, "vAlign", {"val": "center"})

            p = _sub(tc, "p")
            pPr = _sub(p, "pPr")
            _sub(pPr, "spacing", {"before": "0", "after": "0", "line": "235", "lineRule": "auto"})
            if ci < len(alignments) and alignments[ci] in ("right", "center"):
                _sub(pPr, "jc", {"val": alignments[ci]})
            _append_inline_runs(
                p,
                val,
                base_size_half_pt=sz,
                base_color=txt_color,
                base_bold=is_header,
            )

    _build_row(headers, is_header=True, zebra=False)
    for ridx, row in enumerate(rows):
        _build_row(row, is_header=False, zebra=(ridx % 2 == 1))

    _add_paragraph(body, "", space_before=0, space_after=100, line_spacing=120)


# ---------------------------------------------------------------------------
# Pacote OOXML completo (.docx)
# ---------------------------------------------------------------------------

_CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>
  <Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
</Types>
"""

_ROOT_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""

_DOC_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>
</Relationships>
"""

_STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>
        <w:color w:val="1E293B"/>
        <w:sz w:val="21"/>
        <w:szCs w:val="21"/>
        <w:lang w:val="pt-BR"/>
      </w:rPr>
    </w:rPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:qFormat/>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Title">
    <w:name w:val="Title"/>
    <w:basedOn w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:before="60" w:after="140"/></w:pPr>
    <w:rPr>
      <w:b/><w:color w:val="1B365D"/><w:sz w:val="38"/><w:szCs w:val="38"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="0"/><w:spacing w:before="260" w:after="100"/></w:pPr>
    <w:rPr>
      <w:b/><w:color w:val="1F4E78"/><w:sz w:val="28"/><w:szCs w:val="28"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="1"/><w:spacing w:before="180" w:after="80"/></w:pPr>
    <w:rPr>
      <w:b/><w:color w:val="2B5B84"/><w:sz w:val="24"/><w:szCs w:val="24"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading3">
    <w:name w:val="heading 3"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="2"/><w:spacing w:before="140" w:after="60"/></w:pPr>
    <w:rPr>
      <w:b/><w:color w:val="334155"/><w:sz w:val="22"/><w:szCs w:val="22"/>
    </w:rPr>
  </w:style>
</w:styles>
"""


def _build_header_xml(header_text: str) -> bytes:
    hdr = ET.Element(_w("hdr"))
    p = _sub(hdr, "p")
    pPr = _sub(p, "pPr")
    pBdr = _sub(pPr, "pBdr")
    _sub(pBdr, "bottom", {"val": "single", "sz": "4", "space": "3", "color": "CBD5E1"})
    _sub(pPr, "jc", {"val": "right"})
    _add_run(p, header_text, size_half_pt=16, color="64748B", italic=True)
    return ET.tostring(hdr, encoding="utf-8", xml_declaration=True)


def _build_footer_xml() -> bytes:
    ftr = ET.Element(_w("ftr"))
    p = _sub(ftr, "p")
    pPr = _sub(p, "pPr")
    pBdr = _sub(pPr, "pBdr")
    _sub(pBdr, "top", {"val": "single", "sz": "4", "space": "3", "color": "CBD5E1"})
    _sub(pPr, "jc", {"val": "right"})

    _add_run(p, "ScientiaGraph · PBL 3 (ARSI / PPGCI-UFES)   |   Página ", size_half_pt=16, color="64748B")
    for field_name, suffix in (("PAGE", " de "), ("NUMPAGES", "")):
        r1 = _sub(p, "r")
        rPr1 = _sub(r1, "rPr")
        _sub(rPr1, "color", {"val": "64748B"})
        _sub(rPr1, "sz", {"val": "16"})
        _sub(r1, "fldChar", {"fldCharType": "begin"})

        r2 = _sub(p, "r")
        rPr2 = _sub(r2, "rPr")
        _sub(rPr2, "color", {"val": "64748B"})
        _sub(rPr2, "sz", {"val": "16"})
        it = _sub(r2, "instrText", {"xml:space": "preserve"})
        it.text = f" {field_name} "

        r3 = _sub(p, "r")
        rPr3 = _sub(r3, "rPr")
        _sub(rPr3, "color", {"val": "64748B"})
        _sub(rPr3, "sz", {"val": "16"})
        _sub(r3, "fldChar", {"fldCharType": "end"})

        if suffix:
            _add_run(p, suffix, size_half_pt=16, color="64748B")

    return ET.tostring(ftr, encoding="utf-8", xml_declaration=True)


def markdown_to_docx_bytes(
    markdown_text: str,
    *,
    header_title: str = "ScientiaGraph — Documentação Canônica (PBL 3 · PPGCI/UFES)",
) -> bytes:
    """Converte um documento Markdown em bytes de arquivo Microsoft Word `.docx` (OOXML A4)."""
    doc = ET.Element(_w("document"))
    body = _sub(doc, "body")

    lines = markdown_text.splitlines()
    i = 0
    n = len(lines)
    first_h1 = True

    while i < n:
        raw = lines[i]
        stripped = raw.strip()

        # Linha em branco
        if not stripped:
            i += 1
            continue

        # Bloco de código cercado ```
        if stripped.startswith("```"):
            i += 1
            code_lines: list[str] = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            _add_code_block(body, code_lines)
            continue

        # Régua horizontal ---
        if re.match(r"^-{3,}$", stripped):
            _add_paragraph(body, "", space_before=40, space_after=100, line_spacing=120, border_bottom="CBD5E1")
            i += 1
            continue

        # Tabela Markdown
        if "|" in stripped and i + 1 < n and _is_md_table_sep(lines[i + 1]):
            headers = _split_md_table_row(stripped)
            sep_cells = _split_md_table_row(lines[i + 1])
            alignments: list[str] = []
            for sc in sep_cells:
                sc_s = sc.strip()
                if sc_s.startswith(":") and sc_s.endswith(":"):
                    alignments.append("center")
                elif sc_s.endswith(":"):
                    alignments.append("right")
                else:
                    alignments.append("left")
            i += 2
            rows: list[list[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(_split_md_table_row(lines[i]))
                i += 1
            _add_table(body, headers, rows, alignments)
            continue

        # Cabeçalhos #, ##, ###
        m_h = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if m_h:
            lvl = len(m_h.group(1))
            htxt = m_h.group(2).strip()
            if lvl == 1 and first_h1:
                first_h1 = False
                _add_paragraph(
                    body,
                    htxt,
                    style="Title",
                    space_before=40,
                    space_after=120,
                    border_bottom="1F4E78",
                    base_size_half_pt=38,
                    base_color="1B365D",
                    base_bold=True,
                )
            elif lvl == 1:
                _add_paragraph(
                    body,
                    htxt,
                    style="Heading1",
                    space_before=240,
                    space_after=100,
                    keep_next=True,
                    border_bottom="D0DCE8",
                    base_size_half_pt=28,
                    base_color="1F4E78",
                    base_bold=True,
                )
            elif lvl == 2:
                _add_paragraph(
                    body,
                    htxt,
                    style="Heading1",
                    space_before=240,
                    space_after=100,
                    keep_next=True,
                    border_bottom="D0DCE8",
                    base_size_half_pt=26,
                    base_color="1F4E78",
                    base_bold=True,
                )
            else:
                _add_paragraph(
                    body,
                    htxt,
                    style="Heading2",
                    space_before=160,
                    space_after=70,
                    keep_next=True,
                    base_size_half_pt=23,
                    base_color="2B5B84",
                    base_bold=True,
                )
            i += 1
            continue

        # Item de lista com marcador (- ou *) — suporta sub-nível com 2+ espaços
        m_ul = re.match(r"^(\s*)[-*]\s+(.*)$", raw)
        if m_ul:
            indent_level = len(m_ul.group(1)) // 2
            bullet = "•  " if indent_level == 0 else "◦  "
            left_twips = 360 + indent_level * 300
            _add_paragraph(
                body,
                bullet + m_ul.group(2).strip(),
                space_before=0,
                space_after=70,
                left_indent=left_twips,
                hanging_indent=200,
            )
            i += 1
            continue

        # Item de lista numerada (1. ...)
        m_ol = re.match(r"^(\s*)(\d+)\.\s+(.*)$", raw)
        if m_ol:
            indent_level = len(m_ol.group(1)) // 2
            prefix = f"{m_ol.group(2)}.  "
            left_twips = 380 + indent_level * 300
            _add_paragraph(
                body,
                prefix + m_ol.group(3).strip(),
                space_before=0,
                space_after=80,
                left_indent=left_twips,
                hanging_indent=240,
            )
            i += 1
            continue

        # Parágrafo normal (agrupa linhas consecutivas de texto simples, respeitando quebras com 2 espaços)
        para_lines = [stripped]
        hard_break = raw.endswith("  ")
        i += 1
        while (
            not hard_break
            and i < n
            and lines[i].strip()
            and not lines[i].strip().startswith(("#", "```", "---", "|"))
            and not re.match(r"^\s*[-*]\s+", lines[i])
            and not re.match(r"^\s*\d+\.\s+", lines[i])
        ):
            para_lines.append(lines[i].strip())
            hard_break = lines[i].endswith("  ")
            i += 1
        _add_paragraph(
            body,
            " ".join(para_lines),
            space_before=0,
            space_after=100 if not hard_break else 40,
            align="both" if not hard_break else "left",
        )

    # Configuração da página A4 (11906 x 16838 twips) + margens 2,5 cm (1417 twips) + header/footer
    sectPr = _sub(body, "sectPr")
    _sub(sectPr, "headerReference", {"type": "default", "r:id": "rId2"})
    _sub(sectPr, "footerReference", {"type": "default", "r:id": "rId3"})
    _sub(sectPr, "pgSz", {"w": "11906", "h": "16838"})
    _sub(
        sectPr,
        "pgMar",
        {
            "top": "1417",
            "right": "1417",
            "bottom": "1417",
            "left": "1417",
            "header": "708",
            "footer": "708",
            "gutter": "0",
        },
    )

    doc_xml = ET.tostring(doc, encoding="utf-8", xml_declaration=True)
    header_xml = _build_header_xml(header_title)
    footer_xml = _build_footer_xml()

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _CONTENT_TYPES_XML.encode("utf-8"))
        zf.writestr("_rels/.rels", _ROOT_RELS_XML.encode("utf-8"))
        zf.writestr("word/_rels/document.xml.rels", _DOC_RELS_XML.encode("utf-8"))
        zf.writestr("word/styles.xml", _STYLES_XML.encode("utf-8"))
        zf.writestr("word/header1.xml", header_xml)
        zf.writestr("word/footer1.xml", footer_xml)
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def export_markdown_file_to_docx(
    source_md: Path,
    dest_docx: Path,
    *,
    header_title: str | None = None,
) -> Path:
    """Exporta um arquivo Markdown para `.docx` A4 pronto para abertura no Microsoft Word."""
    md_text = source_md.read_text(encoding="utf-8")
    ht = header_title or f"ScientiaGraph — {source_md.stem.replace('_', ' ').title()}"
    dest_docx.parent.mkdir(parents=True, exist_ok=True)
    dest_docx.write_bytes(markdown_to_docx_bytes(md_text, header_title=ht))
    return dest_docx
