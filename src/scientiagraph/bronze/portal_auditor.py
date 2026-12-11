"""Camada determinística de auditoria de acervos dos periódicos (OJS `/issue/archive` e OAI-PMH).

Permite confrontar os fascículos e volumes publicados nos portais oficiais dos periódicos
contra as planilhas/registros já ingeridos nas camadas Bronze/Silver do ScientiaGraph,
sem alterar o corpus canônico e sem depender de LLMs ou scraping frágil.
"""

from __future__ import annotations

import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from typing import Any, Callable, Optional

from scientiagraph import __version__

HttpGetTextFn = Callable[[str, float], tuple[int, str]]

USER_AGENT = f"ScientiaGraph/{__version__} (PPGCI-UFES PBL3 Corpus Auditor; +https://github.com/eduarcos-stack/scientiagraph)"


def derive_ojs_archive_url(url_portal: str | None) -> str | None:
    """Deriva a URL padrão de arquivo de edições OJS (`/issue/archive`) a partir de `url_portal`."""
    if not url_portal or not str(url_portal).strip():
        return None
    base = str(url_portal).strip().rstrip("/")
    if "/issue/archive" in base:
        return base
    if base.endswith("/oai"):
        base = base[:-4]
    return f"{base}/issue/archive"


def derive_ojs_current_url(url_portal: str | None) -> str | None:
    """Deriva a URL da edição atual OJS (`/issue/current`)."""
    if not url_portal or not str(url_portal).strip():
        return None
    base = str(url_portal).strip().rstrip("/")
    if base.endswith("/oai"):
        base = base[:-4]
    return f"{base}/issue/current"


def derive_oai_identify_url(endpoint_oai: str | None) -> str | None:
    """Deriva a URL de verificação `verb=Identify` do protocolo OAI-PMH."""
    if not endpoint_oai or not str(endpoint_oai).strip():
        return None
    base = str(endpoint_oai).strip().rstrip("/")
    if "verb=" in base:
        return base
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}verb=Identify"


