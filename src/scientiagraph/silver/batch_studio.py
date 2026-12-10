"""Estúdio de Curadoria em Lote nativo em Python (equivalente reproduzível ao OpenRefine).

Implementa:
- Algoritmos exatos de clustering do OpenRefine: Key Collision (`fingerprint`, `ngram_fingerprint`)
  e Nearest Neighbor (`rapidfuzz` Levenshtein / Token Sort).
- Operações em lote com facetas, pré-visualização, log JSON reproduzível (SHA-256 em
  `data/operacoes_lote/` + `historico_openrefine`) e reversibilidade integral em `decisao_curadoria`.
- Preservação estrita de `_original` e proibição de fusão automática de autores por nome (§3, §7).
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Any, Literal, Optional

from rapidfuzz import fuzz

from scientiagraph.db.connection import utc_now_iso
from scientiagraph.silver.author_disambiguator import PARTICLES
from scientiagraph.silver.curation import record_curation_decision


ClusterMethod = Literal["fingerprint", "ngram_2", "rapidfuzz"]

_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")
_ABBREV_DOT_RE = re.compile(r"\b(?:dr|dra|prof|profa|sr|sra|st|jr|vol|v|n|p|pp|ed|org|et al|s\.n|s\.l)\.$", re.IGNORECASE)


# ---------------------------------------------------------------------------
# 1. Algoritmos de Clustering (idênticos ao OpenRefine + RapidFuzz)
# ---------------------------------------------------------------------------


def openrefine_fingerprint(text: str) -> str:
    """Key Collision Fingerprint idêntico ao OpenRefine:
    minúsculas, remoção de acentos e pontuação, tokens únicos ordenados alfabeticamente.
    """
    if not text:
        return ""
    s = unicodedata.normalize("NFKD", text.strip().lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = _PUNCT_RE.sub(" ", s)
    tokens = sorted({tok for tok in _SPACE_RE.split(s) if tok})
    return " ".join(tokens)


def openrefine_ngram_fingerprint(text: str, n: int = 2) -> str:
    """N-Gram Fingerprint idêntico ao OpenRefine (padrão n=2)."""
    if not text:
        return ""
    s = unicodedata.normalize("NFKD", text.strip().lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = _PUNCT_RE.sub("", s)
    s = _SPACE_RE.sub("", s)
    if len(s) < n:
        return s
    grams = sorted({s[i : i + n] for i in range(len(s) - n + 1)})
    return "".join(grams)


def build_value_clusters(
    items: list[dict[str, Any]],
    *,
    method: ClusterMethod = "fingerprint",
    threshold: float = 90.0,
    max_items_rapidfuzz: int = 1200,
) -> list[dict[str, Any]]:
    """Agrupa registros (`id`, `label`, `count`) em clusters multi-variante ordenados por impacto."""
    clean_items = [it for it in items if (it.get("label") or "").strip()]
    clusters_raw: list[tuple[str, list[dict[str, Any]]]] = []

    if method in ("fingerprint", "ngram_2"):
        key_fn = openrefine_fingerprint if method == "fingerprint" else (lambda t: openrefine_ngram_fingerprint(t, n=2))
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for it in clean_items:
            k = key_fn(it["label"])
            if k:
                groups[k].append(it)
        for k, members in groups.items():
            if len(members) >= 2:
                clusters_raw.append((k, members))
    else:
        # Nearest Neighbor com blocking determinístico por (prefixo 3 chars + faixa de tamanho)
        ranked = sorted(clean_items, key=lambda x: (-int(x.get("count", 0)), x["label"]))[:max_items_rapidfuzz]
        blocks: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for it in ranked:
            fp = openrefine_fingerprint(it["label"])
            if not fp:
                continue
            first_tok = fp.split(" ")[0]
            bkey = f"{first_tok[:4]}::{len(fp) // 10}"
            blocks[bkey].append({**it, "_fp": fp})

        visited: set[str] = set()
        for bkey, members in blocks.items():
            if len(members) < 2:
                continue
            for i, a in enumerate(members):
                if a["id"] in visited:
                    continue
                group = [a]
                for b in members[i + 1 :]:
                    if b["id"] in visited:
                        continue
                    score = fuzz.token_sort_ratio(a["_fp"], b["_fp"])
                    if score >= threshold:
                        group.append(b)
                if len(group) >= 2:
                    for m in group:
                        visited.add(m["id"])
                    cleaned_group = [{k: v for k, v in m.items() if k != "_fp"} for m in group]
                    clusters_raw.append((f"rf:{a['_fp'][:32]}", cleaned_group))

    result: list[dict[str, Any]] = []
    for key, members in clusters_raw:
        members_sorted = sorted(members, key=lambda m: (-int(m.get("count", 0)), len(m["label"]), m["label"]))
        total_occ = sum(int(m.get("count", 0)) for m in members_sorted)
        canonical = members_sorted[0]
        result.append(
            {
                "cluster_key": key,
                "metodo": method,
                "n_variantes": len(members_sorted),
                "total_ocorrencias": total_occ,
                "sugestao_canonico_id": canonical["id"],
                "sugestao_canonico_label": canonical["label"],
                "membros": members_sorted,
            }
        )

    result.sort(key=lambda c: (-c["total_ocorrencias"], -c["n_variantes"], c["sugestao_canonico_label"]))
    return result


# ---------------------------------------------------------------------------
# 2. Histórico JSON Reproduzível (nativo, compatível com historico_openrefine)
# ---------------------------------------------------------------------------


def record_batch_operation_log(
    conn: sqlite3.Connection,
    *,
    op_type: str,
    alvo_entidade: Literal["autor", "instituicao", "palavra_chave", "categoria"],
    params: dict[str, Any],
    changes: list[dict[str, Any]],
    responsavel: str,
    notas: Optional[str] = None,
    log_dir: Path = Path("data/operacoes_lote"),
    commit: bool = True,
) -> dict[str, Any]:
    """Grava arquivo JSON reproduzível da operação em lote + registra SHA-256 em `historico_openrefine`."""
    now = utc_now_iso()
    op_record = [
        {
            "op": op_type,
            "engine": "scientiagraph_batch_studio",
            "timestamp_utc": now,
            "responsavel": responsavel,
            "alvo_entidade": alvo_entidade,
            "params": params,
            "n_alteracoes": len(changes),
            "changes": changes,
        }
    ]
    canonical_json = json.dumps(op_record, ensure_ascii=False, sort_keys=True, indent=2)
    sha = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    log_dir.mkdir(parents=True, exist_ok=True)
    safe_ts = now.replace(":", "").replace("-", "")
    json_file = log_dir / f"OP-{safe_ts}-{op_type}-{sha[:10]}.json"
    json_file.write_text(canonical_json, encoding="utf-8")

    existing = conn.execute(
        "SELECT or_id FROM historico_openrefine WHERE operacoes_sha256 = ?", (sha,)
    ).fetchone()
    if existing:
        or_id = existing["or_id"]
    else:
        or_id = f"BOP-{uuid.uuid4().hex[:12]}"
        conn.execute(
            """
            INSERT INTO historico_openrefine (
                or_id, projeto_nome, alvo_entidade, operacoes_json,
                operacoes_sha256, responsavel, importado_em, notas
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                or_id,
                f"ScientiaGraph_BatchStudio::{op_type}",
                alvo_entidade,
                canonical_json,
                sha,
                responsavel,
                now,
                notas or f"Arquivo: {json_file.name}",
            ),
        )
    if commit:
        conn.commit()
    return {"or_id": or_id, "sha256": sha, "json_path": str(json_file.resolve())}


