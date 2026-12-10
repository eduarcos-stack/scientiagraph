"""Conectores de reconciliação e enriquecimento externo com cache SHA-256 local.

Fontes públicas suportadas (gratuitas, sem credencial obrigatória):
- ROR API v2 (`https://api.ror.org/v2/organizations`): reconciliação institucional (ROR ID, sigla, país).
- ORCID Public API v3 (`https://pub.orcid.org/v3.0/<orcid>/person`): titularidade oficial de ORCID (incl. VAL-008).
- Crossref API (`https://api.crossref.org/works`): DOI, data, título e idioma.
- OpenAlex API (`https://api.openalex.org/works`): idioma, autores com ORCID e instituições com ROR.

Princípios (§3):
- Nenhuma consulta externa altera diretamente o corpus canônico.
- Todo resultado é cacheado em `cache_reconciliacao_externa` (hash SHA-256) e exige aprovação humana
  explícita (`apply_*`), gravando log reversível em `decisao_curadoria` + JSON reproduzível.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional

from rapidfuzz import fuzz

from scientiagraph import __version__
from scientiagraph.db.connection import utc_now_iso
from scientiagraph.silver.batch_studio import record_batch_operation_log
from scientiagraph.silver.curation import record_curation_decision

HttpGetFn = Callable[[str, dict[str, str], float], dict[str, Any]]

USER_AGENT = f"ScientiaGraph/{__version__} (PPGCI-UFES PBL3; mailto:scientiagraph@ufes.local)"


def ensure_external_cache_table(conn: sqlite3.Connection) -> None:
    """Garante a existência da tabela de cache externo em bancos novos ou pré-existentes."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS cache_reconciliacao_externa (
            cache_hash      TEXT PRIMARY KEY,
            provedor        TEXT NOT NULL CHECK (provedor IN ('ror', 'orcid', 'crossref', 'openalex', 'wikidata')),
            consulta_chave  TEXT NOT NULL,
            url_requisicao  TEXT NOT NULL,
            status_http     INTEGER NOT NULL DEFAULT 200,
            resposta_json   TEXT NOT NULL,
            consultado_em   TEXT NOT NULL
        )
        """
    )
    conn.commit()


def _default_http_get(url: str, headers: dict[str, str], timeout: float = 12.0) -> dict[str, Any]:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json", **headers}
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", errors="replace")
        return json.loads(body)


def _cached_fetch(
    conn: sqlite3.Connection,
    provedor: str,
    consulta_chave: str,
    url: str,
    *,
    headers: Optional[dict[str, str]] = None,
    timeout: float = 12.0,
    http_get: Optional[HttpGetFn] = None,
) -> tuple[dict[str, Any], bool]:
    ensure_external_cache_table(conn)
    norm_key = consulta_chave.strip().lower()
    chash = hashlib.sha256(f"{provedor}::{norm_key}".encode("utf-8")).hexdigest()

    row = conn.execute(
        "SELECT resposta_json FROM cache_reconciliacao_externa WHERE cache_hash = ?",
        (chash,),
    ).fetchone()
    if row:
        return json.loads(row["resposta_json"]), True

    fetcher = http_get or _default_http_get
    try:
        payload = fetcher(url, headers or {}, timeout)
        status_code = 200
    except urllib.error.HTTPError as exc:
        status_code = int(exc.code)
        payload = {"_error": f"HTTP {exc.code}: {exc.reason}"}
    except Exception as exc:
        return {"_error": str(exc)}, False

    conn.execute(
        """
        INSERT OR REPLACE INTO cache_reconciliacao_externa (
            cache_hash, provedor, consulta_chave, url_requisicao, status_http, resposta_json, consultado_em
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (chash, provedor, norm_key, url, status_code, json.dumps(payload, ensure_ascii=False), utc_now_iso()),
    )
    conn.commit()
    return payload, False


# ---------------------------------------------------------------------------
# 1. ROR API v2 (Reconciliação Institucional)
# ---------------------------------------------------------------------------


