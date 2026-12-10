"""Migrador bidirecional entre SQLite local e PostgreSQL (Supabase/Neon).

- `migrate_sqlite_to_postgres`: carrega todas as 29 tabelas em ordem topológica de chaves estrangeiras,
  tratando autorreferências (`bronze_arquivo`, `decisao_curadoria`) em 2 passagens.
  Quando a tabela destino está vazia, usa `COPY ... FROM STDIN` do `psycopg` v3 para alta velocidade.
- `export_postgres_to_sqlite`: gera snapshot local `.db` congelado para arquivamento do Bloco VI.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Callable, Optional

from scientiagraph.db.backend import connect_postgres, table_exists
from scientiagraph.db.connection import connect_db, init_db


# Ordem topológica respeitando todas as chaves estrangeiras das 29 tabelas
MIGRATION_TABLE_ORDER: list[str] = [
    "execucao_pipeline",
    "divergencia_metodologica",
    "bronze_arquivo",
    "bronze_esquema_aba",
    "bronze_registro_bruto",
    "instituicao",
    "periodico",
    "fasciculo",
    "artigo",
    "registro_editorial_original",
    "autor",
    "ocorrencia_autoria",
    "ocorrencia_instituicao",
    "categoria_tematica",
    "termo_autoridade",
    "palavra_chave",
    "termo_titulo",
    "achado_validacao",
    "candidato_reconciliacao",
    "decisao_curadoria",
    "historico_openrefine",
    "cache_semantico_llm",
    "cache_reconciliacao_externa",
    "esquema_periodizacao",
    "gold_presenca",
    "gold_movimentacao",
    "gold_jaccard",
    "gold_layout_no",
    "gold_hipotese_abdutiva",
]

# Colunas de FK autorreferenciais inseridas como NULL na 1ª passagem e restauradas na 2ª passagem
SELF_REF_COLUMNS: dict[str, tuple[str, list[str]]] = {
    "bronze_arquivo": ("arquivo_id", ["parent_zip_arquivo_id", "canonical_arquivo_id"]),
    "decisao_curadoria": ("decisao_id", ["revertida_por_decisao_id"]),
}


def _sqlite_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def migrate_sqlite_to_postgres(
    sqlite_path: Path,
    pg_url: str,
    *,
    include_bronze_raw: bool = True,
    batch_size: int = 1000,
    progress_cb: Optional[Callable[[str, int], None]] = None,
) -> dict[str, Any]:
    """Migra o banco SQLite local para PostgreSQL (Supabase/Neon) de forma idempotente."""
    src = connect_db(sqlite_path)
    dst = connect_postgres(pg_url)
    summary: dict[str, int] = {}

    try:
        if not table_exists(dst, "periodico"):
            init_db(dst, config=None)
        tables = [
            t for t in MIGRATION_TABLE_ORDER
            if (include_bronze_raw or t != "bronze_registro_bruto") and table_exists(src, t)
        ]

        for tbl in tables:
            cols = _sqlite_columns(src, tbl)
            col_list = ", ".join(cols)
            rows = src.execute(f"SELECT {col_list} FROM {tbl}").fetchall()
            if not rows:
                summary[tbl] = 0
                if progress_cb:
                    progress_cb(tbl, 0)
                continue

            # Prepara 2 passagens se a tabela possui FK autorreferencial
            self_ref = SELF_REF_COLUMNS.get(tbl)
            deferred_updates: list[tuple[Any, ...]] = []
            prepared_rows: list[tuple[Any, ...]] = []
            if self_ref:
                pk_col, ref_cols = self_ref
                pk_idx = cols.index(pk_col)
                ref_idxs = [cols.index(rc) for rc in ref_cols]
                for r in rows:
                    vals = list(r)
                    if any(vals[ri] is not None for ri in ref_idxs):
                        deferred_updates.append(tuple(vals[ri] for ri in ref_idxs) + (vals[pk_idx],))
                        for ri in ref_idxs:
                            vals[ri] = None
                    prepared_rows.append(tuple(vals))
            else:
                prepared_rows = [tuple(r) for r in rows]

            existing_cnt = int(dst.execute(f"SELECT COUNT(*) FROM public.{tbl}").fetchone()[0])
            if existing_cnt == 0 and getattr(dst, "driver_name", "psycopg") == "psycopg":
                # Carga ultra-rápida via COPY FROM STDIN (psycopg v3)
                with dst._raw.cursor() as cur:
                    with cur.copy(f"COPY public.{tbl} ({col_list}) FROM STDIN") as copy:
                        for pr in prepared_rows:
                            copy.write_row(pr)
                dst.commit()
            else:
                # Multi-row INSERT em lote (20x mais rápido que executemany linha-a-linha em pg8000 sobre nuvem!)
                ncols = len(cols)
                # Mantém abaixo do limite de 65535 parâmetros do protocolo Postgres
                chunk_rows = max(1, min(batch_size, 30000 // max(1, ncols)))
                single_ph = "(" + ", ".join(["%s"] * ncols) + ")"
                for start in range(0, len(prepared_rows), chunk_rows):
                    chunk = prepared_rows[start : start + chunk_rows]
                    values_sql = ", ".join([single_ph] * len(chunk))
                    flat_params = [v for row_t in chunk for v in row_t]
                    cur = dst._raw.cursor()
                    try:
                        cur.execute(
                            f"INSERT INTO public.{tbl} ({col_list}) VALUES {values_sql} ON CONFLICT DO NOTHING",
                            tuple(flat_params),
                        )
                    finally:
                        cur.close()
                    dst.commit()

            if self_ref and deferred_updates:
                pk_col, ref_cols = self_ref
                set_clause = ", ".join(f"{rc} = ?" for rc in ref_cols)
                dst.executemany(
                    f"UPDATE public.{tbl} SET {set_clause} WHERE {pk_col} = ?",
                    deferred_updates,
                )
                dst.commit()

            summary[tbl] = len(prepared_rows)
            if progress_cb:
                progress_cb(tbl, len(prepared_rows))

        return {
            "source_sqlite": str(Path(sqlite_path).resolve()),
            "include_bronze_raw": include_bronze_raw,
            "tables_migrated": len(summary),
            "total_rows": sum(summary.values()),
            "rows_by_table": summary,
        }
    finally:
        src.close()
        dst.close()


def export_postgres_to_sqlite(
    pg_url: str,
    sqlite_dest_path: Path,
    *,
    include_bronze_raw: bool = True,
    batch_size: int = 2000,
    progress_cb: Optional[Callable[[str, int], None]] = None,
) -> dict[str, Any]:
    """Exporta snapshot integral do PostgreSQL em nuvem para um banco SQLite local (Bloco VI)."""
    dest = Path(sqlite_dest_path)
    if dest.exists():
        dest.unlink()

    src = connect_postgres(pg_url)
    dst = connect_db(dest)
    summary: dict[str, int] = {}

    try:
        init_db(dst, config=None)
        dst.execute("PRAGMA foreign_keys = OFF;")
        tables = [
            t for t in MIGRATION_TABLE_ORDER
            if (include_bronze_raw or t != "bronze_registro_bruto") and table_exists(src, t)
        ]

        for tbl in tables:
            cols = _sqlite_columns(dst, tbl)
            col_list = ", ".join(cols)
            rows = src.execute(f"SELECT {col_list} FROM public.{tbl}").fetchall()
            if not rows:
                summary[tbl] = 0
                if progress_cb:
                    progress_cb(tbl, 0)
                continue

            placeholders = ", ".join(["?"] * len(cols))
            ins_sql = f"INSERT INTO {tbl} ({col_list}) VALUES ({placeholders})"
            tuples = [tuple(r) for r in rows]
            for start in range(0, len(tuples), batch_size):
                dst.executemany(ins_sql, tuples[start : start + batch_size])
            dst.commit()
            summary[tbl] = len(tuples)
            if progress_cb:
                progress_cb(tbl, len(tuples))

        dst.execute("PRAGMA foreign_keys = ON;")
        fk_errors = dst.execute("PRAGMA foreign_key_check;").fetchall()
        dst.commit()
        return {
            "dest_sqlite": str(dest.resolve()),
            "tables_exported": len(summary),
            "total_rows": sum(summary.values()),
            "foreign_key_violations": len(fk_errors),
            "rows_by_table": summary,
        }
    finally:
        src.close()
        dst.close()
