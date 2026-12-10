"""Scanner determinístico de pastas de entrada (XLSX, CSV, JSON e pacotes ZIP) com SHA-256."""

from __future__ import annotations

import hashlib
import zipfile
from collections import Counter
from pathlib import Path
from typing import Optional

from scientiagraph.config import JournalsRegistryConfig, normalize_token
from scientiagraph.contracts import DiscoveredFile, FileRole, ScanRequest, ScanResult


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _stable_file_id(sha256: str, rel_key: str) -> str:
    path_hash = hashlib.sha256(rel_key.encode("utf-8")).hexdigest()[:6]
    return f"ARQ-{sha256[:12]}-{path_hash}"


def _classify_role(
    name: str,
    rel_path: str,
    ext: str,
    inside_zip: bool,
    zip_member_path: Optional[str] = None,
) -> FileRole:
    norm_name = normalize_token(name)
    norm_rel = normalize_token(zip_member_path if inside_zip and zip_member_path else rel_path).replace("\\", "/")

    if ext == ".zip":
        return "pacote_zip"

    if any(seg in norm_rel for seg in ("controles/", "auditoria/")):
        return "controle_auditoria"
    if any(seg in norm_rel for seg in ("brutos/", "dados_brutos/")):
        return "dado_bruto"
    if "entrada/" in norm_rel and ext == ".xlsx":
        return "entrada_pre_auditoria"
    if "auditoria_anterior" in norm_name and ext == ".xlsx":
        return "entrada_pre_auditoria"

    if ext == ".xlsx":
        return "planilha_principal"

    if ext == ".csv":
        if "consolidado" in norm_name:
            return "csv_consolidado"
        if any(k in norm_name for k in ("artigos", "autorias", "ocorrencias", "palavras", "edicoes", "afiliacoes")):
            return "csv_tabela"
        return "controle_auditoria"

    if ext == ".json":
        if any(k in norm_name for k in ("config", "resumo", "indicadores", "cabecalhos", "urls")):
            return "config_json"
        return "dado_bruto"

    return "outro"


def scan_folder(
    request: ScanRequest,
    journals: JournalsRegistryConfig,
) -> ScanResult:
    """Inspeciona recursivamente a pasta de entrada sem alterar nenhum arquivo original."""
    root = request.source_folder.resolve()
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Pasta de entrada não encontrada ou inválida: {root}")

    exts = {e.lower() for e in request.include_extensions}
    warnings: list[str] = []

    # Ordena arquivos soltos primeiro e ZIPs depois para priorizar cópias canônicas externas ao ZIP
    disk_paths: list[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if p.name.startswith("~$") or p.name.lower() == "desktop.ini":
            continue
        if p.suffix.lower() not in exts:
            continue
        disk_paths.append(p)

    non_zips = [p for p in disk_paths if p.suffix.lower() != ".zip"]
    zips = [p for p in disk_paths if p.suffix.lower() == ".zip"]

    discovered: list[DiscoveredFile] = []
    canonical_by_sha: dict[str, str] = {}

    # 1. Arquivos diretamente em disco (XLSX, CSV, JSON)
    for p in non_zips:
        try:
            sha = _sha256_file(p)
            size = p.stat().st_size
        except OSError as exc:
            warnings.append(f"Falha ao ler arquivo {p}: {exc}")
            continue

        rel = p.relative_to(root).as_posix()
        ext = p.suffix.lower()
        role = _classify_role(p.name, rel, ext, inside_zip=False)
        per = journals.infer_sigla(rel)
        arq_id = _stable_file_id(sha, rel)

        is_dup = sha in canonical_by_sha
        canonical_id = canonical_by_sha.get(sha)
        if not is_dup:
            canonical_by_sha[sha] = arq_id

        discovered.append(
            DiscoveredFile(
                arquivo_id=arq_id,
                caminho_relativo=rel,
                caminho_absoluto=str(p),
                nome_arquivo=p.name,
                extensao=ext,
                tamanho_bytes=size,
                sha256=sha,
                parent_zip_arquivo_id=None,
                caminho_no_zip=None,
                papel_detectado=role,
                periodico_inferido=per,
                eh_duplicata_conteudo=is_dup,
                canonical_arquivo_id=canonical_id,
            )
        )

    # 2. Pacotes ZIP e seus membros internos
    for zp in zips:
        try:
            zsha = _sha256_file(zp)
            zsize = zp.stat().st_size
        except OSError as exc:
            warnings.append(f"Falha ao ler ZIP {zp}: {exc}")
            continue

        zrel = zp.relative_to(root).as_posix()
        z_arq_id = _stable_file_id(zsha, zrel)
        zper = journals.infer_sigla(zrel)
        z_is_dup = zsha in canonical_by_sha
        z_canon = canonical_by_sha.get(zsha)
        if not z_is_dup:
            canonical_by_sha[zsha] = z_arq_id

        discovered.append(
            DiscoveredFile(
                arquivo_id=z_arq_id,
                caminho_relativo=zrel,
                caminho_absoluto=str(zp),
                nome_arquivo=zp.name,
                extensao=".zip",
                tamanho_bytes=zsize,
                sha256=zsha,
                parent_zip_arquivo_id=None,
                caminho_no_zip=None,
                papel_detectado="pacote_zip",
                periodico_inferido=zper,
                eh_duplicata_conteudo=z_is_dup,
                canonical_arquivo_id=z_canon,
            )
        )

        if not request.inspect_zips:
            continue

        try:
            with zipfile.ZipFile(zp, "r") as zf:
                for info in sorted(zf.infolist(), key=lambda i: i.filename):
                    if info.is_dir():
                        continue
                    member_path = info.filename
                    mname = Path(member_path).name
                    if mname.startswith("~$") or mname.lower() == "desktop.ini":
                        continue
                    mext = Path(member_path).suffix.lower()
                    if mext not in exts or mext == ".zip":
                        continue
                    try:
                        data = zf.read(info)
                    except Exception as exc:
                        warnings.append(f"Falha ao ler membro {zrel}::{member_path}: {exc}")
                        continue

                    msha = _sha256_bytes(data)
                    rel_key = f"{zrel}::{member_path}"
                    m_arq_id = _stable_file_id(msha, rel_key)
                    mrole = _classify_role(mname, rel_key, mext, inside_zip=True, zip_member_path=member_path)
                    mper = journals.infer_sigla(member_path) or zper

                    m_is_dup = msha in canonical_by_sha
                    m_canon = canonical_by_sha.get(msha)
                    if not m_is_dup:
                        canonical_by_sha[msha] = m_arq_id

                    discovered.append(
                        DiscoveredFile(
                            arquivo_id=m_arq_id,
                            caminho_relativo=rel_key,
                            caminho_absoluto=str(zp),
                            nome_arquivo=mname,
                            extensao=mext,
                            tamanho_bytes=len(data),
                            sha256=msha,
                            parent_zip_arquivo_id=z_arq_id,
                            caminho_no_zip=member_path,
                            papel_detectado=mrole,
                            periodico_inferido=mper,
                            eh_duplicata_conteudo=m_is_dup,
                            canonical_arquivo_id=m_canon,
                        )
                    )
        except zipfile.BadZipFile as exc:
            warnings.append(f"ZIP inválido {zrel}: {exc}")

    role_counts = Counter(f.papel_detectado for f in discovered)
    dup_count = sum(1 for f in discovered if f.eh_duplicata_conteudo)

    return ScanResult(
        source_folder=str(root),
        files=discovered,
        summary_by_role=dict(sorted(role_counts.items())),
        duplicate_count=dup_count,
        warnings=warnings,
    )
