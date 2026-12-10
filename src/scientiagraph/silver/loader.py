"""Carga idempotente e incremental da camada Bronze para a camada Silver com IDs internos estáveis."""

from __future__ import annotations

import hashlib
import html
import json
import re
import sqlite3
from typing import Optional

from scientiagraph.bronze.ingestor import make_bruto_id
from scientiagraph.config import AppConfig, normalize_token
from scientiagraph.contracts import ParsedJournalDataset, SilverLoadSummary
from scientiagraph.db.connection import utc_now_iso


YEAR_IN_LABEL_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")


def _stable_id(prefix: str, key: str) -> str:
    h = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
    return f"{prefix}-{h}"


def _classify_section_eligibility(secao: Optional[str], config: AppConfig) -> tuple[str, int]:
    """Retorna (elegibilidade_status, em_dossie) de forma puramente determinística."""
    if not secao:
        return "revisao_humana", 0
    norm = normalize_token(secao)
    em_dossie = 1 if any(re.search(pat, norm) for pat in config.validation_rules.sections.dossier_patterns) else 0
    if any(re.search(pat, norm) for pat in config.validation_rules.sections.ineligible_patterns):
        return "inelegivel", em_dossie
    if any(re.search(pat, norm) for pat in config.validation_rules.sections.review_required_patterns):
        return "revisao_humana", em_dossie
    return "elegivel", em_dossie


def _segment_affiliations(
    afiliacao_original: str,
    n_informado: Optional[int],
) -> tuple[list[str], str]:
    """Segmenta múltiplas afiliações de modo conservador preservando texto original."""
    s = afiliacao_original.strip()
    if "|" in s:
        parts = [p.strip() for p in s.split("|") if p.strip()]
        if len(parts) > 1:
            return parts, "split_pipe"
    if n_informado is not None and n_informado > 1:
        if ";" in s:
            parts = [p.strip() for p in s.split(";") if p.strip()]
            if len(parts) > 1:
                return parts, "split_semicolon"
        if " / " in s:
            parts = [p.strip() for p in s.split(" / ") if p.strip()]
            if len(parts) > 1:
                return parts, "split_slash"
        if "\n" in s:
            parts = [p.strip() for p in s.splitlines() if p.strip()]
            if len(parts) > 1:
                return parts, "split_newline"
    return [s], "integral"


def _find_sheet_name(conn: sqlite3.Connection, arquivo_id: str, role: str, fallback: str) -> str:
    row = conn.execute(
        "SELECT aba_ou_tabela FROM bronze_esquema_aba WHERE arquivo_id = ? AND papel_aba = ?",
        (arquivo_id, role),
    ).fetchone()
    return row["aba_ou_tabela"] if row else fallback


