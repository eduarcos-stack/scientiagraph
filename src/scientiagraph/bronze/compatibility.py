"""Inspeção de esquemas e geração do relatório de compatibilidade (XLSX, CSV e JSON)."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Optional

import openpyxl

from scientiagraph.config import AppConfig, normalize_token
from scientiagraph.contracts import (
    CompatibilityReport,
    CompatibilityStatus,
    DiscoveredFile,
    ScanResult,
    SheetCompatibility,
)
from scientiagraph.db.connection import utc_now_iso


def _open_file_bytes(df: DiscoveredFile) -> bytes:
    if df.caminho_no_zip:
        with zipfile.ZipFile(df.caminho_absoluto, "r") as zf:
            return zf.read(df.caminho_no_zip)
    return Path(df.caminho_absoluto).read_bytes()


def _esquema_id(arquivo_id: str, sheet_name: str) -> str:
    h = hashlib.sha256(f"{arquivo_id}::{sheet_name}".encode("utf-8")).hexdigest()[:12]
    return f"ESQ-{h}"


def _evaluate_columns(
    sheet_role: Optional[str],
    raw_headers: list[str],
    config: AppConfig,
) -> tuple[dict[str, str], list[str], list[str], CompatibilityStatus, Optional[str]]:
    if sheet_role is None:
        return {}, raw_headers, [], "informativa", "Aba/tabela sem papel canônico mapeado."

    if sheet_role in ("leiame", "qualidade"):
        return {}, [], [], "informativa", f"Aba informativa ({sheet_role}); indicadores oficiais recalculados na camada Silver."

    mapping_cfg = config.mappings.sheets[sheet_role]
    resolved: dict[str, str] = {}
    unmapped: list[str] = []
    used_non_primary_alias = False

    for hdr in raw_headers:
        canon = mapping_cfg.resolve_column(hdr)
        if canon is None:
            unmapped.append(hdr)
        else:
            resolved[hdr] = canon
            primary_alias = mapping_cfg.columns[canon][0]
            if normalize_token(hdr) != normalize_token(primary_alias):
                used_non_primary_alias = True

    resolved_targets = set(resolved.values())
    missing_req = [req for req in mapping_cfg.required_fields if req not in resolved_targets]

    if missing_req:
        status: CompatibilityStatus = "incompativel"
        obs = f"Faltam campos obrigatórios para '{sheet_role}': {', '.join(missing_req)}."
    elif used_non_primary_alias or unmapped:
        status = "compativel_com_aliases"
        parts = []
        if used_non_primary_alias:
            parts.append("resolvido via aliases configuráveis")
        if unmapped:
            parts.append(f"{len(unmapped)} coluna(s) extra(s) preservada(s) em extras_json")
        obs = "; ".join(parts)
    else:
        status = "compativel"
        obs = None

    return resolved, unmapped, missing_req, status, obs


def inspect_compatibility(
    scan_result: ScanResult,
    config: AppConfig,
    include_duplicates: bool = False,
) -> CompatibilityReport:
    """Inspeciona esquemas das planilhas principais, CSVs tabulares e JSONs de configuração."""
    sheets_out: list[SheetCompatibility] = []
    warnings: list[str] = []
    inspected_file_ids: set[str] = set()
    incompatible_file_ids: set[str] = set()
    journals_detected: set[str] = set()

    target_roles = {"planilha_principal", "csv_tabela", "csv_consolidado", "config_json"}

    for df in scan_result.files:
        if df.papel_detectado not in target_roles:
            continue
        if df.eh_duplicata_conteudo and not include_duplicates:
            continue

        if df.periodico_inferido and df.papel_detectado in ("planilha_principal", "csv_tabela"):
            journals_detected.add(df.periodico_inferido)

        inspected_file_ids.add(df.arquivo_id)

        if df.extensao == ".xlsx":
            try:
                raw_bytes = _open_file_bytes(df)
                wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
                for ws in wb.worksheets:
                    rows = list(ws.iter_rows(values_only=True))
                    if not rows:
                        headers: list[str] = []
                        n_rows = 0
                    else:
                        headers = [str(v).strip() if v is not None else "" for v in rows[0]]
                        # Limpa colunas totalmente vazias no fim do cabeçalho
                        while headers and headers[-1] == "":
                            headers.pop()
                        n_rows = max(0, len(rows) - 1)

                    role = config.mappings.resolve_sheet_role(ws.title)
                    resolved, unmapped, missing_req, status, obs = _evaluate_columns(role, headers, config)
                    if status == "incompativel":
                        incompatible_file_ids.add(df.arquivo_id)

                    sheets_out.append(
                        SheetCompatibility(
                            esquema_id=_esquema_id(df.arquivo_id, ws.title),
                            arquivo_id=df.arquivo_id,
                            nome_arquivo=df.nome_arquivo,
                            caminho_relativo=df.caminho_relativo,
                            aba_ou_tabela=ws.title,
                            papel_aba=role,
                            n_linhas=n_rows,
                            n_colunas=len(headers),
                            colunas=headers,
                            mapeamento_resolvido=resolved,
                            colunas_nao_mapeadas=unmapped,
                            colunas_obrigatorias_faltantes=missing_req,
                            status_compatibilidade=status,
                            observacoes=obs,
                        )
                    )
                wb.close()
            except Exception as exc:
                incompatible_file_ids.add(df.arquivo_id)
                warnings.append(f"Erro ao inspecionar XLSX {df.caminho_relativo}: {exc}")

        elif df.extensao == ".csv":
            try:
                text = _open_file_bytes(df).decode("utf-8-sig", errors="replace")
                reader = list(csv.reader(io.StringIO(text)))
                headers = [c.strip() for c in reader[0]] if reader else []
                n_rows = max(0, len(reader) - 1)
                stem_norm = normalize_token(Path(df.nome_arquivo).stem)
                role = None
                for cand_role in ("artigos", "autorias", "palavras_chave", "edicoes"):
                    if cand_role.replace("_", " ") in stem_norm.replace("_", " ").replace("-", " "):
                        role = cand_role
                        break
                resolved, unmapped, missing_req, status, obs = _evaluate_columns(role, headers, config)
                if status == "incompativel":
                    incompatible_file_ids.add(df.arquivo_id)
                sheets_out.append(
                    SheetCompatibility(
                        esquema_id=_esquema_id(df.arquivo_id, df.nome_arquivo),
                        arquivo_id=df.arquivo_id,
                        nome_arquivo=df.nome_arquivo,
                        caminho_relativo=df.caminho_relativo,
                        aba_ou_tabela=df.nome_arquivo,
                        papel_aba=role,
                        n_linhas=n_rows,
                        n_colunas=len(headers),
                        colunas=headers,
                        mapeamento_resolvido=resolved,
                        colunas_nao_mapeadas=unmapped,
                        colunas_obrigatorias_faltantes=missing_req,
                        status_compatibilidade=status,
                        observacoes=obs,
                    )
                )
            except Exception as exc:
                incompatible_file_ids.add(df.arquivo_id)
                warnings.append(f"Erro ao inspecionar CSV {df.caminho_relativo}: {exc}")

        elif df.extensao == ".json":
            try:
                payload = json.loads(_open_file_bytes(df).decode("utf-8-sig", errors="replace"))
                if isinstance(payload, dict):
                    keys = [str(k) for k in payload.keys()]
                    n_rows = 1
                elif isinstance(payload, list):
                    keys = [str(k) for k in payload[0].keys()] if payload and isinstance(payload[0], dict) else []
                    n_rows = len(payload)
                else:
                    keys = []
                    n_rows = 1
                sheets_out.append(
                    SheetCompatibility(
                        esquema_id=_esquema_id(df.arquivo_id, df.nome_arquivo),
                        arquivo_id=df.arquivo_id,
                        nome_arquivo=df.nome_arquivo,
                        caminho_relativo=df.caminho_relativo,
                        aba_ou_tabela=df.nome_arquivo,
                        papel_aba=None,
                        n_linhas=n_rows,
                        n_colunas=len(keys),
                        colunas=keys,
                        mapeamento_resolvido={},
                        colunas_nao_mapeadas=[],
                        colunas_obrigatorias_faltantes=[],
                        status_compatibilidade="informativa",
                        observacoes="Arquivo JSON de configuração/resumo inspecionado.",
                    )
                )
            except Exception as exc:
                incompatible_file_ids.add(df.arquivo_id)
                warnings.append(f"Erro ao inspecionar JSON {df.caminho_relativo}: {exc}")

    corpus_17 = set(config.journals.corpus_17_siglas())
    missing_17 = sorted(corpus_17 - journals_detected)
    if missing_17:
        warnings.append(
            f"Periódicos do corpus de 17 ausentes na pasta selecionada ({len(missing_17)}): {', '.join(missing_17)}"
        )

    return CompatibilityReport(
        generated_at=utc_now_iso(),
        source_folder=scan_result.source_folder,
        total_files_inspected=len(inspected_file_ids),
        compatible_files=len(inspected_file_ids) - len(incompatible_file_ids),
        incompatible_files=len(incompatible_file_ids),
        sheets=sheets_out,
        journal_coverage_detected=sorted(journals_detected),
        missing_corpus_17_journals=missing_17,
        warnings=warnings,
    )
