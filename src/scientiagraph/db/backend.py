"""Adaptador Dual Backend transparente (SQLite local + PostgreSQL/Supabase em nuvem).

Permite que toda a camada Silver, Gold, Semântica e UI funcione de modo idêntico
tanto sobre SQLite (`data/scientiagraph.db`) quanto sobre PostgreSQL (`postgresql://...`),
traduzindo automaticamente placeholders (`?` -> `%s`), cláusulas `INSERT OR IGNORE` /
`INSERT OR REPLACE` e expondo linhas compatíveis com `sqlite3.Row` (acesso por nome e índice).
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Iterator, Optional, Sequence


# Mapa de chave primária de cada tabela para traduzir `INSERT OR REPLACE` -> `ON CONFLICT DO UPDATE`
TABLE_PRIMARY_KEYS: dict[str, str] = {
    "execucao_pipeline": "run_id",
    "divergencia_metodologica": "div_id",
    "bronze_arquivo": "arquivo_id",
    "bronze_esquema_aba": "esquema_id",
    "bronze_registro_bruto": "bruto_id",
    "instituicao": "ins_id",
    "periodico": "per_id",
    "fasciculo": "fas_id",
    "artigo": "art_id",
    "registro_editorial_original": "reg_ed_id",
    "autor": "aut_id",
    "ocorrencia_autoria": "oco_id",
    "ocorrencia_instituicao": "oco_ins_id",
    "categoria_tematica": "cat_id",
    "termo_autoridade": "termo_aut_id",
    "palavra_chave": "pal_id",
    "termo_titulo": "ter_id",
    "achado_validacao": "achado_id",
    "candidato_reconciliacao": "cand_id",
    "decisao_curadoria": "decisao_id",
    "historico_openrefine": "or_id",
    "cache_semantico_llm": "cache_hash",
    "cache_reconciliacao_externa": "cache_hash",
    "esquema_periodizacao": "esquema_id",
    "gold_presenca": "presenca_id",
    "gold_movimentacao": "mov_id",
    "gold_jaccard": "jac_id",
    "gold_layout_no": "layout_id",
    "gold_hipotese_abdutiva": "hip_id",
}

_INSERT_OR_IGNORE_RE = re.compile(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", re.IGNORECASE)
_INSERT_OR_REPLACE_RE = re.compile(
    r"^\s*INSERT\s+OR\s+REPLACE\s+INTO\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(([^)]+)\)",
    re.IGNORECASE | re.DOTALL,
)


def is_postgres_url(target: Any) -> bool:
    if not isinstance(target, str):
        return False
    low = target.strip().lower()
    return low.startswith("postgresql://") or low.startswith("postgres://")


def _replace_qmark_placeholders(sql: str) -> str:
    """Converte `?` -> `%s` fora de literais de string simples `'...'` e escapa `%` literal."""
    out: list[str] = []
    in_single = False
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_single and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_single = not in_single
        elif ch == "?" and not in_single:
            out.append("%s")
        elif ch == "%":
            out.append("%%")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def translate_sql_for_postgres(sql: str) -> Optional[str]:
    """Traduz uma instrução SQL no estilo SQLite do ScientiaGraph para PostgreSQL padrão.
    Retorna `None` para comandos exclusivos do SQLite (como `PRAGMA`)."""
    stripped = sql.strip()
    if not stripped:
        return None
    if stripped.upper().startswith("PRAGMA "):
        return None

    # INSERT OR IGNORE INTO ... -> INSERT INTO ... ON CONFLICT DO NOTHING
    if _INSERT_OR_IGNORE_RE.match(stripped):
        body = _INSERT_OR_IGNORE_RE.sub("INSERT INTO", stripped, count=1).rstrip(";")
        if "ON CONFLICT" not in body.upper():
            body = f"{body} ON CONFLICT DO NOTHING"
        return _replace_qmark_placeholders(body)

    # INSERT OR REPLACE INTO tbl (c1, c2, ...) VALUES (...) -> ON CONFLICT (pk) DO UPDATE SET ...
    m_rep = _INSERT_OR_REPLACE_RE.match(stripped)
    if m_rep:
        tbl = m_rep.group(1).lower()
        cols = [c.strip() for c in m_rep.group(2).split(",") if c.strip()]
        pk = TABLE_PRIMARY_KEYS.get(tbl, cols[0])
        body = re.sub(r"^\s*INSERT\s+OR\s+REPLACE\s+INTO\b", "INSERT INTO", stripped, count=1, flags=re.IGNORECASE).rstrip(";")
        update_cols = [c for c in cols if c.lower() != pk.lower()]
        if update_cols:
            set_clause = ", ".join(f"{c} = excluded.{c}" for c in update_cols)
            body = f"{body} ON CONFLICT ({pk}) DO UPDATE SET {set_clause}"
        else:
            body = f"{body} ON CONFLICT ({pk}) DO NOTHING"
        return _replace_qmark_placeholders(body)

    return _replace_qmark_placeholders(stripped)


class DualRow:
    """Linha compatível com `sqlite3.Row`: suporta `row['col']`, `row[0]`, `dict(row)` e `.keys()`."""

    __slots__ = ("_keys", "_values", "_index")

    def __init__(self, keys: Sequence[str], values: Sequence[Any]) -> None:
        self._keys = tuple(keys)
        self._values = tuple(values)
        self._index = {k: i for i, k in enumerate(self._keys)}

    def keys(self) -> tuple[str, ...]:
        return self._keys

    def __getitem__(self, key: str | int | slice) -> Any:
        if isinstance(key, str):
            return self._values[self._index[key]]
        return self._values[key]

    def __iter__(self) -> Iterator[Any]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __contains__(self, key: object) -> bool:
        return key in self._index

    def __repr__(self) -> str:
        return f"DualRow({dict(zip(self._keys, self._values))!r})"


class _DualCursor:
    def __init__(self, raw_cursor: Any, *, noop: bool = False) -> None:
        self._cur = raw_cursor
        self._noop = noop

    @property
    def rowcount(self) -> int:
        return 0 if self._noop else int(self._cur.rowcount)

    def _wrap(self, raw_row: Any) -> Optional[DualRow]:
        if raw_row is None:
            return None
        cols = [d.name if hasattr(d, "name") else d[0] for d in (self._cur.description or [])]
        return DualRow(cols, raw_row)

    def fetchone(self) -> Optional[DualRow]:
        if self._noop:
            return None
        return self._wrap(self._cur.fetchone())

    def fetchall(self) -> list[DualRow]:
        if self._noop:
            return []
        cols = [d.name if hasattr(d, "name") else d[0] for d in (self._cur.description or [])]
        return [DualRow(cols, r) for r in self._cur.fetchall()]


class PostgresCompatConnection:
    """Wrapper fino sobre `psycopg.Connection` com API idêntica a `sqlite3.Connection`."""

    backend_name: str = "postgres"

    def __init__(self, raw_conn: Any) -> None:
        self._raw = raw_conn

    def execute(self, sql: str, params: Sequence[Any] = ()) -> _DualCursor:
        pg_sql = translate_sql_for_postgres(sql)
        if pg_sql is None:
            return _DualCursor(None, noop=True)
        cur = self._raw.cursor()
        if params:
            cur.execute(pg_sql, tuple(params))
        else:
            cur.execute(pg_sql)
        return _DualCursor(cur)

    def executemany(self, sql: str, seq_of_params: Iterable[Sequence[Any]]) -> _DualCursor:
        pg_sql = translate_sql_for_postgres(sql)
        if pg_sql is None:
            return _DualCursor(None, noop=True)
        cur = self._raw.cursor()
        cur.executemany(pg_sql, [tuple(p) for p in seq_of_params])
        return _DualCursor(cur)

    def executescript(self, script_sql: str) -> None:
        with self._raw.cursor() as cur:
            cur.execute(script_sql)

    def commit(self) -> None:
        self._raw.commit()

    def rollback(self) -> None:
        self._raw.rollback()

    def close(self) -> None:
        self._raw.close()


def connect_postgres(pg_url: str) -> PostgresCompatConnection:
    """Abre conexão PostgreSQL via `psycopg` (v3) com SSL adequado para Supabase/Neon."""
    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError(
            "Driver PostgreSQL `psycopg` não instalado. Execute: pip install 'psycopg[binary]'"
        ) from exc

    url = pg_url.strip()
    if "sslmode=" not in url.lower() and "localhost" not in url.lower() and "127.0.0.1" not in url.lower():
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}sslmode=require"
    raw = psycopg.connect(url)
    return PostgresCompatConnection(raw)


def table_exists(conn: Any, table_name: str) -> bool:
    """Verifica existência de tabela de forma portável entre SQLite e PostgreSQL."""
    if getattr(conn, "backend_name", "sqlite") == "postgres":
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM information_schema.tables WHERE table_schema = 'public' AND table_name = ?",
            (table_name,),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table_name,),
        ).fetchone()
    return bool(row and int(row[0]) > 0)
