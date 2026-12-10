"""Motor de curadoria reversível, registro de decisões metodológicas e pacote de validação humana."""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Optional

import openpyxl
from openpyxl.styles import Font, PatternFill

from scientiagraph.db.connection import utc_now_iso


def record_methodological_decision(
    conn: sqlite3.Connection,
    codigo: str,
    decisao: str,
    responsavel: str = "pesquisador",
    status: str = "decidida_pesquisador",
) -> None:
    """Registra formalmente a decisão do pesquisador sobre uma divergência metodológica."""
    now = utc_now_iso()
    cur = conn.execute(
        """
        UPDATE divergencia_metodologica
        SET status = ?, decisao_pesquisador = ?, decidido_por = ?, decidido_em = ?
        WHERE codigo = ?
        """,
        (status, decisao, responsavel, now, codigo),
    )
    if cur.rowcount == 0:
        raise ValueError(f"Divergência '{codigo}' não encontrada em divergencia_metodologica.")
    conn.commit()


def record_curation_decision(
    conn: sqlite3.Connection,
    *,
    entidade_tipo: str,
    entidade_id: str,
    acao: str,
    estado_anterior: dict[str, Any],
    estado_novo: dict[str, Any],
    justificativa: str,
    responsavel: str,
    origem: str = "humano",
    cand_id: Optional[str] = None,
    evidencia_fonte: Optional[str] = None,
    commit: bool = True,
) -> str:
    """Grava evento imutável de curadoria em decisao_curadoria para rastreabilidade e reversão."""
    decisao_id = f"DEC-{uuid.uuid4().hex[:12]}"
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO decisao_curadoria (
            decisao_id, cand_id, entidade_tipo, entidade_id, acao,
            estado_anterior_json, estado_novo_json, justificativa,
            evidencia_fonte, responsavel, origem, revertida, decidido_em
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
        """,
        (
            decisao_id,
            cand_id,
            entidade_tipo,
            entidade_id,
            acao,
            json.dumps(estado_anterior, ensure_ascii=False, sort_keys=True),
            json.dumps(estado_novo, ensure_ascii=False, sort_keys=True),
            justificativa,
            evidencia_fonte,
            responsavel,
            origem,
            now,
        ),
    )
    if commit:
        conn.commit()
    return decisao_id


def apply_candidate_decision(
    conn: sqlite3.Connection,
    cand_id: str,
    novo_status: str,
    justificativa: str,
    responsavel: str,
    evidencia_fonte: Optional[str] = None,
    origem: str = "humano",
) -> str:
    """Aprova, rejeita ou adia um candidato de reconciliação, aplicando efeitos rastreáveis."""
    if novo_status not in ("aprovado", "rejeitado", "adiado"):
        raise ValueError(f"Status inválido para decisão: {novo_status}")

    row = conn.execute(
        "SELECT * FROM candidato_reconciliacao WHERE cand_id = ?",
        (cand_id,),
    ).fetchone()
    if not row:
        raise ValueError(f"Candidato '{cand_id}' não encontrado.")

    now = utc_now_iso()
    prev_state: dict[str, Any] = {"cand_status": row["status"]}
    new_state: dict[str, Any] = {"cand_status": novo_status}

    tipo = row["tipo_reconciliacao"]
    a_id = row["entidade_a_id"]
    b_id = row["entidade_b_id"]

    # Aplica efeito estrutural controlado quando aprovado
    if novo_status == "aprovado":
        if tipo == "desambiguacao_autor":
            # Mescla autor b_id -> a_id (mantém ambos na tabela autor, b_id marcado 'mesclado' e ativo=0)
            ocos_b = [
                r["oco_id"]
                for r in conn.execute(
                    "SELECT oco_id FROM ocorrencia_autoria WHERE aut_id = ?", (b_id,)
                ).fetchall()
            ]
            aut_b = conn.execute("SELECT status_curadoria, ativo FROM autor WHERE aut_id = ?", (b_id,)).fetchone()
            prev_state["merged_from_aut_id"] = b_id
            prev_state["merged_into_aut_id"] = a_id
            prev_state["reassigned_oco_ids"] = ocos_b
            prev_state["aut_b_prev"] = dict(aut_b) if aut_b else None

            if ocos_b:
                conn.executemany(
                    "UPDATE ocorrencia_autoria SET aut_id = ? WHERE oco_id = ?",
                    [(a_id, oid) for oid in ocos_b],
                )
            if aut_b:
                conn.execute(
                    "UPDATE autor SET status_curadoria = 'mesclado', ativo = 0, revisado_por = ?, revisado_em = ?, updated_at = ? WHERE aut_id = ?",
                    (responsavel, now, now, b_id),
                )
            conn.execute(
                "UPDATE autor SET status_curadoria = 'aprovado', revisado_por = ?, revisado_em = ?, updated_at = ? WHERE aut_id = ?",
                (responsavel, now, now, a_id),
            )
            new_state["merged_into_aut_id"] = a_id
            new_state["reassigned_count"] = len(ocos_b)

        elif tipo == "reconciliacao_instituicao":
            oco_ins_b = [
                r["oco_ins_id"]
                for r in conn.execute(
                    "SELECT oco_ins_id FROM ocorrencia_instituicao WHERE ins_id = ?", (b_id,)
                ).fetchall()
            ]
            ins_b = conn.execute("SELECT status_curadoria, ativo FROM instituicao WHERE ins_id = ?", (b_id,)).fetchone()
            prev_state["merged_from_ins_id"] = b_id
            prev_state["merged_into_ins_id"] = a_id
            prev_state["reassigned_oco_ins_ids"] = oco_ins_b
            prev_state["ins_b_prev"] = dict(ins_b) if ins_b else None

            if oco_ins_b:
                conn.executemany(
                    "UPDATE ocorrencia_instituicao SET ins_id = ?, metodo_reconciliacao = 'curadoria_humana', origem_camada = 'normalizado' WHERE oco_ins_id = ?",
                    [(a_id, oiid) for oiid in oco_ins_b],
                )
            if ins_b:
                conn.execute(
                    "UPDATE instituicao SET status_curadoria = 'mesclado', ativo = 0, revisado_por = ?, revisado_em = ?, updated_at = ? WHERE ins_id = ?",
                    (responsavel, now, now, b_id),
                )
            new_state["merged_into_ins_id"] = a_id
            new_state["reassigned_count"] = len(oco_ins_b)

        elif tipo == "duplicata_artigo":
            # Preserva registro_editorial_original integralmente; apenas marca b_id como inelegível/duplicado
            art_b = conn.execute(
                "SELECT elegivel_flag, em_revisao_duplicata FROM artigo WHERE art_id = ?", (b_id,)
            ).fetchone()
            prev_state["art_b_prev"] = dict(art_b) if art_b else None
            conn.execute(
                "UPDATE artigo SET elegivel_flag = 0, em_revisao_duplicata = 0, updated_at = ? WHERE art_id = ?",
                (now, b_id),
            )
            conn.execute(
                "UPDATE artigo SET em_revisao_duplicata = 0, updated_at = ? WHERE art_id = ?",
                (now, a_id),
            )
            new_state["canonical_art_id"] = a_id
            new_state["superseded_art_id"] = b_id

    elif novo_status == "rejeitado" and tipo == "duplicata_artigo":
        prev_state["art_a_rev"] = 1
        prev_state["art_b_rev"] = 1
        # Só limpa em_revisao_duplicata se não houver outros candidatos pendentes envolvendo o artigo
        conn.execute(
            "UPDATE candidato_reconciliacao SET status = 'rejeitado', updated_at = ? WHERE cand_id = ?",
            (now, cand_id),
        )
        for aid in (a_id, b_id):
            rem = conn.execute(
                """
                SELECT COUNT(*) FROM candidato_reconciliacao
                WHERE tipo_reconciliacao = 'duplicata_artigo' AND status = 'pendente'
                  AND (entidade_a_id = ? OR entidade_b_id = ?)
                """,
                (aid, aid),
            ).fetchone()[0]
            if rem == 0:
                conn.execute("UPDATE artigo SET em_revisao_duplicata = 0, updated_at = ? WHERE art_id = ?", (now, aid))

    conn.execute(
        "UPDATE candidato_reconciliacao SET status = ?, updated_at = ? WHERE cand_id = ?",
        (novo_status, now, cand_id),
    )

    dec_id = record_curation_decision(
        conn,
        cand_id=cand_id,
        entidade_tipo=tipo,
        entidade_id=f"{a_id}::{b_id}",
        acao=f"candidato_{novo_status}",
        estado_anterior=prev_state,
        estado_novo=new_state,
        justificativa=justificativa,
        evidencia_fonte=evidencia_fonte,
        responsavel=responsavel,
        origem=origem,
        commit=False,
    )
    conn.commit()
    return dec_id


def revert_curation_decision(
    conn: sqlite3.Connection,
    decisao_id: str,
    justificativa: str,
    responsavel: str,
) -> str:
    """Reverte integralmente uma decisão de curadoria anterior (Princípio 9)."""
    row = conn.execute(
        "SELECT * FROM decisao_curadoria WHERE decisao_id = ?",
        (decisao_id,),
    ).fetchone()
    if not row:
        raise ValueError(f"Decisão '{decisao_id}' não encontrada.")
    if row["revertida"] == 1:
        raise ValueError(f"Decisão '{decisao_id}' já foi revertida anteriormente.")

    now = utc_now_iso()
    prev_state = json.loads(row["estado_anterior_json"])
    new_state = json.loads(row["estado_novo_json"])
    cand_id = row["cand_id"]
    tipo = row["entidade_tipo"]

    # Restaura estado estrutural exato
    if tipo == "desambiguacao_autor" and "reassigned_oco_ids" in prev_state:
        b_id = prev_state["merged_from_aut_id"]
        ocos_b = prev_state["reassigned_oco_ids"]
        if ocos_b:
            conn.executemany(
                "UPDATE ocorrencia_autoria SET aut_id = ? WHERE oco_id = ?",
                [(b_id, oid) for oid in ocos_b],
            )
        aut_b_prev = prev_state.get("aut_b_prev") or {"status_curadoria": "pendente", "ativo": 1}
        conn.execute(
            "UPDATE autor SET status_curadoria = ?, ativo = ?, updated_at = ? WHERE aut_id = ?",
            (aut_b_prev["status_curadoria"], aut_b_prev["ativo"], now, b_id),
        )

    elif tipo == "reconciliacao_instituicao" and "reassigned_oco_ins_ids" in prev_state:
        b_id = prev_state["merged_from_ins_id"]
        oco_ins_b = prev_state["reassigned_oco_ins_ids"]
        if oco_ins_b:
            conn.executemany(
                "UPDATE ocorrencia_instituicao SET ins_id = ? WHERE oco_ins_id = ?",
                [(b_id, oiid) for oiid in oco_ins_b],
            )
        ins_b_prev = prev_state.get("ins_b_prev") or {"status_curadoria": "pendente", "ativo": 1}
        conn.execute(
            "UPDATE instituicao SET status_curadoria = ?, ativo = ?, updated_at = ? WHERE ins_id = ?",
            (ins_b_prev["status_curadoria"], ins_b_prev["ativo"], now, b_id),
        )

    elif tipo == "duplicata_artigo" and "superseded_art_id" in new_state:
        b_id = new_state["superseded_art_id"]
        a_id = new_state["canonical_art_id"]
        art_b_prev = prev_state.get("art_b_prev") or {"elegivel_flag": 1, "em_revisao_duplicata": 1}
        conn.execute(
            "UPDATE artigo SET elegivel_flag = ?, em_revisao_duplicata = ?, updated_at = ? WHERE art_id = ?",
            (art_b_prev["elegivel_flag"], art_b_prev["em_revisao_duplicata"], now, b_id),
        )
        conn.execute(
            "UPDATE artigo SET em_revisao_duplicata = 1, updated_at = ? WHERE art_id = ?",
            (now, a_id),
        )

    elif tipo == "instituicao_cluster" and "canonical_prev" in prev_state:
        cp = prev_state["canonical_prev"]
        conn.execute(
            """
            UPDATE instituicao
            SET nome_canonico = ?, sigla = ?, ror_id = ?, pais = ?, status_curadoria = ?, updated_at = ?
            WHERE ins_id = ?
            """,
            (cp["nome_canonico"], cp["sigla"], cp["ror_id"], cp["pais"], cp["status_curadoria"], now, cp["ins_id"]),
        )
        for m in prev_state.get("merged_items", []):
            conn.execute(
                "UPDATE instituicao SET status_curadoria = ?, ativo = ?, updated_at = ? WHERE ins_id = ?",
                (m["status_curadoria"], m["ativo"], now, m["ins_id"]),
            )
            if m.get("reassigned_oco_ins_ids"):
                conn.executemany(
                    "UPDATE ocorrencia_instituicao SET ins_id = ?, afiliacao_normalizada = ? WHERE oco_ins_id = ?",
                    [(m["ins_id"], m["nome_canonico"], oid) for oid in m["reassigned_oco_ins_ids"]],
                )

    elif tipo == "termo_cluster" and "canonical_prev" in prev_state:
        cp = prev_state["canonical_prev"]
        conn.execute(
            "UPDATE termo_autoridade SET termo_normalizado = ?, status_curadoria = ? WHERE termo_aut_id = ?",
            (cp["termo_normalizado"], cp["status_curadoria"], cp["termo_aut_id"]),
        )
        for m in prev_state.get("merged_items", []):
            conn.execute(
                "UPDATE termo_autoridade SET status_curadoria = ? WHERE termo_aut_id = ?",
                (m["status_curadoria"], m["termo_aut_id"]),
            )
            if m.get("reassigned_pal_ids"):
                conn.executemany(
                    "UPDATE palavra_chave SET termo_aut_id = ?, termo_normalizado = ? WHERE pal_id = ?",
                    [(m["termo_aut_id"], m["termo_normalizado"], pid) for pid in m["reassigned_pal_ids"]],
                )

    elif tipo == "palavra_chave_split_lote" and "inserted_pal_ids" in new_state:
        conn.executemany(
            "DELETE FROM palavra_chave WHERE pal_id = ? AND extracao_metodo = 'batch_split_composto'",
            [(pid,) for pid in new_state["inserted_pal_ids"]],
        )
        for parent_id in prev_state.get("parent_pal_ids", []):
            conn.execute("UPDATE palavra_chave SET flag_termo_composto = 1 WHERE pal_id = ?", (parent_id,))
            conn.execute(
                "UPDATE achado_validacao SET status_resolucao = 'aberto' WHERE entidade_id = ? AND regra_codigo = 'VAL-012'",
                (parent_id,),
            )

    elif tipo == "secao_lote" and "items" in prev_state:
        for it in prev_state["items"]:
            conn.execute(
                "UPDATE artigo SET elegivel_flag = ?, updated_at = ? WHERE art_id = ?",
                (it["elegivel_flag"], now, it["art_id"]),
            )
            conn.execute(
                "UPDATE registro_editorial_original SET elegibilidade_status = ? WHERE reg_ed_id = ?",
                (it["elegibilidade_status"], it["reg_ed_id"]),
            )
            conn.execute(
                "UPDATE achado_validacao SET status_resolucao = 'aberto' WHERE entidade_id = ? AND regra_codigo = 'VAL-011'",
                (it["art_id"],),
            )

    elif tipo == "autor_tipografia_lote" and "items" in prev_state:
        for it in prev_state["items"]:
            conn.execute(
                "UPDATE autor SET nome_canonico = ?, updated_at = ? WHERE aut_id = ?",
                (it["nome_canonico"], now, it["aut_id"]),
            )

    elif tipo == "instituicao_ror" and "ins_id" in prev_state:
        conn.execute(
            """
            UPDATE instituicao
            SET nome_canonico = ?, sigla = ?, pais = ?, ror_id = ?, status_curadoria = ?, updated_at = ?
            WHERE ins_id = ?
            """,
            (
                prev_state["nome_canonico"],
                prev_state["sigla"],
                prev_state["pais"],
                prev_state["ror_id"],
                prev_state["status_curadoria"],
                now,
                prev_state["ins_id"],
            ),
        )

    elif tipo == "val008_orcid" and "cleared_prev" in prev_state:
        for cp in prev_state["cleared_prev"]:
            conn.execute(
                """
                UPDATE ocorrencia_autoria
                SET orcid_normalizado = ?, orcid_valido_iso7064 = ?
                WHERE oco_id = ?
                """,
                (cp["orcid_normalizado"], cp["orcid_valido_iso7064"], cp["oco_id"]),
            )
        conn.execute(
            "UPDATE achado_validacao SET status_resolucao = 'aberto' WHERE entidade_id = ? AND regra_codigo = 'VAL-008'",
            (prev_state["art_id"],),
        )

    elif tipo == "artigo_enriquecimento_externo" and "art_id" in prev_state:
        conn.execute(
            """
            UPDATE artigo
            SET doi_normalizado = ?, doi_fonte = ?, idioma_iso639_1 = ?, updated_at = ?
            WHERE art_id = ?
            """,
            (
                prev_state["doi_normalizado"],
                prev_state["doi_fonte"],
                prev_state["idioma_iso639_1"],
                now,
                prev_state["art_id"],
            ),
        )

    elif tipo == "artigo" and "elegivel_flag" in prev_state:
        conn.execute(
            "UPDATE artigo SET elegivel_flag = ?, updated_at = ? WHERE art_id = ?",
            (prev_state["elegivel_flag"], now, row["entidade_id"]),
        )
        if "elegibilidade_status" in prev_state:
            conn.execute(
                "UPDATE registro_editorial_original SET elegibilidade_status = ? WHERE art_id = ?",
                (prev_state["elegibilidade_status"], row["entidade_id"]),
            )

    if cand_id:
        conn.execute(
            "UPDATE candidato_reconciliacao SET status = 'revertido', updated_at = ? WHERE cand_id = ?",
            (now, cand_id),
        )

    revert_id = record_curation_decision(
        conn,
        cand_id=cand_id,
        entidade_tipo=tipo,
        entidade_id=row["entidade_id"],
        acao=f"reversao_de_{row['acao']}",
        estado_anterior=new_state,
        estado_novo=prev_state,
        justificativa=justificativa,
        evidencia_fonte=f"Reversão da decisão {decisao_id}",
        responsavel=responsavel,
        origem="humano",
        commit=False,
    )
    conn.execute(
        "UPDATE decisao_curadoria SET revertida = 1, revertida_por_decisao_id = ? WHERE decisao_id = ?",
        (revert_id, decisao_id),
    )
    conn.commit()
    return revert_id


def export_sprint1_human_review_package(
    conn: sqlite3.Connection,
    output_dir: Path,
) -> dict[str, Any]:
    """Exporta pacote estruturado (CSVs + XLSX) para validação humana das anomalias do Sprint 1."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Erros VAL-008 (ORCID duplicado no mesmo artigo)
    val008_rows = conn.execute(
        """
        SELECT v.achado_id, p.sigla, a.art_id, a.id_editorial_principal, a.ano,
               a.titulo_original, a.doi_original, a.url_artigo,
               v.valor_observado, v.mensagem
        FROM achado_validacao v
        JOIN artigo a ON a.art_id = v.entidade_id
        JOIN periodico p ON p.per_id = a.per_id
        WHERE v.regra_codigo = 'VAL-008' AND v.status_resolucao = 'aberto'
        ORDER BY p.sigla, a.id_editorial_principal
        """
    ).fetchall()

    orcid_items: list[dict[str, Any]] = []
    for r in val008_rows:
        orcid_val = (r["valor_observado"] or "").split("->")[0].strip()
        aut_rows = conn.execute(
            """
            SELECT oco_id, ordem, nome_original, afiliacao_original, orcid_original, fonte_orcid
            FROM ocorrencia_autoria
            WHERE art_id = ? AND orcid_normalizado = ?
            ORDER BY ordem
            """,
            (r["art_id"], orcid_val),
        ).fetchall()
        for au in aut_rows:
            orcid_items.append(
                {
                    "achado_id": r["achado_id"],
                    "periodico": r["sigla"],
                    "art_id": r["art_id"],
                    "id_editorial": r["id_editorial_principal"],
                    "ano": r["ano"],
                    "titulo": r["titulo_original"],
                    "url_artigo": r["url_artigo"],
                    "oco_id": au["oco_id"],
                    "ordem_autor": au["ordem"],
                    "nome_autor": au["nome_original"],
                    "afiliacao_original": au["afiliacao_original"],
                    "orcid_conflitante": orcid_val,
                    "url_orcid_publico": f"https://orcid.org/{orcid_val}",
                    "fonte_orcid": au["fonte_orcid"],
                    "decisao_revisor": "",
                    "orcid_corrigido": "",
                    "revisor": "",
                    "data_revisao": "",
                    "justificativa": "",
                }
            )

    # 2. Candidatos a duplicatas bibliográficas
    dup_rows = conn.execute(
        """
        SELECT cand_id, regra_disparo, score_deterministico, evidencias_json, status
        FROM candidato_reconciliacao
        WHERE tipo_reconciliacao = 'duplicata_artigo' AND status = 'pendente'
        ORDER BY score_deterministico DESC, regra_disparo, cand_id
        """
    ).fetchall()

    dup_items: list[dict[str, Any]] = []
    for r in dup_rows:
        ev = json.loads(r["evidencias_json"])
        a_id = ev["art_a"]["art_id"]
        b_id = ev["art_b"]["art_id"]
        art_a = conn.execute(
            "SELECT a.*, p.sigla FROM artigo a JOIN periodico p ON p.per_id = a.per_id WHERE a.art_id = ?", (a_id,)
        ).fetchone()
        art_b = conn.execute(
            "SELECT a.*, p.sigla FROM artigo a JOIN periodico p ON p.per_id = a.per_id WHERE a.art_id = ?", (b_id,)
        ).fetchone()
        dup_items.append(
            {
                "cand_id": r["cand_id"],
                "regra_disparo": r["regra_disparo"],
                "score": r["score_deterministico"],
                "periodico_a": art_a["sigla"] if art_a else "",
                "art_id_a": a_id,
                "id_editorial_a": art_a["id_editorial_principal"] if art_a else "",
                "ano_a": art_a["ano"] if art_a else "",
                "doi_a": art_a["doi_original"] if art_a else "",
                "titulo_a": art_a["titulo_original"] if art_a else "",
                "url_a": art_a["url_artigo"] if art_a else "",
                "periodico_b": art_b["sigla"] if art_b else "",
                "art_id_b": b_id,
                "id_editorial_b": art_b["id_editorial_principal"] if art_b else "",
                "ano_b": art_b["ano"] if art_b else "",
                "doi_b": art_b["doi_original"] if art_b else "",
                "titulo_b": art_b["titulo_original"] if art_b else "",
                "url_b": art_b["url_artigo"] if art_b else "",
                "decisao_revisor": "",  # aprovar_duplicata | rejeitar_distintos | adiar
                "art_id_canonico": "",
                "revisor": "",
                "data_revisao": "",
                "justificativa": "",
            }
        )

    # 3. Seções fronteiriças (VAL-011) agrupadas por (periódico, seção) + detalhe por artigo
    sec_summary = conn.execute(
        """
        SELECT p.sigla, a.secao_original, COUNT(*) AS n_artigos,
               MIN(a.ano) AS ano_min, MAX(a.ano) AS ano_max
        FROM registro_editorial_original r
        JOIN artigo a ON a.art_id = r.art_id
        JOIN periodico p ON p.per_id = a.per_id
        WHERE r.elegibilidade_status = 'revisao_humana'
        GROUP BY p.sigla, a.secao_original
        ORDER BY p.sigla, n_artigos DESC
        """
    ).fetchall()

    sec_items = [
        {
            "periodico": r["sigla"],
            "secao_original": r["secao_original"],
            "n_artigos": r["n_artigos"],
            "periodo_anos": f"{r['ano_min']}-{r['ano_max']}",
            "decisao_revisor": "",  # incluir_elegivel | excluir_inelegivel | revisar_item_a_item
            "revisor": "",
            "data_revisao": "",
            "justificativa": "",
        }
        for r in sec_summary
    ]

    # Grava CSVs (UTF-8 com BOM para abertura direta no Excel/OpenRefine)
    def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        if not rows:
            path.write_text("", encoding="utf-8-sig")
            return
        with path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    csv_orcid = output_dir / "revisao_orcid_duplicado.csv"
    csv_dups = output_dir / "revisao_duplicatas_artigos.csv"
    csv_secs = output_dir / "revisao_secoes_fronteiricas.csv"
    _write_csv(csv_orcid, orcid_items)
    _write_csv(csv_dups, dup_items)
    _write_csv(csv_secs, sec_items)

    # Grava XLSX consolidado
    xlsx_path = output_dir / "pacote_validacao_humana_sprint1.xlsx"
    wb = openpyxl.Workbook()
    ws_inst = wb.active
    ws_inst.title = "Instrucoes"
    ws_inst.append(["Pacote de Validação Humana — Anomalias do Sprint 1 (ScientiaGraph / PBL 3)"])
    ws_inst.append(["Gerado em (UTC)", utc_now_iso()])
    ws_inst.append(["Aba ORCID_Duplicado", "Conferir no registro público ORCID (url_orcid_publico) a qual autor pertence o identificador. Preencher decisao_revisor: manter_orcid | remover_orcid | corrigir_orcid."])
    ws_inst.append(["Aba Duplicatas_Artigos", "Avaliar pares com DOI igual ou título idêntico/similar. Preencher decisao_revisor: aprovado (duplicata real) | rejeitado (obras distintas) | adiar."])
    ws_inst.append(["Aba Secoes_Fronteiricas", "Decidir elegibilidade por seção fronteiriça. Preencher decisao_revisor: incluir_elegivel | excluir_inelegivel | revisar_item_a_item."])
    ws_inst.append(["Regra de auditoria", "Nenhuma anomalia foi alterada automaticamente. Após preenchimento, importe o arquivo pela CLI para gravar decisões reversíveis em decisao_curadoria."])

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    def _add_sheet(title: str, rows: list[dict[str, Any]]) -> None:
        ws = wb.create_sheet(title)
        if not rows:
            ws.append(["Nenhum item pendente"])
            return
        headers = list(rows[0].keys())
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
        for item in rows:
            ws.append([item[h] for h in headers])

    _add_sheet("ORCID_Duplicado", orcid_items)
    _add_sheet("Duplicatas_Artigos", dup_items)
    _add_sheet("Secoes_Fronteiricas", sec_items)
    wb.save(xlsx_path)

    return {
        "xlsx_path": str(xlsx_path.resolve()),
        "csv_orcid": str(csv_orcid.resolve()),
        "csv_duplicatas": str(csv_dups.resolve()),
        "csv_secoes": str(csv_secs.resolve()),
        "counts": {
            "orcid_conflitos_linhas": len(orcid_items),
            "duplicatas_pares": len(dup_items),
            "secoes_fronteiricas_grupos": len(sec_items),
        },
    }