def _extract_ror_org(org: dict[str, Any], score: float = 0.0, chosen: bool = False) -> dict[str, Any]:
    names = org.get("names") or []
    display_name = None
    acronym = None
    for nm in names:
        types = nm.get("types") or []
        if "ror_display" in types and not display_name:
            display_name = nm.get("value")
        if "acronym" in types and not acronym:
            acronym = nm.get("value")
    if not display_name and names:
        display_name = names[0].get("value")
    if not display_name:
        display_name = org.get("name")

    locs = org.get("locations") or []
    country = None
    if locs:
        geo = locs[0].get("geonames_details") or {}
        country = geo.get("country_name") or geo.get("country_code")
    if not country and isinstance(org.get("country"), dict):
        country = org["country"].get("country_name")

    return {
        "ror_id": org.get("id"),
        "nome_canonico": display_name,
        "sigla": acronym,
        "pais": country,
        "score": round(float(score), 4),
        "chosen": bool(chosen),
    }


def reconcile_institution_ror(
    conn: sqlite3.Connection,
    affiliation_query: str,
    *,
    http_get: Optional[HttpGetFn] = None,
) -> dict[str, Any]:
    """Consulta ROR API v2 (com cache SHA-256) para sugerir ROR ID, nome canônico, sigla e país."""
    q = affiliation_query.strip()
    if not q:
        return {"query": q, "cache_hit": False, "candidatos": [], "erro": "Consulta vazia"}

    url = f"https://api.ror.org/v2/organizations?affiliation={urllib.parse.quote(q)}"
    data, hit = _cached_fetch(conn, "ror", f"aff::{q}", url, http_get=http_get)
    if "_error" in data:
        return {"query": q, "cache_hit": hit, "candidatos": [], "erro": data["_error"], "url": url}

    items = data.get("items") or []
    cands = []
    for it in items[:5]:
        if "organization" in it:
            cands.append(_extract_ror_org(it["organization"], score=it.get("score", 0.0), chosen=it.get("chosen", False)))
        else:
            cands.append(_extract_ror_org(it, score=0.0, chosen=False))

    return {
        "query": q,
        "provedor": "ror_v2",
        "cache_hit": hit,
        "url": url,
        "melhor_sugestao": cands[0] if cands else None,
        "candidatos": cands,
        "erro": None,
    }


