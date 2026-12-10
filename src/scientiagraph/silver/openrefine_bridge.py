"""Ponte bidirecional com o OpenRefine (exportação de CSVs, importação de histórico JSON e curadoria reversível)."""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Optional

from scientiagraph.db.connection import utc_now_iso
from scientiagraph.silver.curation import record_curation_decision


def export_openrefine_tables(conn: sqlite3.Connection, output_dir: Path) -> dict[str, Any]:
    """Exporta CSVs UTF-8-SIG com IDs internos estáveis prontos para projetos OpenRefine (Etapa 7)."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Autores (ocorrências + autor atual + ORCID)
    aut_rows = conn.execute(
        """
        SELECT o.oco_id, o.art_id, p.sigla AS periodico, a.ano, o.ordem,
               o.aut_id, au.nome_canonico AS autor_canonico_atual,
               au.desambiguacao_metodo, o.nome_original, o.nome_normalizado,
               o.orcid_original, o.orcid_normalizado, o.afiliacao_original
        FROM ocorrencia_autoria o
        JOIN artigo a ON a.art_id = o.art_id
        JOIN periodico p ON p.per_id = a.per_id
        LEFT JOIN autor au ON au.aut_id = o.aut_id
        ORDER BY p.sigla, a.ano, o.oco_id
        """
    ).fetchall()

    # 2. Instituições (segmentos de afiliação situados na ocorrência)
    ins_rows = conn.execute(
        """
        SELECT oi.oco_ins_id, oi.oco_id, o.art_id, p.sigla AS periodico, a.ano,
               oi.ordem_afiliacao, oi.ins_id, i.nome_canonico AS instituicao_canonica_atual,
               i.sigla AS sigla_atual, i.ror_id AS ror_id_atual,
               oi.afiliacao_segmento_original, oi.afiliacao_normalizada,
               oi.eh_vinculo_discente, oi.metodo_segmentacao
        FROM ocorrencia_instituicao oi
        JOIN ocorrencia_autoria o ON o.oco_id = oi.oco_id
        JOIN artigo a ON a.art_id = o.art_id
        JOIN periodico p ON p.per_id = a.per_id
        LEFT JOIN instituicao i ON i.ins_id = oi.ins_id
        ORDER BY p.sigla, a.ano, oi.oco_ins_id
        """
    ).fetchall()

    # 3. Palavras-chave (preservando originais e sinalizando compostos)
    kw_rows = conn.execute(
        """
        SELECT k.pal_id, k.art_id, p.sigla AS periodico, a.ano, k.ordem,
               k.termo_original, k.termo_normalizado, k.termo_aut_id,
               k.cat_id, k.idioma_declarado, k.idioma_iso639_1, k.flag_termo_composto
        FROM palavra_chave k
        JOIN artigo a ON a.art_id = k.art_id
        JOIN periodico p ON p.per_id = a.per_id
        ORDER BY p.sigla, a.ano, k.pal_id
        """
    ).fetchall()

    # 4. Artigos (para facetas de seção, elegibilidade, tipo documental, DOI, idioma e título no OpenRefine)
    art_rows = conn.execute(
        """
        SELECT a.art_id, p.sigla AS periodico, a.id_editorial_principal, a.ano,
               a.data_publicacao, a.secao_original,
               MIN(r.elegibilidade_status) AS elegibilidade_status,
               a.elegivel_flag, a.em_dossie, a.tipo_documental,
               a.titulo_original, a.titulo_normalizado, a.titulo_en,
               a.doi_original, a.doi_normalizado, a.idioma_original, a.idioma_iso639_1,
               a.n_autores_informado, a.n_autores_observado, a.url_artigo,
               a.status_validacao
        FROM artigo a
        JOIN periodico p ON p.per_id = a.per_id
        LEFT JOIN registro_editorial_original r ON r.art_id = a.art_id
        GROUP BY a.art_id, p.sigla
        ORDER BY p.sigla, a.ano, a.id_editorial_principal
        """
    ).fetchall()

    def _dump(path: Path, rows: list[sqlite3.Row], extra_cols: list[str]) -> int:
        if not rows:
            path.write_text("", encoding="utf-8-sig")
            return 0
        fields = list(rows[0].keys()) + extra_cols
        with path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            for r in rows:
                d = dict(r)
                for col in extra_cols:
                    d[col] = ""
                writer.writerow(d)
        return len(rows)

    p_aut = output_dir / "openrefine_autores.csv"
    p_ins = output_dir / "openrefine_instituicoes.csv"
    p_kw = output_dir / "openrefine_palavras_chave.csv"
    p_art = output_dir / "openrefine_artigos.csv"

    n_aut = _dump(p_aut, aut_rows, ["aut_id_curado", "nome_canonico_curado", "justificativa_openrefine"])
    n_ins = _dump(p_ins, ins_rows, ["nome_instituicao_curado", "sigla_curada", "ror_id_curado", "justificativa_openrefine"])
    n_kw = _dump(p_kw, kw_rows, ["termo_normalizado_curado", "cat_id_curada", "justificativa_openrefine"])
    n_art = _dump(p_art, art_rows, ["secao_curada", "tipo_documental_curado", "elegivel_curado", "justificativa_openrefine"])

    return {
        "output_dir": str(output_dir.resolve()),
        "files": {
            "artigos": {"path": str(p_art.resolve()), "rows": n_art},
            "autores": {"path": str(p_aut.resolve()), "rows": n_aut},
            "instituicoes": {"path": str(p_ins.resolve()), "rows": n_ins},
            "palavras_chave": {"path": str(p_kw.resolve()), "rows": n_kw},
        },
    }


def import_openrefine_history(
    conn: sqlite3.Connection,
    projeto_nome: str,
    alvo_entidade: str,
    json_path: Path,
    responsavel: str,
    notas: Optional[str] = None,
) -> dict[str, Any]:
    """Importa e versiona o histórico JSON de operações do OpenRefine (reprodutibilidade Etapa 7)."""
    if alvo_entidade not in ("autor", "instituicao", "palavra_chave", "categoria"):
        raise ValueError(f"Alvo OpenRefine inválido: {alvo_entidade}")

    raw_text = Path(json_path).read_text(encoding="utf-8-sig")
    parsed = json.loads(raw_text)
    if not isinstance(parsed, list):
        raise ValueError("Histórico JSON do OpenRefine deve ser uma lista de operações.")

    canonical_json = json.dumps(parsed, ensure_ascii=False, sort_keys=True)
    sha = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()
    now = utc_now_iso()

    existing = conn.execute(
        "SELECT or_id FROM historico_openrefine WHERE operacoes_sha256 = ?", (sha,)
    ).fetchone()
    if existing:
        return {
            "or_id": existing["or_id"],
            "operacoes_count": len(parsed),
            "sha256": sha,
            "already_imported": True,
        }

    or_id = f"ORH-{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT INTO historico_openrefine (
            or_id, projeto_nome, alvo_entidade, operacoes_json,
            operacoes_sha256, responsavel, importado_em, notas
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (or_id, projeto_nome, alvo_entidade, canonical_json, sha, responsavel, now, notas),
    )
    conn.commit()
    return {
        "or_id": or_id,
        "operacoes_count": len(parsed),
        "sha256": sha,
        "already_imported": False,
    }


def import_openrefine_institutions_csv(
    conn: sqlite3.Connection,
    csv_path: Path,
    responsavel: str,
) -> dict[str, Any]:
    """Importa reconciliações institucionais (nome curado, sigla, ROR) feitas no OpenRefine com log reversível."""
    now = utc_now_iso()
    updated = 0
    skipped = 0

    with Path(csv_path).open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            oco_ins_id = (row.get("oco_ins_id") or "").strip()
            nome_curado = (row.get("nome_instituicao_curado") or "").strip()
            sigla_curada = (row.get("sigla_curada") or "").strip() or None
            ror_curado = (row.get("ror_id_curado") or "").strip() or None
            just = (row.get("justificativa_openrefine") or "").strip() or "Reconciliação institucional via OpenRefine"

            if not oco_ins_id or not nome_curado:
                skipped += 1
                continue

            cur_row = conn.execute(
                "SELECT ins_id, afiliacao_normalizada FROM ocorrencia_instituicao WHERE oco_ins_id = ?",
                (oco_ins_id,),
            ).fetchone()
            if not cur_row:
                skipped += 1
                continue

            norm_key = hashlib.sha256(nome_curado.lower().strip().encode("utf-8")).hexdigest()[:12]
            new_ins_id = f"INS-OR-{norm_key}"

            conn.execute(
                """
                INSERT INTO instituicao (
                    ins_id, nome_canonico, sigla, ror_id,
                    status_curadoria, revisado_por, revisado_em, ativo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'aprovado', ?, ?, 1, ?, ?)
                ON CONFLICT(ins_id) DO UPDATE SET
                    nome_canonico = excluded.nome_canonico,
                    sigla = COALESCE(excluded.sigla, instituicao.sigla),
                    ror_id = COALESCE(excluded.ror_id, instituicao.ror_id),
                    status_curadoria = 'aprovado',
                    revisado_por = excluded.revisado_por,
                    revisado_em = excluded.revisado_em,
                    updated_at = excluded.updated_at
                """,
                (new_ins_id, nome_curado, sigla_curada, ror_curado, responsavel, now, now, now),
            )

            prev = {"ins_id": cur_row["ins_id"], "afiliacao_normalizada": cur_row["afiliacao_normalizada"]}
            new_state = {"ins_id": new_ins_id, "afiliacao_normalizada": nome_curado, "ror_id": ror_curado}

            conn.execute(
                """
                UPDATE ocorrencia_instituicao
                SET ins_id = ?, afiliacao_normalizada = ?, metodo_reconciliacao = 'openrefine',
                    origem_camada = 'normalizado', status_validacao = 'confirmado', validado_por = ?
                WHERE oco_ins_id = ?
                """,
                (new_ins_id, nome_curado, responsavel, oco_ins_id),
            )

            record_curation_decision(
                conn,
                entidade_tipo="ocorrencia_instituicao",
                entidade_id=oco_ins_id,
                acao="reconciliar_instituicao_openrefine",
                estado_anterior=prev,
                estado_novo=new_state,
                justificativa=just,
                evidencia_fonte=str(Path(csv_path).name),
                responsavel=responsavel,
                origem="openrefine",
                commit=False,
            )
            updated += 1

    conn.commit()
    return {"updated": updated, "skipped": skipped, "source_csv": str(Path(csv_path).resolve())}