def _ensure_bruto_row(
    conn: sqlite3.Connection,
    arquivo_id: str,
    aba: str,
    linha: int,
    chave_origem: Optional[str],
    payload: dict,
    now: str,
) -> str:
    bruto_id = make_bruto_id(arquivo_id, aba, linha)
    exists = conn.execute(
        "SELECT 1 FROM bronze_registro_bruto WHERE bruto_id = ?",
        (bruto_id,),
    ).fetchone()
    if not exists:
        payload_json = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        row_sha = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
        conn.execute(
            """
            INSERT OR IGNORE INTO bronze_registro_bruto (
                bruto_id, arquivo_id, aba_ou_tabela, numero_linha,
                chave_origem, payload_json, row_sha256, ingested_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (bruto_id, arquivo_id, aba, linha, chave_origem, payload_json, row_sha, now),
        )
    return bruto_id


def load_to_silver(
    conn: sqlite3.Connection,
    run_id: str,
    datasets: list[ParsedJournalDataset],
    config: AppConfig,
) -> SilverLoadSummary:
    """Carrega datasets parseados para as tabelas Silver de modo 100% idempotente."""
    now = utc_now_iso()
    journals_by_sigla = config.journals.by_sigla()

    journals_loaded = 0
    issues_upserted = 0
    editorial_upserted = 0
    articles_upserted = 0
    authorships_upserted = 0
    affiliations_upserted = 0
    keywords_upserted = 0
    orphan_authorships = 0
    orphan_keywords = 0

    for ds in datasets:
        jentry = journals_by_sigla.get(ds.per_sigla.lower())
        if not jentry:
            continue
        per_id = jentry.per_id
        journals_loaded += 1

        aba_art = _find_sheet_name(conn, ds.arquivo_id, "artigos", "Artigos")
        aba_aut = _find_sheet_name(conn, ds.arquivo_id, "autorias", "Autorias")
        aba_kw = _find_sheet_name(conn, ds.arquivo_id, "palavras_chave", "Palavras-chave")

        # 1. Fascículos a partir da aba Edições
        issue_map_by_url: dict[str, str] = {}
        issue_map_by_label: dict[str, str] = {}

        for ed in ds.edicoes:
            chave = normalize_token(ed.url_edicao or ed.edicao)
            fas_id = _stable_id("FAS", f"{per_id}::{chave}")
            m = YEAR_IN_LABEL_RE.search(ed.edicao)
            ano_ed = int(m.group(1)) if m else None
            conn.execute(
                """
                INSERT INTO fasciculo (
                    fas_id, per_id, fas_chave_natural, rotulo_original, ano,
                    dossie_titulo, url_edicao, n_artigos_informado, arquivo_origem_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(per_id, fas_chave_natural) DO UPDATE SET
                    rotulo_original = excluded.rotulo_original,
                    ano = COALESCE(excluded.ano, fasciculo.ano),
                    dossie_titulo = COALESCE(excluded.dossie_titulo, fasciculo.dossie_titulo),
                    url_edicao = COALESCE(excluded.url_edicao, fasciculo.url_edicao),
                    n_artigos_informado = COALESCE(excluded.n_artigos_informado, fasciculo.n_artigos_informado)
                """,
                (
                    fas_id, per_id, chave, ed.edicao, ano_ed,
                    ed.titulo_edicao, ed.url_edicao, ed.n_artigos_informado, ds.arquivo_id, now,
                ),
            )
            issues_upserted += 1
            if ed.url_edicao:
                issue_map_by_url[normalize_token(ed.url_edicao)] = fas_id
            issue_map_by_label[normalize_token(ed.edicao)] = fas_id

        # 2. Artigos + Registros Editoriais Originais
        art_lookup: dict[str, tuple[str, str]] = {}  # id_editorial -> (art_id, reg_ed_id)

        for art in ds.artigos:
            # Resolve fascículo (cria se não constar na aba Edições)
            fas_id: Optional[str] = None
            if art.url_edicao and normalize_token(art.url_edicao) in issue_map_by_url:
                fas_id = issue_map_by_url[normalize_token(art.url_edicao)]
            elif art.edicao_original and normalize_token(art.edicao_original) in issue_map_by_label:
                fas_id = issue_map_by_label[normalize_token(art.edicao_original)]
            elif art.edicao_original or art.url_edicao:
                chave = normalize_token(art.url_edicao or art.edicao_original or "")
                fas_id = _stable_id("FAS", f"{per_id}::{chave}")
                conn.execute(
                    """
                    INSERT INTO fasciculo (
                        fas_id, per_id, fas_chave_natural, rotulo_original, ano,
                        volume, numero, dossie_titulo, url_edicao, arquivo_origem_id, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(per_id, fas_chave_natural) DO UPDATE SET
                        ano = COALESCE(excluded.ano, fasciculo.ano),
                        volume = COALESCE(excluded.volume, fasciculo.volume),
                        numero = COALESCE(excluded.numero, fasciculo.numero)
                    """,
                    (
                        fas_id, per_id, chave, art.edicao_original or chave, art.ano_extraido,
                        art.volume, art.numero, art.titulo_edicao, art.url_edicao, ds.arquivo_id, now,
                    ),
                )
                issues_upserted += 1
                if art.url_edicao:
                    issue_map_by_url[normalize_token(art.url_edicao)] = fas_id
                if art.edicao_original:
                    issue_map_by_label[normalize_token(art.edicao_original)] = fas_id

            eleg_status, em_dossie = _classify_section_eligibility(art.secao_original, config)
            eleg_flag = 0 if eleg_status == "inelegivel" else 1

            art_id = _stable_id("ART", f"{per_id}::{art.id_editorial}")
            reg_ed_id = _stable_id("RED", f"{ds.arquivo_id}::{art.id_editorial}")
            bruto_id = _ensure_bruto_row(
                conn, ds.arquivo_id, aba_art, art.numero_linha, art.id_editorial, art.raw_payload, now
            )

            conn.execute(
                """
                INSERT INTO artigo (
                    art_id, per_id, fas_id, id_editorial_principal,
                    titulo_original, titulo_normalizado, titulo_en,
                    ano, data_publicacao, secao_original, em_dossie,
                    doi_original, doi_normalizado, doi_fonte, id_oai, url_artigo,
                    idioma_original, idioma_iso639_1, paginas,
                    n_autores_informado, elegivel_flag,
                    fonte, fonte_registro, data_coleta, extracao_metodo, status_validacao,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pendente', ?, ?)
                ON CONFLICT(per_id, id_editorial_principal) DO UPDATE SET
                    fas_id = COALESCE(excluded.fas_id, artigo.fas_id),
                    titulo_original = excluded.titulo_original,
                    titulo_normalizado = excluded.titulo_normalizado,
                    titulo_en = excluded.titulo_en,
                    ano = excluded.ano,
                    data_publicacao = excluded.data_publicacao,
                    secao_original = excluded.secao_original,
                    em_dossie = excluded.em_dossie,
                    doi_original = excluded.doi_original,
                    doi_normalizado = excluded.doi_normalizado,
                    doi_fonte = excluded.doi_fonte,
                    id_oai = excluded.id_oai,
                    url_artigo = excluded.url_artigo,
                    idioma_original = excluded.idioma_original,
                    idioma_iso639_1 = excluded.idioma_iso639_1,
                    paginas = excluded.paginas,
                    n_autores_informado = excluded.n_autores_informado,
                    elegivel_flag = excluded.elegivel_flag,
                    fonte = excluded.fonte,
                    fonte_registro = excluded.fonte_registro,
                    data_coleta = excluded.data_coleta,
                    updated_at = excluded.updated_at
                """,
                (
                    art_id, per_id, fas_id, art.id_editorial,
                    art.titulo_original or "", art.titulo_normalizado, art.titulo_en,
                    art.ano_extraido, art.data_publicacao, art.secao_original, em_dossie,
                    art.doi_original, art.doi_normalizado, art.doi_fonte, art.id_oai, art.url_artigo,
                    art.idioma_original, art.idioma_iso639_1, art.paginas,
                    art.n_autores_informado, eleg_flag,
                    art.fontes, art.id_oai or art.doi_original or art.id_editorial,
                    art.data_coleta, "ingestao_deterministica_xlsx",
                    now, now,
                ),
            )
            articles_upserted += 1

            conn.execute(
                """
                INSERT INTO registro_editorial_original (
                    reg_ed_id, per_id, fas_id, art_id, arquivo_id, bruto_id,
                    id_editorial_original, titulo_original, titulo_en_original,
                    autores_texto_original, n_autores_informado,
                    kw_pt_original, kw_outros_original,
                    doi_original, doi_normalizado, doi_fonte,
                    data_publicacao_original, secao_original,
                    edicao_original, titulo_edicao_original, url_edicao_original,
                    ano_original, ano_extraido, volume_original, numero_original,
                    paginas_original, idioma_original, idioma_iso639_1,
                    url_artigo_original, id_oai_original, fontes_original,
                    data_coleta, extracao_metodo, status_validacao,
                    elegibilidade_status, extras_json, ingested_at
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pendente', ?, ?, ?
                )
                ON CONFLICT(arquivo_id, id_editorial_original) DO UPDATE SET
                    fas_id = excluded.fas_id,
                    art_id = excluded.art_id,
                    elegibilidade_status = excluded.elegibilidade_status,
                    extras_json = excluded.extras_json
                """,
                (
                    reg_ed_id, per_id, fas_id, art_id, ds.arquivo_id, bruto_id,
                    art.id_editorial, art.titulo_original, art.titulo_en,
                    art.autores_texto, art.n_autores_informado,
                    art.kw_pt, art.kw_outros,
                    art.doi_original, art.doi_normalizado, art.doi_fonte,
                    art.data_publicacao, art.secao_original,
                    art.edicao_original, art.titulo_edicao, art.url_edicao,
                    art.ano_original, art.ano_extraido, art.volume, art.numero,
                    art.paginas, art.idioma_original, art.idioma_iso639_1,
                    art.url_artigo, art.id_oai, art.fontes,
                    art.data_coleta, "ingestao_deterministica_xlsx",
                    eleg_status, json.dumps(art.extras, ensure_ascii=False), now,
                ),
            )
            editorial_upserted += 1
            art_lookup[art.id_editorial] = (art_id, reg_ed_id)

        # 3. Ocorrências de Autoria + Afiliações situadas (ocorrencia_instituicao)
        author_counts_by_art: dict[str, int] = {}

        for au in ds.autorias:
            ref = art_lookup.get(au.id_artigo)
            if not ref:
                orphan_authorships += 1
                conn.execute(
                    """
                    INSERT OR REPLACE INTO achado_validacao (
                        achado_id, run_id, entidade_tipo, entidade_id, per_id,
                        regra_codigo, severidade, campo, valor_observado, mensagem, created_at
                    ) VALUES (?, ?, 'ocorrencia_autoria', ?, ?, 'VAL-000', 'erro', 'id_artigo', ?, ?, ?)
                    """,
                    (
                        _stable_id("ACH", f"{run_id}::VAL-000::{au.id_autoria}"),
                        run_id, au.id_autoria, per_id, au.id_artigo,
                        f"Autoria órfã: artigo '{au.id_artigo}' inexistente na aba Artigos de {ds.nome_arquivo}.",
                        now,
                    ),
                )
                continue

            art_id, reg_ed_id = ref
            oco_id = _stable_id("OCO", f"{art_id}::{au.id_autoria}")
            bruto_id = _ensure_bruto_row(
                conn, ds.arquivo_id, aba_aut, au.numero_linha, au.id_autoria, au.raw_payload, now
            )
            ordem_val = au.ordem if (au.ordem is not None and au.ordem >= 1) else 1

            conn.execute(
                """
                INSERT INTO ocorrencia_autoria (
                    oco_id, id_autoria_original, art_id, reg_ed_id, aut_id, ordem,
                    nome_original, nome_oai_original, nome_normalizado,
                    afiliacao_original, afiliacao_ausente, n_afiliacoes_informado, fonte_afiliacao,
                    orcid_original, orcid_normalizado, orcid_valido_iso7064, fonte_orcid,
                    fonte, fonte_registro, data_coleta, extracao_metodo, status_validacao,
                    arquivo_id, bruto_id
                ) VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pendente', ?, ?)
                ON CONFLICT(reg_ed_id, id_autoria_original) DO UPDATE SET
                    ordem = excluded.ordem,
                    nome_original = excluded.nome_original,
                    nome_oai_original = excluded.nome_oai_original,
                    nome_normalizado = excluded.nome_normalizado,
                    afiliacao_original = excluded.afiliacao_original,
                    afiliacao_ausente = excluded.afiliacao_ausente,
                    n_afiliacoes_informado = excluded.n_afiliacoes_informado,
                    fonte_afiliacao = excluded.fonte_afiliacao,
                    orcid_original = excluded.orcid_original,
                    orcid_normalizado = excluded.orcid_normalizado,
                    orcid_valido_iso7064 = excluded.orcid_valido_iso7064,
                    fonte_orcid = excluded.fonte_orcid
                """,
                (
                    oco_id, au.id_autoria, art_id, reg_ed_id, ordem_val,
                    au.nome_publicado or au.nome_oai or "", au.nome_oai, au.nome_normalizado,
                    au.afiliacao_original, 1 if au.afiliacao_ausente else 0,
                    au.n_afiliacoes_informado, au.fonte_afiliacao,
                    au.orcid_original, au.orcid_normalizado,
                    None if au.orcid_valido_iso7064 is None else (1 if au.orcid_valido_iso7064 else 0),
                    au.fonte_orcid,
                    au.fonte_afiliacao or au.fonte_orcid, au.id_autoria,
                    au.data_coleta, "ingestao_deterministica_xlsx",
                    ds.arquivo_id, bruto_id,
                ),
            )
            authorships_upserted += 1
            author_counts_by_art[art_id] = author_counts_by_art.get(art_id, 0) + 1

            # Segmentos de afiliação situados na ocorrência (relação N:N com Instituição)
            if au.afiliacao_original and not au.afiliacao_ausente:
                segments, seg_method = _segment_affiliations(au.afiliacao_original, au.n_afiliacoes_informado)
                peso = round(1.0 / len(segments), 6)
                for idx_seg, seg in enumerate(segments, start=1):
                    oco_ins_id = _stable_id("OAF", f"{oco_id}::{idx_seg}")
                    seg_norm = " ".join(html.unescape(seg).split())
                    conn.execute(
                        """
                        INSERT INTO ocorrencia_instituicao (
                            oco_ins_id, oco_id, ordem_afiliacao, afiliacao_segmento_original,
                            afiliacao_normalizada, ins_id, peso_fracionado,
                            metodo_segmentacao, origem_camada, status_validacao
                        ) VALUES (?, ?, ?, ?, ?, NULL, ?, ?, 'observado', 'pendente')
                        ON CONFLICT(oco_id, ordem_afiliacao) DO UPDATE SET
                            afiliacao_segmento_original = excluded.afiliacao_segmento_original,
                            afiliacao_normalizada = excluded.afiliacao_normalizada,
                            peso_fracionado = excluded.peso_fracionado,
                            metodo_segmentacao = excluded.metodo_segmentacao
                        """,
                        (oco_ins_id, oco_id, idx_seg, seg, seg_norm, peso, seg_method),
                    )
                    affiliations_upserted += 1

        # Atualiza n_autores_observado em artigo
        for art_id, cnt in author_counts_by_art.items():
            conn.execute(
                "UPDATE artigo SET n_autores_observado = ? WHERE art_id = ?",
                (cnt, art_id),
            )

        # 4. Palavras-chave (preservadas integralmente por unidade da fonte)
        for kw in ds.palavras_chave:
            ref = art_lookup.get(kw.id_artigo)
            if not ref:
                orphan_keywords += 1
                conn.execute(
                    """
                    INSERT OR REPLACE INTO achado_validacao (
                        achado_id, run_id, entidade_tipo, entidade_id, per_id,
                        regra_codigo, severidade, campo, valor_observado, mensagem, created_at
                    ) VALUES (?, ?, 'palavra_chave', ?, ?, 'VAL-000', 'erro', 'id_artigo', ?, ?, ?)
                    """,
                    (
                        _stable_id("ACH", f"{run_id}::VAL-000::KW::{ds.arquivo_id}::{kw.numero_linha}"),
                        run_id, f"{ds.arquivo_id}:L{kw.numero_linha}", per_id, kw.id_artigo,
                        f"Palavra-chave órfã: artigo '{kw.id_artigo}' inexistente na aba Artigos de {ds.nome_arquivo}.",
                        now,
                    ),
                )
                continue

            art_id, reg_ed_id = ref
            ordem_kw = kw.ordem if (kw.ordem is not None and kw.ordem >= 1) else kw.numero_linha
            pal_id = _stable_id("PAL", f"{reg_ed_id}::{ordem_kw}::{kw.termo_original}")
            bruto_id = _ensure_bruto_row(
                conn, ds.arquivo_id, aba_kw, kw.numero_linha, kw.id_artigo, kw.raw_payload, now
            )

            conn.execute(
                """
                INSERT INTO palavra_chave (
                    pal_id, art_id, reg_ed_id, ordem, termo_original, termo_normalizado,
                    idioma_declarado, idioma_iso639_1, flag_termo_composto,
                    fonte, fonte_registro, data_coleta, extracao_metodo, status_validacao,
                    arquivo_id, bruto_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pendente', ?, ?)
                ON CONFLICT(reg_ed_id, ordem, termo_original) DO UPDATE SET
                    termo_normalizado = excluded.termo_normalizado,
                    idioma_declarado = excluded.idioma_declarado,
                    idioma_iso639_1 = excluded.idioma_iso639_1,
                    flag_termo_composto = excluded.flag_termo_composto,
                    fonte = excluded.fonte
                """,
                (
                    pal_id, art_id, reg_ed_id, ordem_kw, kw.termo_original, kw.termo_normalizado,
                    kw.idioma_declarado, kw.idioma_iso639_1, 1 if kw.flag_termo_composto else 0,
                    kw.fonte, kw.id_artigo, kw.data_coleta, "ingestao_deterministica_xlsx",
                    ds.arquivo_id, bruto_id,
                ),
            )
            keywords_upserted += 1

    conn.commit()
    return SilverLoadSummary(
        run_id=run_id,
        journals_loaded=journals_loaded,
        issues_upserted=issues_upserted,
        editorial_records_upserted=editorial_upserted,
        articles_upserted=articles_upserted,
        authorships_upserted=authorships_upserted,
        affiliations_upserted=affiliations_upserted,
        keywords_upserted=keywords_upserted,
        orphan_authorships=orphan_authorships,
        orphan_keywords=orphan_keywords,
    )