def apply_ror_enrichment_to_institution(
    conn: sqlite3.Connection,
    *,
    ins_id: str,
    ror_id: str,
    nome_canonico: str,
    sigla: Optional[str] = None,
    pais: Optional[str] = None,
    responsavel: str = "pesquisador",
    justificativa: str = "Reconciliação institucional via ROR API v2 (aprovada por humano)",
    log_dir: Path = Path("data/operacoes_lote"),
) -> dict[str, Any]:
    """Aplica metadados ROR aprovados por humano a `instituicao` com log reversível."""
    row = conn.execute(
        "SELECT ins_id, nome_canonico, sigla, pais, ror_id, variantes_json, status_curadoria FROM instituicao WHERE ins_id = ?",
        (ins_id,),
    ).fetchone()
    if not row:
        raise ValueError(f"Instituição '{ins_id}' não encontrada.")

    now = utc_now_iso()
    variantes = set(json.loads(row["variantes_json"] or "[]"))
    variantes.add(row["nome_canonico"])
    prev_state = {
        "ins_id": ins_id,
        "nome_canonico": row["nome_canonico"],
        "sigla": row["sigla"],
        "pais": row["pais"],
        "ror_id": row["ror_id"],
        "status_curadoria": row["status_curadoria"],
    }
    new_state = {
        "ins_id": ins_id,
        "nome_canonico": nome_canonico.strip(),
        "sigla": sigla.strip() if sigla and sigla.strip() else row["sigla"],
        "pais": pais.strip() if pais and pais.strip() else row["pais"],
        "ror_id": ror_id.strip(),
        "status_curadoria": "aprovado",
    }

    conn.execute(
        """
        UPDATE instituicao
        SET nome_canonico = ?, sigla = ?, pais = ?, ror_id = ?, variantes_json = ?,
            status_curadoria = 'aprovado', revisado_por = ?, revisado_em = ?, updated_at = ?
        WHERE ins_id = ?
        """,
        (
            new_state["nome_canonico"],
            new_state["sigla"],
            new_state["pais"],
            new_state["ror_id"],
            json.dumps(sorted(variantes), ensure_ascii=False),
            responsavel,
            now,
            now,
            ins_id,
        ),
    )
    conn.execute(
        """
        UPDATE ocorrencia_instituicao
        SET afiliacao_normalizada = ?, metodo_reconciliacao = 'ror_api_curado',
            origem_camada = 'normalizado', status_validacao = 'confirmado', validado_por = ?
        WHERE ins_id = ?
        """,
        (new_state["nome_canonico"], responsavel, ins_id),
    )

    dec_id = record_curation_decision(
        conn,
        entidade_tipo="instituicao_ror",
        entidade_id=ins_id,
        acao="enriquecer_instituicao_ror",
        estado_anterior=prev_state,
        estado_novo=new_state,
        justificativa=justificativa,
        evidencia_fonte=new_state["ror_id"],
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    op_log = record_batch_operation_log(
        conn,
        op_type="reconciliacao_ror",
        alvo_entidade="instituicao",
        params={"ins_id": ins_id, "ror_id": new_state["ror_id"]},
        changes=[{"before": prev_state, "after": new_state}],
        responsavel=responsavel,
        notas=justificativa,
        log_dir=log_dir,
        commit=False,
    )
    conn.commit()
    return {"decisao_id": dec_id, "op_log": op_log, "novo_estado": new_state}


# ---------------------------------------------------------------------------
# 2. ORCID Public API v3 (Titularidade oficial e resolução de VAL-008)
# ---------------------------------------------------------------------------


def lookup_orcid_public(
    conn: sqlite3.Connection,
    orcid: str,
    *,
    http_get: Optional[HttpGetFn] = None,
) -> dict[str, Any]:
    """Consulta o registro público oficial no ORCID (v3.0) com cache SHA-256."""
    clean = orcid.strip().replace("https://orcid.org/", "").replace("http://orcid.org/", "")
    url = f"https://pub.orcid.org/v3.0/{urllib.parse.quote(clean)}/person"
    data, hit = _cached_fetch(
        conn, "orcid", f"person::{clean}", url, headers={"Accept": "application/json"}, http_get=http_get
    )
    if "_error" in data:
        return {"orcid": clean, "cache_hit": hit, "erro": data["_error"], "url_publica": f"https://orcid.org/{clean}"}

    name_obj = data.get("name") or {}
    given = (name_obj.get("given-names") or {}).get("value") or ""
    family = (name_obj.get("family-name") or {}).get("value") or ""
    credit = (name_obj.get("credit-name") or {}).get("value") or ""
    full_name = f"{given} {family}".strip() or credit
    others = [
        o.get("content")
        for o in ((data.get("other-names") or {}).get("other-name") or [])
        if o.get("content")
    ]
    return {
        "orcid": clean,
        "url_publica": f"https://orcid.org/{clean}",
        "nome_oficial": full_name,
        "credit_name": credit or None,
        "outros_nomes": others,
        "cache_hit": hit,
        "erro": None,
    }


def apply_orcid_val008_resolution(
    conn: sqlite3.Connection,
    *,
    art_id: str,
    keep_oco_id: str,
    clear_oco_ids: list[str],
    responsavel: str = "pesquisador",
    justificativa: str = "Resolução de conflito VAL-008 confirmada via registro público ORCID",
    evidencia_fonte: Optional[str] = None,
    log_dir: Path = Path("data/operacoes_lote"),
) -> dict[str, Any]:
    """Resolve conflito VAL-008 mantendo o ORCID na ocorrência titular e limpando apenas
    `orcid_normalizado` nas ocorrências onde foi atribuído erroneamente (preservando `orcid_original`)."""
    prev_cleared = []
    changes_log = []
    for oid in dict.fromkeys(clear_oco_ids):
        if oid == keep_oco_id:
            continue
        row = conn.execute(
            "SELECT oco_id, nome_original, orcid_original, orcid_normalizado, orcid_valido_iso7064 FROM ocorrencia_autoria WHERE oco_id = ? AND art_id = ?",
            (oid, art_id),
        ).fetchone()
        if not row:
            continue
        prev_cleared.append(dict(row))
        conn.execute(
            """
            UPDATE ocorrencia_autoria
            SET orcid_normalizado = NULL, orcid_valido_iso7064 = NULL,
                status_validacao = 'confirmado', validado_por = ?
            WHERE oco_id = ?
            """,
            (responsavel, oid),
        )
        changes_log.append(
            {"oco_id": oid, "nome": row["nome_original"], "acao": "limpar_orcid_normalizado_conflitante", "orcid_original_preservado": row["orcid_original"]}
        )

    conn.execute(
        "UPDATE ocorrencia_autoria SET status_validacao = 'confirmado', validado_por = ? WHERE oco_id = ?",
        (responsavel, keep_oco_id),
    )
    conn.execute(
        "UPDATE achado_validacao SET status_resolucao = 'corrigido' WHERE entidade_id = ? AND regra_codigo = 'VAL-008'",
        (art_id,),
    )

    dec_id = record_curation_decision(
        conn,
        entidade_tipo="val008_orcid",
        entidade_id=art_id,
        acao="resolver_conflito_orcid_val008",
        estado_anterior={"art_id": art_id, "keep_oco_id": keep_oco_id, "cleared_prev": prev_cleared},
        estado_novo={"art_id": art_id, "keep_oco_id": keep_oco_id, "cleared_count": len(prev_cleared)},
        justificativa=justificativa,
        evidencia_fonte=evidencia_fonte,
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    op_log = record_batch_operation_log(
        conn,
        op_type="resolucao_val008_orcid",
        alvo_entidade="autor",
        params={"art_id": art_id, "keep_oco_id": keep_oco_id},
        changes=changes_log,
        responsavel=responsavel,
        notas=justificativa,
        log_dir=log_dir,
        commit=False,
    )
    conn.commit()
    return {"decisao_id": dec_id, "op_log": op_log, "cleared_count": len(prev_cleared)}


# ---------------------------------------------------------------------------
# 3. Crossref & OpenAlex (Enriquecimento de DOI, Idioma, ORCID e ROR de Artigos)
# ---------------------------------------------------------------------------


def enrich_article_crossref(
    conn: sqlite3.Connection,
    *,
    title: str,
    doi: Optional[str] = None,
    http_get: Optional[HttpGetFn] = None,
) -> dict[str, Any]:
    """Consulta Crossref API (por DOI ou título) retornando sugestões sem alterar o corpus."""
    if doi and doi.strip():
        clean_doi = doi.strip().lower().replace("https://doi.org/", "").replace("http://doi.org/", "")
        url = f"https://api.crossref.org/works/{urllib.parse.quote(clean_doi, safe='/')}"
        data, hit = _cached_fetch(conn, "crossref", f"doi::{clean_doi}", url, http_get=http_get)
        if "_error" in data:
            return {"provedor": "crossref", "cache_hit": hit, "candidatos": [], "erro": data["_error"]}
        items = [data.get("message")] if data.get("message") else []
    else:
        url = f"https://api.crossref.org/works?query.title={urllib.parse.quote(title.strip())}&rows=3"
        data, hit = _cached_fetch(conn, "crossref", f"title::{title.strip()}", url, http_get=http_get)
        if "_error" in data:
            return {"provedor": "crossref", "cache_hit": hit, "candidatos": [], "erro": data["_error"]}
        items = (data.get("message") or {}).get("items") or []

    cands = []
    for it in items[:3]:
        t_list = it.get("title") or []
        cand_title = t_list[0] if t_list else ""
        sim = round(float(fuzz.token_sort_ratio(title.lower(), cand_title.lower())), 1) if title and cand_title else 0.0
        cands.append(
            {
                "doi": (it.get("DOI") or "").lower() or None,
                "titulo": cand_title,
                "similaridade_titulo": sim,
                "idioma": it.get("language"),
                "url": it.get("URL"),
                "autores": [
                    {
                        "nome": f"{a.get('given', '')} {a.get('family', '')}".strip(),
                        "orcid": a.get("ORCID"),
                    }
                    for a in (it.get("author") or [])
                ],
            }
        )
    return {"provedor": "crossref", "cache_hit": hit, "candidatos": cands, "erro": None}


def enrich_article_openalex(
    conn: sqlite3.Connection,
    *,
    title: str,
    doi: Optional[str] = None,
    http_get: Optional[HttpGetFn] = None,
) -> dict[str, Any]:
    """Consulta OpenAlex API (por DOI ou título) retornando idioma, ORCIDs e RORs sugeridos."""
    if doi and doi.strip():
        clean_doi = doi.strip().lower().replace("https://doi.org/", "").replace("http://doi.org/", "")
        url = f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(clean_doi, safe='/')}"
        data, hit = _cached_fetch(conn, "openalex", f"doi::{clean_doi}", url, http_get=http_get)
        if "_error" in data:
            return {"provedor": "openalex", "cache_hit": hit, "candidatos": [], "erro": data["_error"]}
        items = [data] if data.get("id") else []
    else:
        url = f"https://api.openalex.org/works?search={urllib.parse.quote(title.strip())}&per-page=3"
        data, hit = _cached_fetch(conn, "openalex", f"title::{title.strip()}", url, http_get=http_get)
        if "_error" in data:
            return {"provedor": "openalex", "cache_hit": hit, "candidatos": [], "erro": data["_error"]}
        items = data.get("results") or []

    cands = []
    for it in items[:3]:
        cand_title = it.get("display_name") or it.get("title") or ""
        sim = round(float(fuzz.token_sort_ratio(title.lower(), cand_title.lower())), 1) if title and cand_title else 0.0
        authorships = []
        for au in it.get("authorships") or []:
            author_obj = au.get("author") or {}
            insts = [
                {"nome": ins.get("display_name"), "ror": ins.get("ror")}
                for ins in (au.get("institutions") or [])
            ]
            authorships.append(
                {
                    "nome": author_obj.get("display_name"),
                    "orcid": author_obj.get("orcid"),
                    "instituicoes": insts,
                }
            )
        doi_raw = it.get("doi") or ""
        cands.append(
            {
                "openalex_id": it.get("id"),
                "doi": doi_raw.lower().replace("https://doi.org/", "") or None,
                "titulo": cand_title,
                "similaridade_titulo": sim,
                "ano": it.get("publication_year"),
                "idioma": it.get("language"),
                "autorias": authorships,
            }
        )
    return {"provedor": "openalex", "cache_hit": hit, "candidatos": cands, "erro": None}


def apply_article_external_enrichment(
    conn: sqlite3.Connection,
    *,
    art_id: str,
    doi_normalizado: Optional[str] = None,
    idioma_iso639_1: Optional[str] = None,
    fonte_enriquecimento: str = "crossref_openalex",
    responsavel: str = "pesquisador",
    justificativa: str = "Enriquecimento de metadados de artigo via API externa (aprovado por humano)",
    log_dir: Path = Path("data/operacoes_lote"),
) -> dict[str, Any]:
    """Aplica DOI/idioma enriquecido apenas nos campos derivados (`_normalizado`/`_iso639_1`),
    preservando `doi_original` e `idioma_original` 100% intactos (Princípio 1 e 2)."""
    row = conn.execute(
        "SELECT art_id, doi_normalizado, doi_fonte, idioma_iso639_1 FROM artigo WHERE art_id = ?",
        (art_id,),
    ).fetchone()
    if not row:
        raise ValueError(f"Artigo '{art_id}' não encontrado.")

    now = utc_now_iso()
    prev_state = dict(row)
    new_doi = doi_normalizado.strip().lower() if doi_normalizado and doi_normalizado.strip() else row["doi_normalizado"]
    new_doi_fonte = fonte_enriquecimento if (doi_normalizado and doi_normalizado.strip()) else row["doi_fonte"]
    new_lang = idioma_iso639_1.strip().lower()[:2] if idioma_iso639_1 and idioma_iso639_1.strip() else row["idioma_iso639_1"]

    conn.execute(
        """
        UPDATE artigo
        SET doi_normalizado = ?, doi_fonte = ?, idioma_iso639_1 = ?, updated_at = ?
        WHERE art_id = ?
        """,
        (new_doi, new_doi_fonte, new_lang, now, art_id),
    )

    new_state = {
        "art_id": art_id,
        "doi_normalizado": new_doi,
        "doi_fonte": new_doi_fonte,
        "idioma_iso639_1": new_lang,
    }
    dec_id = record_curation_decision(
        conn,
        entidade_tipo="artigo_enriquecimento_externo",
        entidade_id=art_id,
        acao="enriquecer_artigo_api_externa",
        estado_anterior=prev_state,
        estado_novo=new_state,
        justificativa=justificativa,
        evidencia_fonte=fonte_enriquecimento,
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    op_log = record_batch_operation_log(
        conn,
        op_type="enriquecimento_artigo_externo",
        alvo_entidade="categoria",
        params={"art_id": art_id, "fonte": fonte_enriquecimento},
        changes=[{"before": prev_state, "after": new_state}],
        responsavel=responsavel,
        notas=justificativa,
        log_dir=log_dir,
        commit=False,
    )
    conn.commit()
    return {"decisao_id": dec_id, "op_log": op_log, "novo_estado": new_state}