def export_consolidated_batch_history_json(conn: sqlite3.Connection) -> str:
    """Exporta todo o histórico reproduzível de operações (OpenRefine + BatchStudio) em um único JSON."""
    rows = conn.execute(
        """
        SELECT or_id, projeto_nome, alvo_entidade, operacoes_json,
               operacoes_sha256, responsavel, importado_em, notas
        FROM historico_openrefine
        ORDER BY importado_em ASC, or_id ASC
        """
    ).fetchall()
    bundle = {
        "schema": "scientiagraph_etapa7_reproducible_history_v1",
        "exported_at_utc": utc_now_iso(),
        "total_operacoes_registradas": len(rows),
        "operacoes": [
            {
                "or_id": r["or_id"],
                "projeto_nome": r["projeto_nome"],
                "alvo_entidade": r["alvo_entidade"],
                "sha256": r["operacoes_sha256"],
                "responsavel": r["responsavel"],
                "importado_em": r["importado_em"],
                "notas": r["notas"],
                "operacoes": json.loads(r["operacoes_json"]),
            }
            for r in rows
        ],
    }
    return json.dumps(bundle, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# 3. Clustering e Fusão Reversível de Instituições
# ---------------------------------------------------------------------------


def cluster_institutions(
    conn: sqlite3.Connection,
    *,
    method: ClusterMethod = "fingerprint",
    threshold: float = 90.0,
    min_count: int = 1,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT i.ins_id, i.nome_canonico, i.sigla, i.ror_id, i.pais,
               COUNT(oi.oco_ins_id) AS n_ocorrencias
        FROM instituicao i
        LEFT JOIN ocorrencia_instituicao oi ON oi.ins_id = i.ins_id
        WHERE i.ativo = 1
        GROUP BY i.ins_id
        HAVING COUNT(oi.oco_ins_id) >= ?
        ORDER BY n_ocorrencias DESC, i.nome_canonico
        """,
        (min_count,),
    ).fetchall()
    items = [
        {
            "id": r["ins_id"],
            "label": r["nome_canonico"],
            "sigla": r["sigla"],
            "ror_id": r["ror_id"],
            "pais": r["pais"],
            "count": int(r["n_ocorrencias"]),
        }
        for r in rows
    ]
    return build_value_clusters(items, method=method, threshold=threshold)


def apply_institution_cluster_merge(
    conn: sqlite3.Connection,
    *,
    canonical_ins_id: str,
    merge_ins_ids: list[str],
    new_canonical_name: Optional[str] = None,
    sigla: Optional[str] = None,
    ror_id: Optional[str] = None,
    pais: Optional[str] = None,
    responsavel: str = "pesquisador",
    justificativa: str = "Fusão de cluster institucional via Estúdio em Lote",
    log_dir: Path = Path("data/operacoes_lote"),
) -> dict[str, Any]:
    """Funde variantes institucionais em `canonical_ins_id` com log reversível e histórico JSON."""
    to_merge = [mid for mid in dict.fromkeys(merge_ins_ids) if mid != canonical_ins_id]
    canon = conn.execute(
        "SELECT ins_id, nome_canonico, sigla, ror_id, pais, variantes_json, status_curadoria FROM instituicao WHERE ins_id = ?",
        (canonical_ins_id,),
    ).fetchone()
    if not canon:
        raise ValueError(f"Instituição canônica '{canonical_ins_id}' não encontrada.")

    now = utc_now_iso()
    final_name = (new_canonical_name or canon["nome_canonico"]).strip()
    final_sigla = sigla.strip() if sigla and sigla.strip() else canon["sigla"]
    final_ror = ror_id.strip() if ror_id and ror_id.strip() else canon["ror_id"]
    final_pais = pais.strip() if pais and pais.strip() else canon["pais"]

    variantes = set(json.loads(canon["variantes_json"] or "[]"))
    variantes.add(canon["nome_canonico"])

    prev_state: dict[str, Any] = {
        "canonical_prev": {
            "ins_id": canonical_ins_id,
            "nome_canonico": canon["nome_canonico"],
            "sigla": canon["sigla"],
            "ror_id": canon["ror_id"],
            "pais": canon["pais"],
            "status_curadoria": canon["status_curadoria"],
        },
        "merged_items": [],
    }
    changes_log: list[dict[str, Any]] = []
    total_reassigned = 0

    for mid in to_merge:
        mrow = conn.execute(
            "SELECT ins_id, nome_canonico, status_curadoria, ativo FROM instituicao WHERE ins_id = ?",
            (mid,),
        ).fetchone()
        if not mrow:
            continue
        variantes.add(mrow["nome_canonico"])
        oco_ids = [
            r["oco_ins_id"]
            for r in conn.execute(
                "SELECT oco_ins_id FROM ocorrencia_instituicao WHERE ins_id = ?", (mid,)
            ).fetchall()
        ]
        prev_state["merged_items"].append(
            {
                "ins_id": mid,
                "nome_canonico": mrow["nome_canonico"],
                "status_curadoria": mrow["status_curadoria"],
                "ativo": mrow["ativo"],
                "reassigned_oco_ins_ids": oco_ids,
            }
        )
        if oco_ids:
            conn.executemany(
                """
                UPDATE ocorrencia_instituicao
                SET ins_id = ?, afiliacao_normalizada = ?, metodo_reconciliacao = 'batch_studio_cluster',
                    origem_camada = 'normalizado', status_validacao = 'confirmado', validado_por = ?
                WHERE oco_ins_id = ?
                """,
                [(canonical_ins_id, final_name, responsavel, oid) for oid in oco_ids],
            )
            total_reassigned += len(oco_ids)
        conn.execute(
            """
            UPDATE instituicao
            SET status_curadoria = 'mesclado', ativo = 0, revisado_por = ?, revisado_em = ?, updated_at = ?
            WHERE ins_id = ?
            """,
            (responsavel, now, now, mid),
        )
        changes_log.append(
            {
                "from_ins_id": mid,
                "from_nome": mrow["nome_canonico"],
                "to_ins_id": canonical_ins_id,
                "to_nome": final_name,
                "ocorrencias_reatribuidas": len(oco_ids),
            }
        )

    conn.execute(
        """
        UPDATE instituicao
        SET nome_canonico = ?, sigla = ?, ror_id = ?, pais = ?, variantes_json = ?,
            status_curadoria = 'aprovado', revisado_por = ?, revisado_em = ?, updated_at = ?
        WHERE ins_id = ?
        """,
        (
            final_name,
            final_sigla,
            final_ror,
            final_pais,
            json.dumps(sorted(variantes), ensure_ascii=False),
            responsavel,
            now,
            now,
            canonical_ins_id,
        ),
    )

    new_state = {
        "canonical_ins_id": canonical_ins_id,
        "nome_canonico": final_name,
        "sigla": final_sigla,
        "ror_id": final_ror,
        "pais": final_pais,
        "merged_count": len(prev_state["merged_items"]),
        "reassigned_occurrences": total_reassigned,
    }

    dec_id = record_curation_decision(
        conn,
        entidade_tipo="instituicao_cluster",
        entidade_id=canonical_ins_id,
        acao="fundir_cluster_instituicao",
        estado_anterior=prev_state,
        estado_novo=new_state,
        justificativa=justificativa,
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    op_log = record_batch_operation_log(
        conn,
        op_type="cluster_merge_instituicao",
        alvo_entidade="instituicao",
        params={"canonical_ins_id": canonical_ins_id, "new_canonical_name": final_name, "ror_id": final_ror},
        changes=changes_log,
        responsavel=responsavel,
        notas=justificativa,
        log_dir=log_dir,
        commit=False,
    )
    conn.commit()
    return {"decisao_id": dec_id, "op_log": op_log, "merged_count": len(prev_state["merged_items"]), "reassigned_occurrences": total_reassigned}


# ---------------------------------------------------------------------------
# 4. Clustering de Palavras-chave & Split Controlado de Termos Compostos
# ---------------------------------------------------------------------------


def cluster_keywords(
    conn: sqlite3.Connection,
    *,
    method: ClusterMethod = "fingerprint",
    threshold: float = 92.0,
    min_count: int = 1,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT t.termo_aut_id, t.termo_normalizado, t.idioma_canonico, t.cat_id,
               COUNT(k.pal_id) AS freq
        FROM termo_autoridade t
        LEFT JOIN palavra_chave k ON k.termo_aut_id = t.termo_aut_id
        WHERE t.status_curadoria <> 'inativo'
        GROUP BY t.termo_aut_id
        HAVING COUNT(k.pal_id) >= ?
        ORDER BY freq DESC, t.termo_normalizado
        """,
        (min_count,),
    ).fetchall()
    items = [
        {
            "id": r["termo_aut_id"],
            "label": r["termo_normalizado"],
            "idioma": r["idioma_canonico"],
            "cat_id": r["cat_id"],
            "count": int(r["freq"]),
        }
        for r in rows
    ]
    return build_value_clusters(items, method=method, threshold=threshold)


def apply_keyword_cluster_merge(
    conn: sqlite3.Connection,
    *,
    canonical_termo_id: str,
    merge_termo_ids: list[str],
    new_termo_norm: Optional[str] = None,
    responsavel: str = "pesquisador",
    justificativa: str = "Fusão de cluster terminológico via Estúdio em Lote",
    log_dir: Path = Path("data/operacoes_lote"),
) -> dict[str, Any]:
    """Funde variantes em `termo_autoridade` sem jamais alterar `palavra_chave.termo_original`."""
    to_merge = [mid for mid in dict.fromkeys(merge_termo_ids) if mid != canonical_termo_id]
    canon = conn.execute(
        "SELECT termo_aut_id, termo_normalizado, variantes_json, status_curadoria FROM termo_autoridade WHERE termo_aut_id = ?",
        (canonical_termo_id,),
    ).fetchone()
    if not canon:
        raise ValueError(f"Termo canônico '{canonical_termo_id}' não encontrado.")

    now = utc_now_iso()
    final_label = (new_termo_norm or canon["termo_normalizado"]).strip().lower()
    variantes = set(json.loads(canon["variantes_json"] or "[]"))
    variantes.add(canon["termo_normalizado"])

    prev_state: dict[str, Any] = {
        "canonical_prev": {
            "termo_aut_id": canonical_termo_id,
            "termo_normalizado": canon["termo_normalizado"],
            "status_curadoria": canon["status_curadoria"],
        },
        "merged_items": [],
    }
    changes_log: list[dict[str, Any]] = []
    total_reassigned = 0

    for mid in to_merge:
        mrow = conn.execute(
            "SELECT termo_aut_id, termo_normalizado, status_curadoria FROM termo_autoridade WHERE termo_aut_id = ?",
            (mid,),
        ).fetchone()
        if not mrow:
            continue
        variantes.add(mrow["termo_normalizado"])
        pal_ids = [
            r["pal_id"]
            for r in conn.execute("SELECT pal_id FROM palavra_chave WHERE termo_aut_id = ?", (mid,)).fetchall()
        ]
        prev_state["merged_items"].append(
            {
                "termo_aut_id": mid,
                "termo_normalizado": mrow["termo_normalizado"],
                "status_curadoria": mrow["status_curadoria"],
                "reassigned_pal_ids": pal_ids,
            }
        )
        if pal_ids:
            conn.executemany(
                "UPDATE palavra_chave SET termo_aut_id = ?, termo_normalizado = ? WHERE pal_id = ?",
                [(canonical_termo_id, final_label, pid) for pid in pal_ids],
            )
            total_reassigned += len(pal_ids)
        conn.execute(
            "UPDATE termo_autoridade SET status_curadoria = 'inativo', revisado_por = ?, revisado_em = ? WHERE termo_aut_id = ?",
            (responsavel, now, mid),
        )
        changes_log.append(
            {
                "from_termo_id": mid,
                "from_termo": mrow["termo_normalizado"],
                "to_termo_id": canonical_termo_id,
                "to_termo": final_label,
                "ocorrencias_reatribuidas": len(pal_ids),
            }
        )

    # Atualiza nome normalizado no canônico (se alterado e não conflitar)
    if final_label != canon["termo_normalizado"]:
        clash = conn.execute(
            "SELECT termo_aut_id FROM termo_autoridade WHERE termo_normalizado = ? AND termo_aut_id <> ?",
            (final_label, canonical_termo_id),
        ).fetchone()
        if not clash:
            conn.execute(
                "UPDATE termo_autoridade SET termo_normalizado = ? WHERE termo_aut_id = ?",
                (final_label, canonical_termo_id),
            )
            conn.execute(
                "UPDATE palavra_chave SET termo_normalizado = ? WHERE termo_aut_id = ?",
                (final_label, canonical_termo_id),
            )

    conn.execute(
        """
        UPDATE termo_autoridade
        SET variantes_json = ?, status_curadoria = 'aprovado', revisado_por = ?, revisado_em = ?
        WHERE termo_aut_id = ?
        """,
        (json.dumps(sorted(variantes), ensure_ascii=False), responsavel, now, canonical_termo_id),
    )

    dec_id = record_curation_decision(
        conn,
        entidade_tipo="termo_cluster",
        entidade_id=canonical_termo_id,
        acao="fundir_cluster_termo",
        estado_anterior=prev_state,
        estado_novo={
            "canonical_termo_id": canonical_termo_id,
            "termo_normalizado": final_label,
            "merged_count": len(prev_state["merged_items"]),
            "reassigned_occurrences": total_reassigned,
        },
        justificativa=justificativa,
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    op_log = record_batch_operation_log(
        conn,
        op_type="cluster_merge_termo",
        alvo_entidade="palavra_chave",
        params={"canonical_termo_id": canonical_termo_id, "final_label": final_label},
        changes=changes_log,
        responsavel=responsavel,
        notas=justificativa,
        log_dir=log_dir,
        commit=False,
    )
    conn.commit()
    return {"decisao_id": dec_id, "op_log": op_log, "merged_count": len(prev_state["merged_items"]), "reassigned_occurrences": total_reassigned}


def split_compound_keyword_text(text: str) -> list[str]:
    """Divide um termo composto por `;` ou `. ` preservando abreviações comuns."""
    s = text.strip().rstrip(".;")
    if not s:
        return []
    if ";" in s:
        parts = [p.strip(" .;") for p in s.split(";")]
    elif ". " in s:
        raw_parts = re.split(r"\.\s+", s)
        merged: list[str] = []
        for p in raw_parts:
            p_clean = p.strip(" .;")
            if not p_clean:
                continue
            if merged and _ABBREV_DOT_RE.search(merged[-1] + "."):
                merged[-1] = f"{merged[-1]}. {p_clean}"
            else:
                merged.append(p_clean)
        parts = merged
    else:
        parts = [s]
    out = [p for p in parts if len(p) >= 2]
    return list(dict.fromkeys(out))


def preview_compound_keywords_split(
    conn: sqlite3.Connection,
    *,
    sigla: Optional[str] = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    clauses = ["k.flag_termo_composto = 1"]
    params: list[Any] = []
    if sigla and sigla != "Todos":
        clauses.append("p.sigla = ?")
        params.append(sigla)
    params.append(limit)
    rows = conn.execute(
        f"""
        SELECT k.pal_id, k.art_id, p.sigla, a.ano, k.termo_original, k.idioma_iso639_1
        FROM palavra_chave k
        JOIN artigo a ON a.art_id = k.art_id
        JOIN periodico p ON p.per_id = a.per_id
        WHERE {' AND '.join(clauses)}
        ORDER BY p.sigla, a.ano DESC, k.pal_id
        LIMIT ?
        """,
        params,
    ).fetchall()
    preview = []
    for r in rows:
        tokens = split_compound_keyword_text(r["termo_original"])
        if len(tokens) >= 2:
            preview.append(
                {
                    "pal_id": r["pal_id"],
                    "art_id": r["art_id"],
                    "sigla": r["sigla"],
                    "ano": r["ano"],
                    "termo_original": r["termo_original"],
                    "tokens_sugeridos": tokens,
                    "n_tokens": len(tokens),
                    "idioma": r["idioma_iso639_1"],
                }
            )
    return preview


def apply_compound_keyword_split_batch(
    conn: sqlite3.Connection,
    *,
    pal_ids: list[str],
    responsavel: str = "pesquisador",
    justificativa: str = "Segmentação controlada de palavras-chave compostas (VAL-012) via Estúdio em Lote",
    log_dir: Path = Path("data/operacoes_lote"),
) -> dict[str, Any]:
    """Desdobra palavras-chave compostas preservando intacta a linha original (`termo_original`)
    e criando registros derivados rastreáveis com `extracao_metodo = 'batch_split_composto'`."""
    now = utc_now_iso()
    inserted_pal_ids: list[str] = []
    processed_parents: list[str] = []
    changes_log: list[dict[str, Any]] = []

    for pid in dict.fromkeys(pal_ids):
        row = conn.execute("SELECT * FROM palavra_chave WHERE pal_id = ? AND flag_termo_composto = 1", (pid,)).fetchone()
        if not row:
            continue
        tokens = split_compound_keyword_text(row["termo_original"])
        if len(tokens) < 2:
            continue

        max_ord = conn.execute(
            "SELECT COALESCE(MAX(ordem), 0) FROM palavra_chave WHERE reg_ed_id = ?", (row["reg_ed_id"],)
        ).fetchone()[0]

        child_ids = []
        for idx, tok in enumerate(tokens, start=1):
            norm_tok = _SPACE_RE.sub(" ", tok.strip().lower())
            t_hash = hashlib.sha256(norm_tok.encode("utf-8")).hexdigest()[:12]
            termo_aut_id = f"TER-{t_hash}"
            conn.execute(
                """
                INSERT INTO termo_autoridade (termo_aut_id, termo_normalizado, idioma_canonico, variantes_json, status_curadoria, created_at)
                VALUES (?, ?, ?, ?, 'pendente', ?)
                ON CONFLICT(termo_normalizado) DO NOTHING
                """,
                (termo_aut_id, norm_tok, row["idioma_iso639_1"], json.dumps([tok], ensure_ascii=False), now),
            )
            real_tid = conn.execute(
                "SELECT termo_aut_id FROM termo_autoridade WHERE termo_normalizado = ?", (norm_tok,)
            ).fetchone()["termo_aut_id"]

            new_ord = int(max_ord) + idx
            new_pal_id = f"PAL-SPL-{hashlib.sha256(f'{pid}::{idx}::{norm_tok}'.encode('utf-8')).hexdigest()[:10]}"
            conn.execute(
                """
                INSERT OR IGNORE INTO palavra_chave (
                    pal_id, art_id, reg_ed_id, ordem, termo_original, termo_normalizado,
                    termo_aut_id, cat_id, idioma_declarado, idioma_iso639_1,
                    flag_termo_composto, fonte, fonte_registro, data_coleta,
                    extracao_metodo, status_validacao, validado_por, arquivo_id, bruto_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, 'batch_split_composto', 'confirmado', ?, ?, ?)
                """,
                (
                    new_pal_id,
                    row["art_id"],
                    row["reg_ed_id"],
                    new_ord,
                    tok,
                    norm_tok,
                    real_tid,
                    row["cat_id"],
                    row["idioma_declarado"],
                    row["idioma_iso639_1"],
                    row["fonte"],
                    f"split_de:{pid}",
                    now[:10],
                    responsavel,
                    row["arquivo_id"],
                    row["bruto_id"],
                ),
            )
            child_ids.append(new_pal_id)
            inserted_pal_ids.append(new_pal_id)

        # Marca a linha original como já segmentada (flag=0? NÃO: mantém termo_original intacto e resolve VAL-012)
        conn.execute(
            "UPDATE palavra_chave SET flag_termo_composto = 0, status_validacao = 'confirmado', validado_por = ? WHERE pal_id = ?",
            (responsavel, pid),
        )
        conn.execute(
            "UPDATE achado_validacao SET status_resolucao = 'revisado' WHERE entidade_id = ? AND regra_codigo = 'VAL-012'",
            (pid,),
        )
        processed_parents.append(pid)
        changes_log.append({"parent_pal_id": pid, "original": row["termo_original"], "tokens": tokens, "inserted_pal_ids": child_ids})

    if not processed_parents:
        return {"decisao_id": None, "parents_split": 0, "tokens_inserted": 0}

    dec_id = record_curation_decision(
        conn,
        entidade_tipo="palavra_chave_split_lote",
        entidade_id=f"SPLIT-{len(processed_parents)}",
        acao="segmentar_palavras_chave_compostas",
        estado_anterior={"parent_pal_ids": processed_parents},
        estado_novo={"inserted_pal_ids": inserted_pal_ids},
        justificativa=justificativa,
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    op_log = record_batch_operation_log(
        conn,
        op_type="split_palavras_chave_compostas",
        alvo_entidade="palavra_chave",
        params={"parents_count": len(processed_parents)},
        changes=changes_log,
        responsavel=responsavel,
        notas=justificativa,
        log_dir=log_dir,
        commit=False,
    )
    conn.commit()
    return {"decisao_id": dec_id, "op_log": op_log, "parents_split": len(processed_parents), "tokens_inserted": len(inserted_pal_ids)}


# ---------------------------------------------------------------------------
# 5. Decisão em Lote de Seções Fronteiriças (VAL-011) & Tipografia de Autores
# ---------------------------------------------------------------------------


def list_borderline_sections_summary(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT p.sigla, a.secao_original,
               COUNT(DISTINCT a.art_id) AS n_artigos,
               SUM(CASE WHEN a.elegivel_flag = 1 THEN 1 ELSE 0 END) AS elegiveis,
               SUM(CASE WHEN a.elegivel_flag = 0 THEN 1 ELSE 0 END) AS inelegiveis,
               MIN(a.ano) AS ano_min, MAX(a.ano) AS ano_max,
               (SELECT COUNT(*) FROM achado_validacao v
                JOIN artigo a2 ON a2.art_id = v.entidade_id
                WHERE v.regra_codigo = 'VAL-011' AND v.status_resolucao = 'aberto'
                  AND a2.per_id = p.per_id AND a2.secao_original = a.secao_original) AS val011_abertos
        FROM artigo a
        JOIN periodico p ON p.per_id = a.per_id
        JOIN registro_editorial_original r ON r.art_id = a.art_id
        WHERE r.elegibilidade_status IN ('revisao_humana', 'inelegivel')
           OR EXISTS (SELECT 1 FROM achado_validacao v WHERE v.entidade_id = a.art_id AND v.regra_codigo = 'VAL-011')
        GROUP BY p.per_id, a.secao_original
        ORDER BY val011_abertos DESC, p.sigla, n_artigos DESC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def apply_borderline_section_decision(
    conn: sqlite3.Connection,
    *,
    sigla: str,
    secao_original: str,
    eligible: bool,
    responsavel: str = "pesquisador",
    justificativa: str = "Decisão em lote sobre elegibilidade de seção fronteiriça (VAL-011)",
    log_dir: Path = Path("data/operacoes_lote"),
) -> dict[str, Any]:
    """Aprova (elegível=1) ou exclui (elegível=0) todos os artigos de uma seção fronteiriça de forma reversível."""
    rows = conn.execute(
        """
        SELECT a.art_id, a.id_editorial_principal, a.ano, a.elegivel_flag,
               r.reg_ed_id, r.elegibilidade_status
        FROM artigo a
        JOIN periodico p ON p.per_id = a.per_id
        JOIN registro_editorial_original r ON r.art_id = a.art_id
        WHERE p.sigla = ? AND a.secao_original = ?
        ORDER BY a.ano, a.id_editorial_principal
        """,
        (sigla, secao_original),
    ).fetchall()
    if not rows:
        return {"decisao_id": None, "updated_articles": 0}

    now = utc_now_iso()
    new_flag = 1 if eligible else 0
    new_elig_status = "elegivel" if eligible else "inelegivel"

    prev_items = []
    changes_log = []
    for r in rows:
        prev_items.append(
            {
                "art_id": r["art_id"],
                "reg_ed_id": r["reg_ed_id"],
                "elegivel_flag": r["elegivel_flag"],
                "elegibilidade_status": r["elegibilidade_status"],
            }
        )
        conn.execute(
            "UPDATE artigo SET elegivel_flag = ?, updated_at = ? WHERE art_id = ?",
            (new_flag, now, r["art_id"]),
        )
        conn.execute(
            "UPDATE registro_editorial_original SET elegibilidade_status = ? WHERE reg_ed_id = ?",
            (new_elig_status, r["reg_ed_id"]),
        )
        conn.execute(
            "UPDATE achado_validacao SET status_resolucao = 'revisado' WHERE entidade_id = ? AND regra_codigo = 'VAL-011'",
            (r["art_id"],),
        )
        changes_log.append(
            {
                "art_id": r["art_id"],
                "id_editorial": r["id_editorial_principal"],
                "ano": r["ano"],
                "novo_elegivel_flag": new_flag,
            }
        )

    dec_id = record_curation_decision(
        conn,
        entidade_tipo="secao_lote",
        entidade_id=f"{sigla}::{secao_original}",
        acao="aprovar_secao_lote" if eligible else "excluir_secao_lote",
        estado_anterior={"items": prev_items},
        estado_novo={"elegivel_flag": new_flag, "elegibilidade_status": new_elig_status, "count": len(prev_items)},
        justificativa=justificativa,
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    op_log = record_batch_operation_log(
        conn,
        op_type="decisao_secao_fronteirica",
        alvo_entidade="categoria",
        params={"sigla": sigla, "secao_original": secao_original, "eligible": eligible},
        changes=changes_log,
        responsavel=responsavel,
        notas=justificativa,
        log_dir=log_dir,
        commit=False,
    )
    conn.commit()
    return {"decisao_id": dec_id, "op_log": op_log, "updated_articles": len(prev_items)}


def _format_person_display_name(raw_name: str) -> str:
    s = _SPACE_RE.sub(" ", (raw_name or "").strip()).strip(" .;")
    if "," in s:
        parts = [p.strip() for p in s.split(",", 1)]
        if len(parts) == 2 and parts[0] and parts[1]:
            s = f"{parts[1]} {parts[0]}"
    tokens = s.split(" ")
    formatted = []
    for idx, tok in enumerate(tokens):
        low = tok.lower()
        if idx > 0 and low in PARTICLES:
            formatted.append(low)
        elif tok.isupper() or tok.islower():
            formatted.append(low.capitalize())
        else:
            formatted.append(tok)
    return " ".join(formatted)


def preview_author_typography_cleanup(conn: sqlite3.Connection, limit: int = 300) -> list[dict[str, Any]]:
    """Detecta nomes em `autor.nome_canonico` com espaços duplos, CAIXA ALTA ou inversão 'Sobrenome, Nome'.
    NUNCA propõe fusão entre autores distintos (§7)."""
    rows = conn.execute(
        "SELECT aut_id, nome_canonico, orcid, desambiguacao_metodo FROM autor WHERE ativo = 1 ORDER BY nome_canonico"
    ).fetchall()
    suggestions = []
    for r in rows:
        orig = r["nome_canonico"] or ""
        cleaned = _SPACE_RE.sub(" ", orig.strip()).strip(" .;")
        if "," in cleaned or cleaned.isupper() or cleaned.islower():
            cleaned = _format_person_display_name(cleaned)
        if cleaned and cleaned != orig:
            suggestions.append(
                {
                    "aut_id": r["aut_id"],
                    "nome_atual": orig,
                    "nome_sugerido": cleaned,
                    "orcid": r["orcid"],
                    "metodo": r["desambiguacao_metodo"],
                }
            )
            if len(suggestions) >= limit:
                break
    return suggestions


def apply_author_typography_batch(
    conn: sqlite3.Connection,
    *,
    updates: list[tuple[str, str]],
    responsavel: str = "pesquisador",
    justificativa: str = "Limpeza tipográfica em lote de nomes canônicos (sem fusão de autores)",
    log_dir: Path = Path("data/operacoes_lote"),
) -> dict[str, Any]:
    """Aplica limpeza puramente tipográfica em `autor.nome_canonico` preservando `ocorrencia_autoria.nome_original`."""
    now = utc_now_iso()
    prev_items = []
    changes_log = []

    for aut_id, new_name in updates:
        new_clean = _SPACE_RE.sub(" ", new_name.strip())
        if not new_clean:
            continue
        row = conn.execute("SELECT aut_id, nome_canonico, variantes_json FROM autor WHERE aut_id = ?", (aut_id,)).fetchone()
        if not row or row["nome_canonico"] == new_clean:
            continue
        variantes = set(json.loads(row["variantes_json"] or "[]"))
        variantes.add(row["nome_canonico"])
        prev_items.append({"aut_id": aut_id, "nome_canonico": row["nome_canonico"]})
        conn.execute(
            "UPDATE autor SET nome_canonico = ?, variantes_json = ?, updated_at = ? WHERE aut_id = ?",
            (new_clean, json.dumps(sorted(variantes), ensure_ascii=False), now, aut_id),
        )
        changes_log.append({"aut_id": aut_id, "before": row["nome_canonico"], "after": new_clean})

    if not prev_items:
        return {"decisao_id": None, "updated_authors": 0}

    dec_id = record_curation_decision(
        conn,
        entidade_tipo="autor_tipografia_lote",
        entidade_id=f"TYPO-{len(prev_items)}",
        acao="limpeza_tipografica_autor",
        estado_anterior={"items": prev_items},
        estado_novo={"updated_count": len(prev_items)},
        justificativa=justificativa,
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    op_log = record_batch_operation_log(
        conn,
        op_type="limpeza_tipografica_autores",
        alvo_entidade="autor",
        params={"count": len(prev_items)},
        changes=changes_log,
        responsavel=responsavel,
        notas=justificativa,
        log_dir=log_dir,
        commit=False,
    )
    conn.commit()
    return {"decisao_id": dec_id, "op_log": op_log, "updated_authors": len(prev_items)}
