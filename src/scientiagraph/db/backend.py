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


def _replace_qmark_placeholders(sql: str, *, escape_percent: bool = True) -> str:
    """Converte `?` -> `%s` fora de literais de string simples `'...'` e escapa `%` quando há parâmetros."""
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
        elif ch == "%" and escape_percent:
            out.append("%%")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def translate_sql_for_postgres(sql: str, *, has_params: bool = True) -> Optional[str]:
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
        return _replace_qmark_placeholders(body, escape_percent=has_params)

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
        return _replace_qmark_placeholders(body, escape_percent=has_params)

    return _replace_qmark_placeholders(stripped, escape_percent=has_params)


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
    """Wrapper fino sobre `psycopg` (v3) ou `pg8000` (Python puro) com API idêntica a `sqlite3.Connection`."""

    backend_name: str = "postgres"

    def __init__(self, raw_conn: Any, driver_name: str = "psycopg") -> None:
        self._raw = raw_conn
        self.driver_name = driver_name

    def execute(self, sql: str, params: Sequence[Any] = ()) -> _DualCursor:
        has_p = bool(params)
        pg_sql = translate_sql_for_postgres(sql, has_params=has_p)
        if pg_sql is None:
            return _DualCursor(None, noop=True)
        cur = self._raw.cursor()
        if has_p:
            cur.execute(pg_sql, tuple(params))
        else:
            cur.execute(pg_sql)
        return _DualCursor(cur)

    def executemany(self, sql: str, seq_of_params: Iterable[Sequence[Any]]) -> _DualCursor:
        pg_sql = translate_sql_for_postgres(sql, has_params=True)
        if pg_sql is None:
            return _DualCursor(None, noop=True)
        rows = [tuple(p) for p in seq_of_params]
        cur = self._raw.cursor()
        if not rows:
            return _DualCursor(cur)

        # Otimização de rede (nuvem/WAN): transforma `INSERT INTO ... VALUES (%s, ...) [ON CONFLICT ...]`
        # em INSERT multi-linha de até 300 registros por round-trip (~50x mais rápido no pg8000 sobre Supabase).
        m_ins = re.match(
            r"^(INSERT\s+INTO\s+.+?\bVALUES\s*)\(([^()]+)\)(\s*(?:ON\s+CONFLICT\b[\s\S]*)?);?\s*$",
            pg_sql.strip(),
            flags=re.IGNORECASE,
        )
        if m_ins and len(rows) > 1:
            prefix, placeholders, suffix = m_ins.group(1), m_ins.group(2).strip(), m_ins.group(3)
            n_ph = placeholders.count("%s")
            if n_ph > 0 and all(len(r) == n_ph for r in rows):
                chunk_size = 300
                row_tpl = f"({placeholders})"
                for start in range(0, len(rows), chunk_size):
                    chunk = rows[start : start + chunk_size]
                    batch_sql = f"{prefix}{', '.join([row_tpl] * len(chunk))}{suffix}"
                    flat_params: list[Any] = []
                    for r in chunk:
                        flat_params.extend(r)
                    cur.execute(batch_sql, tuple(flat_params))
                return _DualCursor(cur)

        cur.executemany(pg_sql, rows)
        return _DualCursor(cur)

    def executescript(self, script_sql: str) -> None:
        cur = self._raw.cursor()
        try:
            if self.driver_name == "pg8000":
                # Divide instruções respeitando blocos DO $$ ... $$;
                stmts: list[str] = []
                buf: list[str] = []
                in_dollar = False
                for line in script_sql.splitlines():
                    st_line = line.strip()
                    if not st_line or st_line.startswith("--"):
                        continue
                    if "$$" in line:
                        count_dd = line.count("$$")
                        if count_dd % 2 == 1:
                            in_dollar = not in_dollar
                    buf.append(line)
                    if not in_dollar and st_line.endswith(";"):
                        stmts.append("\n".join(buf))
                        buf = []
                if buf:
                    stmts.append("\n".join(buf))
                for stmt in stmts:
                    cur.execute(stmt)
            else:
                cur.execute(script_sql)
        finally:
            cur.close()

    def commit(self) -> None:
        self._raw.commit()

    def rollback(self) -> None:
        self._raw.rollback()

    def close(self) -> None:
        self._raw.close()


