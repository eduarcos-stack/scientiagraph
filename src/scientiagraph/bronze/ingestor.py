"""Ingestão imutável na camada Bronze (inventário de arquivos, esquemas e registros brutos lossless)."""

from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import zipfile
from pathlib import Path
from typing import Any

import openpyxl

from scientiagraph.contracts import (
    BronzeIngestSummary,
    CompatibilityReport,
    DiscoveredFile,
    ScanResult,
)
from scientiagraph.db.connection import utc_now_iso


def _read_bytes(df: DiscoveredFile) -> bytes:
    if df.caminho_no_zip:
        with zipfile.ZipFile(df.caminho_absoluto, "r") as zf:
            return zf.read(df.caminho_no_zip)
    return Path(df.caminho_absoluto).read_bytes()


def _serialize_cell(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def make_bruto_id(arquivo_id: str, aba: str, linha: int) -> str:
    h = hashlib.sha256(f"{arquivo_id}::{aba}::{linha}".encode("utf-8")).hexdigest()[:16]
    return f"BRT-{h}"


def ingest_bronze(
    conn: sqlite3.Connection,
    run_id: str,
    scan_result: ScanResult,
    compat_report: CompatibilityReport,
    ingest_raw_rows: bool = True,
) -> BronzeIngestSummary:
    """Persiste inventário, esquemas e registros brutos na camada Bronze de forma idempotente."""
    now = utc_now_iso()
    files_registered = 0
    files_skipped_dup = 0

    # Garante inserção de ZIPs pais antes dos filhos para satisfazer FK parent_zip_arquivo_id
    ordered_files = sorted(
        scan_result.files,
        key=lambda f: (1 if f.parent_zip_arquivo_id else 0, f.caminho_relativo),
    )

    for df in ordered_files:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO bronze_arquivo (
                arquivo_id, run_id, caminho_relativo, caminho_absoluto, nome_arquivo,
                extensao, tamanho_bytes, sha256, parent_zip_arquivo_id, caminho_no_zip,
                papel_detectado, periodico_inferido, eh_duplicata_conteudo,
                canonical_arquivo_id, ingested_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                df.arquivo_id,
                run_id,
                df.caminho_relativo,
                df.caminho_absoluto,
                df.nome_arquivo,
                df.extensao,
                df.tamanho_bytes,
                df.sha256,
                df.parent_zip_arquivo_id,
                df.caminho_no_zip,
                df.papel_detectado,
                df.periodico_inferido,
                1 if df.eh_duplicata_conteudo else 0,
                df.canonical_arquivo_id,
                now,
            ),
        )
        if cur.rowcount > 0:
            files_registered += 1
        if df.eh_duplicata_conteudo:
            files_skipped_dup += 1

    schemas_registered = 0
    for sc in compat_report.sheets:
        cur = conn.execute(
            """
            INSERT OR REPLACE INTO bronze_esquema_aba (
                esquema_id, arquivo_id, aba_ou_tabela, papel_aba, n_linhas, n_colunas,
                colunas_json, mapeamento_json, colunas_nao_mapeadas_json,
                colunas_obrigatorias_faltantes_json, status_compatibilidade,
                observacoes, inspected_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sc.esquema_id,
                sc.arquivo_id,
                sc.aba_ou_tabela,
                sc.papel_aba,
                sc.n_linhas,
                sc.n_colunas,
                json.dumps(sc.colunas, ensure_ascii=False),
                json.dumps(sc.mapeamento_resolvido, ensure_ascii=False),
                json.dumps(sc.colunas_nao_mapeadas, ensure_ascii=False),
                json.dumps(sc.colunas_obrigatorias_faltantes, ensure_ascii=False),
                sc.status_compatibilidade,
                sc.observacoes,
                now,
            ),
        )
        if cur.rowcount > 0:
            schemas_registered += 1

    raw_inserted = 0
    raw_already = 0

    if ingest_raw_rows:
        principal_files = [
            df
            for df in ordered_files
            if df.papel_detectado == "planilha_principal"
            and df.extensao == ".xlsx"
            and not df.eh_duplicata_conteudo
        ]
        for df in principal_files:
            raw_bytes = _read_bytes(df)
            wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
            batch: list[tuple] = []
            for ws in wb.worksheets:
                rows_iter = ws.iter_rows(values_only=True)
                try:
                    header_row = next(rows_iter)
                except StopIteration:
                    continue
                headers = [
                    str(v).strip() if v is not None and str(v).strip() != "" else f"col_{i+1}"
                    for i, v in enumerate(header_row)
                ]
                for line_idx, row in enumerate(rows_iter, start=2):
                    if all(v is None or str(v).strip() == "" for v in row):
                        continue
                    payload = {
                        headers[i] if i < len(headers) else f"col_{i+1}": _serialize_cell(val)
                        for i, val in enumerate(row)
                    }
                    payload_json = json.dumps(payload, ensure_ascii=False, sort_keys=True)
                    row_sha = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
                    chave_origem = str(row[0]).strip() if row and row[0] is not None else None
                    bruto_id = make_bruto_id(df.arquivo_id, ws.title, line_idx)
                    batch.append(
                        (bruto_id, df.arquivo_id, ws.title, line_idx, chave_origem, payload_json, row_sha, now)
                    )
            wb.close()

            if batch:
                before = conn.execute(
                    "SELECT COUNT(*) FROM bronze_registro_bruto WHERE arquivo_id = ?",
                    (df.arquivo_id,),
                ).fetchone()[0]
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO bronze_registro_bruto (
                        bruto_id, arquivo_id, aba_ou_tabela, numero_linha,
                        chave_origem, payload_json, row_sha256, ingested_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    batch,
                )
                after = conn.execute(
                    "SELECT COUNT(*) FROM bronze_registro_bruto WHERE arquivo_id = ?",
                    (df.arquivo_id,),
                ).fetchone()[0]
                inserted_here = after - before
                raw_inserted += inserted_here
                raw_already += len(batch) - inserted_here

    conn.commit()
    return BronzeIngestSummary(
        run_id=run_id,
        files_registered=files_registered,
        files_skipped_duplicate=files_skipped_dup,
        schemas_registered=schemas_registered,
        raw_rows_inserted=raw_inserted,
        raw_rows_already_present=raw_already,
    )
