"""Parser determinístico com mapeamento configurável de colunas (XLSX/CSV) preservando proveniência."""

from __future__ import annotations

import html
import io
import re
import zipfile
from pathlib import Path
from typing import Any, Optional

import openpyxl

from scientiagraph.config import AppConfig, normalize_token
from scientiagraph.contracts import (
    DiscoveredFile,
    ParsedArticle,
    ParsedAuthorship,
    ParsedIssue,
    ParsedJournalDataset,
    ParsedKeyword,
)


ORCID_PATTERN = re.compile(r"(\d{4}-\d{4}-\d{4}-\d{3}[\dX])", re.IGNORECASE)
DOI_PREFIX_PATTERN = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)
DOI_VALID_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$")
YEAR_4D_PATTERN = re.compile(r"\b(19\d{2}|20\d{2})\b")
COMPOUND_KW_PATTERN = re.compile(r"(?:\.\s+\S|;\s*\S)")


def clean_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip()
    return s if s != "" else None


def parse_int_safe(value: Any) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value != value:  # NaN
            return None
        return int(round(value))
    s = str(value).strip()
    if not s:
        return None
    try:
        return int(float(s))
    except ValueError:
        m = YEAR_4D_PATTERN.search(s)
        return int(m.group(1)) if m else None


def validate_orcid_iso7064(orcid_bare: str) -> bool:
    """Valida dígito verificador ORCID segundo a norma ISO 7064 (MOD 11-2)."""
    digits = orcid_bare.replace("-", "").upper()
    if len(digits) != 16 or not digits[:15].isdigit() or digits[15] not in "0123456789X":
        return False
    total = 0
    for ch in digits[:15]:
        total = (total + int(ch)) * 2
    remainder = total % 11
    result = (12 - remainder) % 11
    expected = "X" if result == 10 else str(result)
    return digits[15] == expected


def normalize_orcid(raw: Optional[str]) -> tuple[Optional[str], Optional[bool]]:
    if not raw:
        return None, None
    m = ORCID_PATTERN.search(raw.strip())
    if not m:
        return None, False
    bare = m.group(1).upper()
    return bare, validate_orcid_iso7064(bare)


