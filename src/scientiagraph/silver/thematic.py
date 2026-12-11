"""Helpers puros de curadoria temática (Vocabulário Controlado TBCI / Camada Silver)."""

from __future__ import annotations

import sqlite3
import uuid
from typing import Any, Optional

from scientiagraph.db.connection import utc_now_iso
from scientiagraph.silver.curation import record_curation_decision


def create_thematic_category(
    conn: Any,
    rotulo: str,
    definicao: str,
    responsavel: str = "pesquisador",
    vocabulario_versao: str = "v1",
) -> str:
    """Cria uma nova categoria temática no vocabulário controlado e registra log em decisao_curadoria."""
    rotulo_clean = rotulo.strip()
    if len(rotulo_clean) < 3:
        raise ValueError("O rótulo da categoria temática deve ter pelo menos 3 caracteres.")

    existing = conn.execute(
        "SELECT cat_id FROM categoria_tematica WHERE lower(rotulo) = lower(?)",
        (rotulo_clean,),
    ).fetchone()
    if existing:
        raise ValueError(f"Já existe uma categoria com o rótulo '{rotulo_clean}' ({existing['cat_id']}).")

    cat_id = f"CAT-{uuid.uuid4().hex[:8].upper()}"
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO categoria_tematica (
            cat_id, rotulo, definicao, vocabulario_versao, ativa, aprovada_por, aprovada_em, created_at
        ) VALUES (?, ?, ?, ?, 1, ?, ?, ?)
        """,
        (cat_id, rotulo_clean, definicao.strip() or None, vocabulario_versao, responsavel, now, now),
    )
    record_curation_decision(
        conn,
        entidade_tipo="categoria_tematica",
        entidade_id=cat_id,
        acao="criar_categoria_tematica",
        estado_anterior={},
        estado_novo={"cat_id": cat_id, "rotulo": rotulo_clean, "vocabulario_versao": vocabulario_versao},
        justificativa=f"Criação de categoria no vocabulário controlado: {rotulo_clean}",
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    conn.commit()
    return cat_id


def assign_term_category(
    conn: Any,
    termo_aut_id: str,
    cat_id: Optional[str],
    responsavel: str,
    justificativa: str,
) -> str:
    """Associa um termo de autoridade a uma categoria temática (e propaga a palavra_chave) com log reversível."""
    row = conn.execute(
        "SELECT termo_aut_id, termo_normalizado, cat_id, status_curadoria FROM termo_autoridade WHERE termo_aut_id = ?",
        (termo_aut_id,),
    ).fetchone()
    if not row:
        raise ValueError(f"Termo de autoridade '{termo_aut_id}' não encontrado.")

    now = utc_now_iso()
    prev_state = {"cat_id": row["cat_id"], "status_curadoria": row["status_curadoria"]}
    new_status = "aprovado" if cat_id else "pendente"
    new_state = {"cat_id": cat_id, "status_curadoria": new_status}

    conn.execute(
        """
        UPDATE termo_autoridade
        SET cat_id = ?, status_curadoria = ?, revisado_por = ?, revisado_em = ?
        WHERE termo_aut_id = ?
        """,
        (cat_id, new_status, responsavel, now, termo_aut_id),
    )
    conn.execute(
        "UPDATE palavra_chave SET cat_id = ? WHERE termo_aut_id = ?",
        (cat_id, termo_aut_id),
    )
    dec_id = record_curation_decision(
        conn,
        entidade_tipo="termo_autoridade",
        entidade_id=termo_aut_id,
        acao="classificar_termo_categoria",
        estado_anterior=prev_state,
        estado_novo=new_state,
        justificativa=justificativa.strip() or "Classificação temática humana",
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    conn.commit()
    return dec_id
