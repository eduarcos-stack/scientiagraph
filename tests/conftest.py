"""Fixtures compartilhadas para a suíte de testes do ScientiaGraph (Sprint 1)."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import openpyxl
import pytest

from scientiagraph.config import AppConfig, load_config


@pytest.fixture(scope="session")
def app_config() -> AppConfig:
    return load_config()


def build_sample_workbook(
    dest: Path,
    *,
    header_style: str = "standard",
    artigos_rows: list[list] | None = None,
    autorias_rows: list[list] | None = None,
    kw_rows: list[list] | None = None,
    edicoes_rows: list[list] | None = None,
    extra_artigo_cols: list[str] | None = None,
) -> Path:
    """Cria uma planilha XLSX realista no padrão PBL 3 (standard ou atoz)."""
    wb = openpyxl.Workbook()

    ws_readme = wb.active
    ws_readme.title = "Leia-me"
    ws_readme.append(["Campo", "Descrição"])
    ws_readme.append(["Periódico", "Encontros Bibli"])

    ws_art = wb.create_sheet("Artigos")
    if header_style == "atoz":
        hdr_art = [
            "ID", "Título", "Autores", "Nº de autores",
            "Palavras-chave em português", "Palavras-chave em outros idiomas",
            "DOI", "Data de publicação", "Seção", "Edição", "Título da edição",
            "URL da edição", "Ano", "Volume", "Número", "Páginas", "Idioma",
            "Título em inglês", "URL do artigo", "Identificador OAI", "Fontes",
            "Data da coleta", "Fonte do DOI",
        ]
    else:
        hdr_art = [
            "ID", "Título", "Autores", "Nº de autores",
            "Palavras-chave (pt)", "Palavras-chave (outros idiomas)",
            "DOI", "Data de publicação", "Seção", "Edição", "Título da edição",
            "URL da edição", "Ano", "Volume", "Número", "Páginas", "Idioma",
            "Título (inglês)", "URL do artigo", "Identificador OAI", "Fontes",
            "Data da coleta", "Fonte do DOI",
        ]
    if extra_artigo_cols:
        hdr_art.extend(extra_artigo_cols)
    ws_art.append(hdr_art)

    if artigos_rows is None:
        artigos_rows = [
            [
                "EB-1001", "Redes de coautoria na Ciência da Informação brasileira",
                "Maria Silva; João Souza", 2,
                "Redes sociais; Coautoria", "Social networks [en-US]",
                "https://doi.org/10.5007/1518-2924.2018v23n51p1", "2018-01-15",
                "Artigos", "v. 23 n. 51 (2018)", None,
                "https://periodicos.ufsc.br/index.php/eb/issue/view/100", 2018, "23", "51", "1-20",
                "por", "Coauthorship networks in Brazilian Information Science",
                "https://periodicos.ufsc.br/index.php/eb/article/view/1001",
                "oai:periodicos.ufsc.br:article/1001", "oai_dc; oai_marcxml", "2026-10-23", "oai_dc",
            ]
        ]
    for r in artigos_rows:
        ws_art.append(r)

    ws_aut = wb.create_sheet("Autorias")
    if header_style == "atoz":
        hdr_aut = [
            "ID da autoria", "ID do artigo", "Ordem", "Nome publicado", "Nome no OAI",
            "Afiliação original", "Nº de afiliações", "Fonte da afiliação",
            "ORCID", "Fonte do ORCID", "Data da coleta",
        ]
    else:
        hdr_aut = [
            "ID da autoria", "ID do artigo", "Ordem", "Nome publicado",
            "Nome no OAI (Sobrenome, Nome)", "Afiliação (como na fonte)",
            "Nº de afiliações", "Fonte da afiliação", "ORCID", "Fonte do ORCID",
            "Data da coleta",
        ]
    ws_aut.append(hdr_aut)

    if autorias_rows is None:
        autorias_rows = [
            [
                "EB-1001-A1", "EB-1001", 1, "Maria Silva", "Silva, Maria",
                "Universidade Federal do Espírito Santo", 1, "oai_marcxml",
                "0000-0002-1825-0097", "pagina_artigo", "2026-10-23",
            ],
            [
                "EB-1001-A2", "EB-1001", 2, "João Souza", "Souza, João",
                None, 0, "ausente nas fontes estruturadas",
                None, None, "2026-10-23",
            ],
        ]
    for r in autorias_rows:
        ws_aut.append(r)

    ws_kw = wb.create_sheet("Palavras-chave")
    hdr_kw = (
        ["ID do artigo", "Ordem", "Termo original", "Idioma declarado", "Fonte", "Data da coleta"]
        if header_style == "atoz"
        else ["ID do artigo", "Ordem", "Termo (como na fonte)", "Idioma declarado", "Fonte", "Data da coleta"]
    )
    ws_kw.append(hdr_kw)
    if kw_rows is None:
        kw_rows = [
            ["EB-1001", 1, "Redes sociais", "pt-BR", "oai_dc", "2026-10-23"],
            ["EB-1001", 2, "Coautoria", "pt-BR", "oai_dc", "2026-10-23"],
        ]
    for r in kw_rows:
        ws_kw.append(r)

    ws_ed = wb.create_sheet("Edições")
    hdr_ed = (
        ["Edição", "URL da edição", "Quantidade de artigos científicos selecionados"]
        if header_style == "atoz"
        else ["Edição", "URL da edição", "Artigos no recorte"]
    )
    ws_ed.append(hdr_ed)
    if edicoes_rows is None:
        edicoes_rows = [
            ["v. 23 n. 51 (2018)", "https://periodicos.ufsc.br/index.php/eb/issue/view/100", 1]
        ]
    for r in edicoes_rows:
        ws_ed.append(r)

    ws_qual = wb.create_sheet("Qualidade")
    ws_qual.append(["Indicador", "Valor", "Denominador", "Cobertura"])
    ws_qual.append(["Artigos", len(artigos_rows), None, None])

    wb.save(dest)
    return dest


@pytest.fixture
def sample_input_folder(tmp_path: Path) -> Path:
    """Pasta com XLSX solto (EB), XLSX estilo AtoZ, consolidado CSV, JSON e ZIP com cópia idêntica."""
    folder = tmp_path / "entrada_corpus"
    folder.mkdir()

    eb_xlsx = build_sample_workbook(folder / "PBL3_eb_2015-2025_parcial.xlsx", header_style="standard")
    build_sample_workbook(
        folder / "PBL3_atoz_2015-2025_parcial.xlsx",
        header_style="atoz",
        artigos_rows=[
            [
                "ATOZ-2001", "Práticas informacionais e ciência aberta",
                "Ana Costa", 1, "Ciência aberta", "Open science [en-US]",
                "10.5380/atoz.v9i1.2001", "2020-06-10",
                "Artigos", "jan./jun. v. 9 n. 1 (2020)", None,
                "https://revistas.ufpr.br/atoz/issue/view/200", 2020, "9", "1", "10-25",
                "por", "Information practices and open science",
                "https://revistas.ufpr.br/atoz/article/view/2001",
                "oai:ojs.revistas.ufpr.br:article/2001", "oai_dc; pagina_artigo", "2026-10-23", None,
            ]
        ],
        autorias_rows=[
            [
                "ATOZ-2001-A1", "ATOZ-2001", 1, "Ana Costa", "Costa, Ana",
                "Universidade Federal do Paraná; Universidade Federal de Santa Catarina", 2,
                "página do artigo", "https://orcid.org/0000-0001-5109-3700", "página do artigo", "2026-10-23",
            ]
        ],
        kw_rows=[["ATOZ-2001", 1, "Ciência aberta", "pt-BR", "oai_dc", "2026-10-23"]],
        edicoes_rows=[["jan./jun. v. 9 n. 1 (2020)", "https://revistas.ufpr.br/atoz/issue/view/200", 1]],
    )

    (folder / "PBL3_consolidado_2015-2025.csv").write_text("Sigla,Artigos\neb,1\natoz,1\n", encoding="utf-8")

    # ZIP contendo a MESMA planilha EB (deve ser marcada duplicata por SHA-256), um controle e um entrada/*.xlsx
    zip_path = folder / "PBL3_eb_2015-2025_pacote_parcial.zip"
    pre_audit = tmp_path / "pre_eb.xlsx"
    build_sample_workbook(pre_audit, header_style="standard")
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.write(eb_xlsx, arcname="PBL3_eb_2015-2025_parcial.xlsx")
        zf.write(pre_audit, arcname="entrada/Encontros Bibli(1).xlsx")
        zf.writestr("controles/decisoes.csv", "ID,Campo\nEB-1001,Afiliação\n")
        zf.writestr("config.json", json.dumps({"sigla": "eb", "issn": "1518-2924"}))

    return folder
