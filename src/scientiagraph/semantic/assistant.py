"""Orquestrador semântico delimitado e avaliação comparativa entre modelos (q4_K_M vs q8_0).

Princípio 3 (§3): NENHUMA função deste módulo pode alterar tabelas canônicas
(`artigo`, `autor`, `instituicao`, `ocorrencia_autoria`, `ocorrencia_instituicao`, `palavra_chave`).
As sugestões são gravadas exclusivamente em `cache_semantico_llm` e `candidato_reconciliacao.sugestao_ia_json`.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional

from scientiagraph.db.connection import utc_now_iso
from scientiagraph.semantic.memory_guard import InsufficientMemoryError
from scientiagraph.semantic.ollama_client import LocalOllamaClient


CANDIDATE_TYPE_TO_TASK: dict[str, str] = {
    "reconciliacao_instituicao": "reconciliacao_institucional",
    "equivalencia_termo": "equivalencia_terminologica",
    "desambiguacao_autor": "organizacao_evidencias_revisao",
    "duplicata_artigo": "organizacao_evidencias_revisao",
}


def assist_pending_candidates(
    conn: sqlite3.Connection,
    client: LocalOllamaClient,
    *,
    tipo_reconciliacao: str,
    limit: int = 20,
    model: Optional[str] = None,
) -> dict[str, Any]:
    """Enriquece candidatos pendentes com sugestão semântica em `sugestao_ia_json` (sem alterar o corpus)."""
    if tipo_reconciliacao not in CANDIDATE_TYPE_TO_TASK:
        raise ValueError(
            f"Tipo '{tipo_reconciliacao}' não suportado pela camada semântica. Permitidos: {sorted(CANDIDATE_TYPE_TO_TASK)}"
        )

    task = CANDIDATE_TYPE_TO_TASK[tipo_reconciliacao]
    model_name = model or client.config.primary_model

    rows = conn.execute(
        """
        SELECT cand_id, score_deterministico, regra_disparo, evidencias_json
        FROM candidato_reconciliacao
        WHERE tipo_reconciliacao = ? AND status = 'pendente'
        ORDER BY score_deterministico DESC, cand_id
        LIMIT ?
        """,
        (tipo_reconciliacao, limit),
    ).fetchall()

    processed = 0
    valid_count = 0
    invalid_count = 0
    cache_hits = 0
    aborted_reason: Optional[str] = None

    for r in rows:
        ev = json.loads(r["evidencias_json"])
        payload = {
            "cand_id": r["cand_id"],
            "tipo": tipo_reconciliacao,
            "score_deterministico": r["score_deterministico"],
            "regra_disparo": r["regra_disparo"],
            "evidencias": ev,
        }
        try:
            res = client.run_task(conn, task, payload, model=model_name)
        except InsufficientMemoryError as exc:
            aborted_reason = str(exc)
            break

        processed += 1
        if res.from_cache:
            cache_hits += 1

        if res.valid_schema and res.output is not None:
            valid_count += 1
            wrapped = {
                "cache_hash": res.cache_hash,
                "tarefa": res.task,
                "prompt_versao": res.prompt_version,
                "modelo": res.model,
                "from_cache": res.from_cache,
                "sugestao": res.output,
                "gerado_em": utc_now_iso(),
            }
            conn.execute(
                "UPDATE candidato_reconciliacao SET sugestao_ia_json = ?, updated_at = ? WHERE cand_id = ?",
                (json.dumps(wrapped, ensure_ascii=False), utc_now_iso(), r["cand_id"]),
            )
        else:
            invalid_count += 1

    conn.commit()
    return {
        "tipo_reconciliacao": tipo_reconciliacao,
        "tarefa": task,
        "modelo": model_name,
        "candidatos_selecionados": len(rows),
        "processados": processed,
        "validos_schema": valid_count,
        "rejeitados_schema": invalid_count,
        "cache_hits": cache_hits,
        "interrompido_memoria": aborted_reason is not None,
        "motivo_interrupcao": aborted_reason,
    }


def evaluate_models_q4_vs_q8(
    conn: sqlite3.Connection,
    client: LocalOllamaClient,
    *,
    tipo_reconciliacao: str = "reconciliacao_instituicao",
    sample_size: int = 10,
) -> dict[str, Any]:
    """Avaliação comparativa controlada entre modelo principal (q4_K_M) e alternativo (q8_0)."""
    if tipo_reconciliacao not in CANDIDATE_TYPE_TO_TASK:
        raise ValueError(f"Tipo '{tipo_reconciliacao}' não suportado.")

    task = CANDIDATE_TYPE_TO_TASK[tipo_reconciliacao]
    m_primary = client.config.primary_model
    m_eval = client.config.eval_model

    rows = conn.execute(
        """
        SELECT cand_id, score_deterministico, regra_disparo, evidencias_json
        FROM candidato_reconciliacao
        WHERE tipo_reconciliacao = ?
        ORDER BY score_deterministico DESC, cand_id
        LIMIT ?
        """,
        (tipo_reconciliacao, sample_size),
    ).fetchall()

    decision_key = {
        "reconciliacao_institucional": "mesma_instituicao",
        "equivalencia_terminologica": "equivalentes",
        "classificacao_tematica": "categoria_sugerida",
        "organizacao_evidencias_revisao": "recomendacao_acao",
    }[task]

    comparisons: list[dict[str, Any]] = []
    agreements = 0
    comparable = 0
    lat_primary: list[int] = []
    lat_eval: list[int] = []

    for r in rows:
        payload = {
            "cand_id": r["cand_id"],
            "tipo": tipo_reconciliacao,
            "score_deterministico": r["score_deterministico"],
            "regra_disparo": r["regra_disparo"],
            "evidencias": json.loads(r["evidencias_json"]),
        }
        r_p = client.run_task(conn, task, payload, model=m_primary)
        r_e = client.run_task(conn, task, payload, model=m_eval)

        lat_primary.append(r_p.duracao_ms)
        lat_eval.append(r_e.duracao_ms)

        vp = r_p.output.get(decision_key) if (r_p.valid_schema and r_p.output) else None
        ve = r_e.output.get(decision_key) if (r_e.valid_schema and r_e.output) else None

        agreed = None
        if vp is not None and ve is not None:
            comparable += 1
            agreed = vp == ve
            if agreed:
                agreements += 1

        comparisons.append(
            {
                "cand_id": r["cand_id"],
                "primary_valid": r_p.valid_schema,
                "eval_valid": r_e.valid_schema,
                "primary_decision": vp,
                "eval_decision": ve,
                "concordam": agreed,
                "primary_ms": r_p.duracao_ms,
                "eval_ms": r_e.duracao_ms,
            }
        )

    agreement_pct = round(100.0 * agreements / comparable, 2) if comparable else 0.0
    return {
        "tipo_reconciliacao": tipo_reconciliacao,
        "tarefa": task,
        "primary_model": m_primary,
        "eval_model": m_eval,
        "amostra": len(rows),
        "comparaveis": comparable,
        "concordancias": agreements,
        "taxa_concordancia_pct": agreement_pct,
        "latencia_media_ms": {
            m_primary: round(sum(lat_primary) / len(lat_primary), 1) if lat_primary else 0.0,
            m_eval: round(sum(lat_eval) / len(lat_eval), 1) if lat_eval else 0.0,
        },
        "detalhes": comparisons,
    }