def _default_http_get_text(url: str, timeout: float = 12.0) -> tuple[int, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            charset = resp.headers.get_content_charset() or "utf-8"
            return int(resp.status), raw.decode(charset, errors="replace")
    except ssl.SSLCertVerificationError:
        # Alguns portais OJS universitários brasileiros apresentam cadeia intermediária incompleta
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read()
            charset = resp.headers.get_content_charset() or "utf-8"
            return int(resp.status), raw.decode(charset, errors="replace")


class _OjsArchiveParser(HTMLParser):
    """Extrai âncoras de fascículos (`/issue/view/...`) e links de paginação do HTML do OJS 2/3."""

    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url
        self._in_a = False
        self._curr_href: str | None = None
        self._curr_text: list[str] = []
        self._in_issue_context = False
        self._last_issue_url: str | None = None
        self.issues_raw: list[tuple[str, str]] = []
        self.next_pages: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            attr_map = dict(attrs)
            href = (attr_map.get("href") or "").strip()
            if href:
                self._in_a = True
                self._curr_href = urllib.parse.urljoin(self.base_url, href)
                self._curr_text = []

    def handle_data(self, data: str) -> None:
        txt = re.sub(r"\s+", " ", data).strip()
        if not txt:
            return
        if self._in_a:
            self._curr_text.append(txt)
        elif self._last_issue_url and re.search(r"\b(19|20)\d{2}\b", txt):
            # Captura linha `v. 30 n. 4 (2025)` imediatamente após o link do título em OJS 3 (div.series)
            for idx in range(len(self.issues_raw) - 1, -1, -1):
                if self.issues_raw[idx][0] == self._last_issue_url:
                    prev_lbl = self.issues_raw[idx][1]
                    if txt not in prev_lbl and len(prev_lbl) < 160:
                        self.issues_raw[idx] = (self._last_issue_url, f"{prev_lbl} — {txt}".strip(" —"))
                    break
            self._last_issue_url = None

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._in_a:
            href = self._curr_href or ""
            label = " ".join(self._curr_text).strip()
            self._in_a = False
            self._curr_href = None
            self._curr_text = []

            if "/issue/view/" in href:
                clean_href = href.split("#")[0].rstrip("/")
                self.issues_raw.append((clean_href, label))
                self._last_issue_url = clean_href
            elif re.search(r"/issue/archive/\d+", href) or "issuesPage=" in href:
                clean_next = href.split("#")[0]
                if clean_next not in self.next_pages:
                    self.next_pages.append(clean_next)


def _parse_vol_num_year(text: str) -> tuple[str | None, str | None, int | None]:
    """Extrai (volume, numero, ano) de rótulos OJS como `v. 30 n. 4 (2025)` ou `Vol. 28, No 2 (2023)`."""
    if not text:
        return None, None, None
    s = text.strip()
    m_yr = re.search(r"\b(19\d{2}|20\d{2})\b", s)
    ano = int(m_yr.group(1)) if m_yr else None

    m_vol = re.search(r"\bv(?:ol)?\.?\s*(\d+)\b", s, flags=re.IGNORECASE)
    vol = m_vol.group(1) if m_vol else None

    m_num = re.search(r"\bn(?:[oº°]|um)?\.?\s*([0-9]+(?:[-–][0-9]+)?|esp\w*)\b", s, flags=re.IGNORECASE)
    num = m_num.group(1).lower() if m_num else None
    return vol, num, ano


def _normalize_url_key(url: str | None) -> str:
    if not url:
        return ""
    u = str(url).strip().lower().rstrip("/")
    u = re.sub(r"^https?://", "", u)
    u = u.replace("/issue/view/", "/issue/view/")
    return u


def fetch_ojs_archive_issues(
    archive_url: str,
    *,
    max_pages: int = 10,
    timeout: float = 12.0,
    http_get_text: Optional[HttpGetTextFn] = None,
) -> dict[str, Any]:
    """Consulta ao vivo as páginas de `/issue/archive` de um periódico OJS e extrai todos os fascículos listados."""
    fetcher = http_get_text or _default_http_get_text
    visited: set[str] = set()
    queue: list[str] = [archive_url]
    merged_issues: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    pages_fetched = 0

    while queue and pages_fetched < max(1, int(max_pages)):
        url = queue.pop(0)
        if url in visited:
            continue
        visited.add(url)
        try:
            status, html = fetcher(url, timeout)
            pages_fetched += 1
            if status >= 400:
                errors.append(f"{url}: HTTP {status}")
                continue
        except urllib.error.HTTPError as exc:
            errors.append(f"{url}: HTTP {exc.code} ({exc.reason})")
            continue
        except Exception as exc:
            errors.append(f"{url}: {exc}")
            continue

        parser = _OjsArchiveParser(url)
        parser.feed(html)

        for issue_url, label in parser.issues_raw:
            vol, num, ano = _parse_vol_num_year(label)
            existing = merged_issues.get(issue_url)
            if existing is None or (len(label) > len(existing["rotulo_portal"]) and (ano is not None or existing["ano"] is None)):
                merged_issues[issue_url] = {
                    "url_edicao_portal": issue_url,
                    "rotulo_portal": label or issue_url.rsplit("/", 1)[-1],
                    "volume": vol,
                    "numero": num,
                    "ano": ano,
                }

        for nxt in parser.next_pages:
            if nxt not in visited and nxt not in queue:
                queue.append(nxt)

    issues_list = sorted(
        merged_issues.values(),
        key=lambda x: (-(x["ano"] or 0), x["rotulo_portal"]),
    )
    return {
        "archive_url": archive_url,
        "pages_fetched": pages_fetched,
        "total_issues_found": len(issues_list),
        "issues": issues_list,
        "errors": errors,
    }


def fetch_oai_pmh_audit_sample(
    endpoint_oai: str,
    *,
    from_year: int = 2015,
    until_year: int = 2025,
    timeout: float = 15.0,
    http_get_text: Optional[HttpGetTextFn] = None,
) -> dict[str, Any]:
    """Consulta `Identify` e `ListIdentifiers` no endpoint OAI-PMH para auditoria de cobertura do periódico."""
    fetcher = http_get_text or _default_http_get_text
    base = endpoint_oai.strip().rstrip("/")
    sep = "&" if "?" in base else "?"

    result: dict[str, Any] = {
        "endpoint_oai": base,
        "identify_ok": False,
        "repository_name": None,
        "earliest_datestamp": None,
        "sample_identifiers_count": 0,
        "complete_list_size": None,
        "has_resumption_token": False,
        "errors": [],
    }

    # 1. Identify
    try:
        st_id, xml_id = fetcher(f"{base}{sep}verb=Identify", timeout)
        if st_id < 400:
            root = ET.fromstring(xml_id)
            for el in root.iter():
                tag = el.tag.rsplit("}", 1)[-1]
                if tag == "repositoryName" and el.text:
                    result["repository_name"] = el.text.strip()
                    result["identify_ok"] = True
                elif tag == "earliestDatestamp" and el.text:
                    result["earliest_datestamp"] = el.text.strip()
        else:
            result["errors"].append(f"Identify HTTP {st_id}")
    except Exception as exc:
        result["errors"].append(f"Identify: {exc}")

    # 2. ListIdentifiers no recorte temporal
    list_url = f"{base}{sep}verb=ListIdentifiers&metadataPrefix=oai_dc&from={from_year}-01-01&until={until_year}-12-31"
    try:
        st_ls, xml_ls = fetcher(list_url, timeout)
        if st_ls < 400:
            root = ET.fromstring(xml_ls)
            headers = 0
            for el in root.iter():
                tag = el.tag.rsplit("}", 1)[-1]
                if tag == "header" and el.attrib.get("status") != "deleted":
                    headers += 1
                elif tag == "resumptionToken":
                    if (el.text or "").strip():
                        result["has_resumption_token"] = True
                    cls = el.attrib.get("completeListSize")
                    if cls and cls.isdigit():
                        result["complete_list_size"] = int(cls)
                elif tag == "error":
                    result["errors"].append(f"OAI error ({el.attrib.get('code', '')}): {(el.text or '').strip()}")
            result["sample_identifiers_count"] = headers
        else:
            result["errors"].append(f"ListIdentifiers HTTP {st_ls}")
    except Exception as exc:
        result["errors"].append(f"ListIdentifiers: {exc}")

    return result


def compare_portal_issues_with_db(
    conn: Any,
    per_id: str,
    portal_issues: list[dict[str, Any]],
    *,
    min_year: int = 2015,
    max_year: int = 2025,
) -> dict[str, Any]:
    """Confronta os fascículos obtidos ao vivo do portal OJS contra `fasciculo` e `artigo` no banco."""
    db_rows = conn.execute(
        """
        SELECT f.fas_id, f.rotulo_original, f.ano, f.volume, f.numero, f.url_edicao,
               COUNT(a.art_id) AS n_artigos_banco
        FROM fasciculo f
        LEFT JOIN artigo a ON a.fas_id = f.fas_id
        WHERE f.per_id = ?
        GROUP BY f.fas_id, f.rotulo_original, f.ano, f.volume, f.numero, f.url_edicao
        ORDER BY f.ano DESC, f.rotulo_original
        """,
        (per_id,),
    ).fetchall()

    db_by_url: dict[str, dict[str, Any]] = {}
    db_by_vny: dict[tuple[int | None, str | None, str | None], dict[str, Any]] = {}
    db_items: list[dict[str, Any]] = []

    for r in db_rows:
        item = dict(r)
        db_items.append(item)
        uk = _normalize_url_key(item.get("url_edicao"))
        if uk:
            db_by_url[uk] = item
        vol = str(item["volume"]).strip() if item.get("volume") is not None else None
        num = str(item["numero"]).strip().lower() if item.get("numero") is not None else None
        ano = int(item["ano"]) if item.get("ano") is not None else None
        if vol is None or num is None:
            pv, pn, py = _parse_vol_num_year(item.get("rotulo_original") or "")
            vol = vol or pv
            num = num or pn
            ano = ano or py
        if ano is not None and vol is not None:
            db_by_vny[(ano, vol, num)] = item

    matched_fas_ids: set[str] = set()
    comparison_rows: list[dict[str, Any]] = []

    for pi in portal_issues:
        ano_p = pi.get("ano")
        if ano_p is not None and not (min_year <= int(ano_p) <= max_year):
            continue
        uk = _normalize_url_key(pi.get("url_edicao_portal"))
        matched = db_by_url.get(uk) if uk else None
        if matched is None and ano_p is not None and pi.get("volume") is not None:
            matched = db_by_vny.get((int(ano_p), str(pi["volume"]), pi.get("numero")))

        if matched is not None:
            matched_fas_ids.add(matched["fas_id"])
            comparison_rows.append(
                {
                    "status_confronto": "presente_em_ambos",
                    "ano": ano_p or matched["ano"],
                    "rotulo_portal": pi["rotulo_portal"],
                    "rotulo_banco": matched["rotulo_original"],
                    "n_artigos_banco": int(matched["n_artigos_banco"]),
                    "url_edicao": pi["url_edicao_portal"],
                }
            )
        else:
            comparison_rows.append(
                {
                    "status_confronto": "somente_no_portal",
                    "ano": ano_p,
                    "rotulo_portal": pi["rotulo_portal"],
                    "rotulo_banco": None,
                    "n_artigos_banco": 0,
                    "url_edicao": pi["url_edicao_portal"],
                }
            )

    for item in db_items:
        if item["fas_id"] in matched_fas_ids:
            continue
        ano_d = item.get("ano")
        if ano_d is not None and not (min_year <= int(ano_d) <= max_year):
            continue
        comparison_rows.append(
            {
                "status_confronto": "somente_no_banco",
                "ano": ano_d,
                "rotulo_portal": None,
                "rotulo_banco": item["rotulo_original"],
                "n_artigos_banco": int(item["n_artigos_banco"]),
                "url_edicao": item.get("url_edicao"),
            }
        )

    comparison_rows.sort(key=lambda r: (-(r["ano"] or 0), r["status_confronto"], str(r["rotulo_portal"] or r["rotulo_banco"] or "")))

    # Resumo anual (2015–2025)
    by_year: dict[int, dict[str, int]] = {
        yr: {"ano": yr, "fasciculos_portal": 0, "fasciculos_banco": 0, "somente_no_portal": 0, "artigos_banco": 0}
        for yr in range(min_year, max_year + 1)
    }
    for row in comparison_rows:
        yr = row.get("ano")
        if yr in by_year:
            st = row["status_confronto"]
            if st in ("presente_em_ambos", "somente_no_portal"):
                by_year[yr]["fasciculos_portal"] += 1
            if st in ("presente_em_ambos", "somente_no_banco"):
                by_year[yr]["fasciculos_banco"] += 1
                by_year[yr]["artigos_banco"] += int(row["n_artigos_banco"])
            if st == "somente_no_portal":
                by_year[yr]["somente_no_portal"] += 1

    counts = {
        "presente_em_ambos": sum(1 for r in comparison_rows if r["status_confronto"] == "presente_em_ambos"),
        "somente_no_portal": sum(1 for r in comparison_rows if r["status_confronto"] == "somente_no_portal"),
        "somente_no_banco": sum(1 for r in comparison_rows if r["status_confronto"] == "somente_no_banco"),
    }
    return {
        "per_id": per_id,
        "recorte_anos": f"{min_year}-{max_year}",
        "counts": counts,
        "rows": comparison_rows,
        "by_year": [by_year[yr] for yr in range(max_year, min_year - 1, -1)],
    }