def normalize_doi(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    s = DOI_PREFIX_PATTERN.sub("", raw.strip()).strip().lower()
    return s if s else None


def is_valid_doi_syntax(doi_norm: Optional[str]) -> bool:
    if not doi_norm:
        return False
    return bool(DOI_VALID_PATTERN.match(doi_norm))


def normalize_language(raw: Optional[str], lang_map: dict[str, str]) -> Optional[str]:
    if not raw:
        return None
    parts = [p.strip() for p in re.split(r"[;,/]+", raw) if p.strip()]
    mapped: list[str] = []
    for p in parts:
        key = normalize_token(p)
        code = lang_map.get(key, key)
        if code and code not in mapped:
            mapped.append(code)
    return "; ".join(mapped) if mapped else None


def normalize_title(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    t = html.unescape(raw)
    t = normalize_token(t)
    t = re.sub(r"[^\w\s]", " ", t)
    return " ".join(t.split()) or None


def normalize_person_name(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    t = html.unescape(raw)
    t = normalize_token(t)
    t = re.sub(r"[^\w\s]", " ", t)
    return " ".join(t.split()) or None


def is_compound_keyword(term: Optional[str]) -> bool:
    """Sinaliza termos que provavelmente contêm múltiplas palavras-chave na mesma célula."""
    if not term:
        return False
    s = term.strip()
    if ";" in s:
        return True
    # Ponto seguido de espaço e texto (ignora siglas curtas tipo 'v. 2' ou 'n. 1')
    segments = [seg.strip() for seg in s.split(".") if seg.strip()]
    if len(segments) >= 2 and sum(1 for seg in segments if len(seg) >= 4) >= 2:
        return True
    return False


def _read_file_bytes(df: DiscoveredFile) -> bytes:
    if df.caminho_no_zip:
        with zipfile.ZipFile(df.caminho_absoluto, "r") as zf:
            return zf.read(df.caminho_no_zip)
    return Path(df.caminho_absoluto).read_bytes()


def _serialize_payload(headers: list[str], row: tuple) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for i, val in enumerate(row):
        key = headers[i] if i < len(headers) else f"col_{i+1}"
        if val is None or isinstance(val, (str, int, float, bool)):
            out[key] = val
        else:
            out[key] = str(val)
    return out


def parse_principal_workbook(
    df: DiscoveredFile,
    config: AppConfig,
) -> ParsedJournalDataset:
    """Lê uma planilha XLSX principal usando os mapeamentos configuráveis do YAML."""
    sentinels = config.validation_rules.sentinel_set()
    lang_map = {normalize_token(k): v for k, v in config.validation_rules.language_map.items()}
    warnings: list[str] = []

    sigla = df.periodico_inferido
    raw_bytes = _read_file_bytes(df)
    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)

    artigos: list[ParsedArticle] = []
    autorias: list[ParsedAuthorship] = []
    palavras_chave: list[ParsedKeyword] = []
    edicoes: list[ParsedIssue] = []

    for ws in wb.worksheets:
        role = config.mappings.resolve_sheet_role(ws.title)
        if role not in ("artigos", "autorias", "palavras_chave", "edicoes"):
            continue

        rows_iter = ws.iter_rows(values_only=True)
        try:
            header_row = next(rows_iter)
        except StopIteration:
            continue

        headers = [
            str(v).strip() if v is not None and str(v).strip() != "" else f"col_{i+1}"
            for i, v in enumerate(header_row)
        ]
        sheet_cfg = config.mappings.sheets[role]
        col_index_to_canon: dict[int, str] = {}
        extra_indices: list[tuple[int, str]] = []
        for idx, h in enumerate(headers):
            canon = sheet_cfg.resolve_column(h)
            if canon:
                col_index_to_canon[idx] = canon
            else:
                extra_indices.append((idx, h))

        for line_idx, row in enumerate(rows_iter, start=2):
            if all(v is None or str(v).strip() == "" for v in row):
                continue

            mapped: dict[str, Any] = {}
            for idx, canon in col_index_to_canon.items():
                mapped[canon] = row[idx] if idx < len(row) else None

            extras: dict[str, Any] = {}
            for idx, h in extra_indices:
                val = row[idx] if idx < len(row) else None
                if val is not None and str(val).strip() != "":
                    extras[h] = val if isinstance(val, (str, int, float, bool)) else str(val)

            payload = _serialize_payload(headers, row)

            if role == "artigos":
                id_ed = clean_str(mapped.get("id_editorial"))
                if not id_ed:
                    warnings.append(f"{df.nome_arquivo}[{ws.title}] linha {line_idx}: artigo sem ID editorial.")
                    id_ed = f"SEM-ID-L{line_idx}"
                if not sigla:
                    sigla = config.journals.infer_sigla(id_ed.split("-")[0])

                # Colunas extras conhecidas que foram mapeadas no YAML (ex: versoes_traduzidas)
                for extra_k in ("versoes_traduzidas", "dois_versoes_traduzidas", "doi_nao_registrado"):
                    if mapped.get(extra_k) is not None and str(mapped.get(extra_k)).strip() != "":
                        extras[extra_k] = str(mapped[extra_k]).strip()

                titulo_orig = clean_str(mapped.get("titulo"))
                doi_orig = clean_str(mapped.get("doi"))
                if doi_orig and normalize_token(doi_orig) in sentinels:
                    doi_orig = None
                idioma_orig = clean_str(mapped.get("idioma"))
                if idioma_orig and normalize_token(idioma_orig) in sentinels:
                    idioma_orig = None

                ano_orig = clean_str(mapped.get("ano"))
                ano_ext = parse_int_safe(mapped.get("ano"))

                artigos.append(
                    ParsedArticle(
                        numero_linha=line_idx,
                        id_editorial=id_ed,
                        titulo_original=titulo_orig,
                        titulo_normalizado=normalize_title(titulo_orig),
                        titulo_en=clean_str(mapped.get("titulo_en")),
                        autores_texto=clean_str(mapped.get("autores_texto")),
                        n_autores_informado=parse_int_safe(mapped.get("n_autores")),
                        kw_pt=clean_str(mapped.get("kw_pt")),
                        kw_outros=clean_str(mapped.get("kw_outros")),
                        doi_original=doi_orig,
                        doi_normalizado=normalize_doi(doi_orig),
                        doi_fonte=clean_str(mapped.get("fonte_doi")),
                        data_publicacao=clean_str(mapped.get("data_publicacao")),
                        secao_original=clean_str(mapped.get("secao")),
                        edicao_original=clean_str(mapped.get("edicao")),
                        titulo_edicao=clean_str(mapped.get("titulo_edicao")),
                        url_edicao=clean_str(mapped.get("url_edicao")),
                        ano_original=ano_orig,
                        ano_extraido=ano_ext,
                        volume=clean_str(mapped.get("volume")),
                        numero=clean_str(mapped.get("numero")),
                        paginas=clean_str(mapped.get("paginas")),
                        idioma_original=idioma_orig,
                        idioma_iso639_1=normalize_language(idioma_orig, lang_map),
                        url_artigo=clean_str(mapped.get("url_artigo")),
                        id_oai=clean_str(mapped.get("id_oai")),
                        fontes=clean_str(mapped.get("fontes")),
                        data_coleta=clean_str(mapped.get("data_coleta")),
                        extras=extras,
                        raw_payload=payload,
                    )
                )

            elif role == "autorias":
                id_aut = clean_str(mapped.get("id_autoria")) or f"SEM-AUT-L{line_idx}"
                id_art = clean_str(mapped.get("id_artigo")) or ""
                nome_pub = clean_str(mapped.get("nome_publicado"))
                nome_oai = clean_str(mapped.get("nome_oai"))

                afil_orig = clean_str(mapped.get("afiliacao_original"))
                fonte_afil = clean_str(mapped.get("fonte_afiliacao"))
                afil_ausente = (
                    afil_orig is None
                    or normalize_token(afil_orig) in sentinels
                )
                if afil_ausente:
                    afil_orig = None

                orcid_orig = clean_str(mapped.get("orcid"))
                if orcid_orig and normalize_token(orcid_orig) in sentinels:
                    orcid_orig = None
                orcid_norm, orcid_ok = normalize_orcid(orcid_orig)

                autorias.append(
                    ParsedAuthorship(
                        numero_linha=line_idx,
                        id_autoria=id_aut,
                        id_artigo=id_art,
                        ordem=parse_int_safe(mapped.get("ordem")),
                        nome_publicado=nome_pub,
                        nome_oai=nome_oai,
                        nome_normalizado=normalize_person_name(nome_pub or nome_oai),
                        afiliacao_original=afil_orig,
                        afiliacao_ausente=afil_ausente,
                        n_afiliacoes_informado=parse_int_safe(mapped.get("n_afiliacoes")),
                        fonte_afiliacao=fonte_afil,
                        orcid_original=orcid_orig,
                        orcid_normalizado=orcid_norm,
                        orcid_valido_iso7064=orcid_ok,
                        fonte_orcid=clean_str(mapped.get("fonte_orcid")),
                        data_coleta=clean_str(mapped.get("data_coleta")),
                        raw_payload=payload,
                    )
                )

            elif role == "palavras_chave":
                id_art = clean_str(mapped.get("id_artigo")) or ""
                termo = clean_str(mapped.get("termo_original"))
                if not termo:
                    continue
                idioma_decl = clean_str(mapped.get("idioma_declarado"))
                if idioma_decl and normalize_token(idioma_decl) in sentinels:
                    idioma_decl = None
                palavras_chave.append(
                    ParsedKeyword(
                        numero_linha=line_idx,
                        id_artigo=id_art,
                        ordem=parse_int_safe(mapped.get("ordem")),
                        termo_original=termo,
                        termo_normalizado=normalize_token(html.unescape(termo)),
                        idioma_declarado=idioma_decl,
                        idioma_iso639_1=normalize_language(idioma_decl, lang_map),
                        flag_termo_composto=is_compound_keyword(termo),
                        fonte=clean_str(mapped.get("fonte")),
                        data_coleta=clean_str(mapped.get("data_coleta")),
                        raw_payload=payload,
                    )
                )

            elif role == "edicoes":
                ed_label = clean_str(mapped.get("edicao"))
                if not ed_label:
                    continue
                edicoes.append(
                    ParsedIssue(
                        numero_linha=line_idx,
                        edicao=ed_label,
                        url_edicao=clean_str(mapped.get("url_edicao")),
                        n_artigos_informado=parse_int_safe(mapped.get("n_artigos")),
                        titulo_edicao=clean_str(mapped.get("titulo_edicao")),
                        observacao=clean_str(mapped.get("observacao")),
                        raw_payload=payload,
                    )
                )

    wb.close()

    if not sigla:
        warnings.append(f"Não foi possível inferir a sigla do periódico para {df.nome_arquivo}.")
        sigla = "desconhecido"

    return ParsedJournalDataset(
        per_sigla=sigla,
        arquivo_id=df.arquivo_id,
        nome_arquivo=df.nome_arquivo,
        artigos=artigos,
        autorias=autorias,
        palavras_chave=palavras_chave,
        edicoes=edicoes,
        parse_warnings=warnings,
    )