def parse_postgres_url_safe(pg_url: str) -> dict[str, Any]:
    """Faz parsing seguro de URL PostgreSQL mesmo quando a senha contém `@`, `:` ou acentos."""
    import urllib.parse

    s = pg_url.strip().strip('"').strip("'").strip()
    if s.lower().startswith("postgresql://"):
        rest = s[len("postgresql://") :]
    elif s.lower().startswith("postgres://"):
        rest = s[len("postgres://") :]
    else:
        raise ValueError("URL PostgreSQL deve começar com postgresql:// ou postgres://")

    # Separa query string (?sslmode=require...)
    if "?" in rest:
        before_q, query_str = rest.split("?", 1)
    else:
        before_q, query_str = rest, ""

    # Separa authority / database pelo ÚLTIMO `/` antes da query (ou primeiro `/` após o último `@`)
    if "@" not in before_q:
        raise ValueError("URL PostgreSQL inválida: ausente separador '@' entre credenciais e host.")
    userinfo, host_and_db = before_q.rsplit("@", 1)

    if ":" in userinfo:
        user_raw, pass_raw = userinfo.split(":", 1)
    else:
        user_raw, pass_raw = userinfo, ""

    if "/" in host_and_db:
        hostport, dbname = host_and_db.split("/", 1)
    else:
        hostport, dbname = host_and_db, "postgres"

    if ":" in hostport:
        host, port_str = hostport.rsplit(":", 1)
        port = int(port_str)
    else:
        host, port = hostport, 5432

    user = urllib.parse.unquote(user_raw)
    password = urllib.parse.unquote(pass_raw)
    qs = dict(urllib.parse.parse_qsl(query_str))
    sslmode = qs.get("sslmode", "require" if host not in ("localhost", "127.0.0.1") else "disable").lower()
    use_ssl = sslmode != "disable"

    return {
        "user": user,
        "password": password,
        "host": host,
        "port": port,
        "database": dbname or "postgres",
        "ssl": use_ssl,
        "sslmode": sslmode,
    }


def connect_postgres(pg_url: str) -> PostgresCompatConnection:
    """Abre conexão PostgreSQL tentando `psycopg` (C/binary) com fallback automático para `pg8000` (Python puro)."""
    import ssl
    import urllib.parse

    cfg = parse_postgres_url_safe(pg_url)

    # 1. Tenta psycopg (v3) — preferido em Linux / Streamlit Cloud
    psycopg_err: Optional[Exception] = None
    try:
        import psycopg

        encoded_user = urllib.parse.quote(cfg["user"], safe="")
        encoded_pass = urllib.parse.quote(cfg["password"], safe="")
        ssl_q = "?sslmode=require" if cfg["ssl"] else ""
        safe_url = f"postgresql://{encoded_user}:{encoded_pass}@{cfg['host']}:{cfg['port']}/{cfg['database']}{ssl_q}"
        raw = psycopg.connect(safe_url)
        return PostgresCompatConnection(raw, driver_name="psycopg")
    except Exception as exc:
        psycopg_err = exc
        msg_low = str(exc).lower()
        if any(
            tok in msg_low
            for tok in ("ecircuitbreaker", "password authentication failed", "too many authentication failures")
        ):
            raise RuntimeError(
                "Falha de autenticação no PostgreSQL/Supabase (verifique a senha em SCIENTIAGRAPH_DATABASE_URL "
                "sem aspas nem colchetes, ou aguarde o desbloqueio do circuit breaker)."
            ) from exc

    # 2. Fallback 100% Python puro (pg8000) — imune a bloqueios de DLL e compatível com Python 3.14
    try:
        import pg8000.dbapi as pg8000

        pg8000.paramstyle = "format"
        ssl_ctx = None
        if cfg["ssl"]:
            ssl_ctx = ssl.create_default_context()
            # No PostgreSQL/libpq, `sslmode=require` exige criptografia TLS sem exigir CA privado do pooler Supabase
            if cfg.get("sslmode", "require") in ("require", "prefer", "allow"):
                ssl_ctx.check_hostname = False
                ssl_ctx.verify_mode = ssl.CERT_NONE
        raw = pg8000.connect(
            user=cfg["user"],
            password=cfg["password"],
            host=cfg["host"],
            port=cfg["port"],
            database=cfg["database"],
            ssl_context=ssl_ctx,
        )
        return PostgresCompatConnection(raw, driver_name="pg8000")
    except Exception as pg8_err:
        raise RuntimeError(
            f"Não foi possível conectar ao PostgreSQL. "
            f"psycopg: {psycopg_err} | pg8000: {pg8_err}. "
            f"Instale `pg8000` (Python puro, sem DLL) com: python -m pip install pg8000"
        ) from pg8_err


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
