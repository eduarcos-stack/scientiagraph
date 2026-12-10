"""Validação determinística integral da camada Silver (estrutura, formatos, integridade, elegibilidade e cobertura)."""

from __future__ import annotations

import hashlib
import re
import sqlite3
from collections import Counter, defaultdict

from scientiagraph.config import AppConfig
from scientiagraph.contracts import JournalQualityMetrics, ValidationFinding, ValidationReport
from scientiagraph.db.connection import utc_now_iso
from scientiagraph.silver.parser import is_valid_doi_syntax


YEAR_4D_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")


def _achado_id(run_id: str, regra: str, entidade_id: str, extra: str = "") -> str:
    h = hashlib.sha256(f"{run_id}::{regra}::{entidade_id}::{extra}".encode("utf-8")).hexdigest()[:14]
    return f"ACH-{h}"


def run_deterministic_validation(
    conn: sqlite3.Connection,
    run_id: str,
    config: AppConfig,
) -> ValidationReport:
    """Executa todas as 14 regras determinísticas sobre a camada Silver e grava em achado_validacao."""
    now = utc_now_iso()
    rules = config.validation_rules
    min_year = rules.corpus_year_range.min_year
    max_year = rules.corpus_year_range.max_year

    findings: list[ValidationFinding] = []

    def add_finding(
        entidade_tipo: str,
        entidade_id: str,
        per_id: str | None,
        regra_codigo: str,
        severidade: str,
        campo: str | None,
        valor_observado: str | None,
        mensagem: str,
        extra_key: str = "",
    ) -> None:
        findings.append(
            ValidationFinding(
                achado_id=_achado_id(run_id, regra_codigo, entidade_id, extra_key or (campo or "")),
                entidade_tipo=entidade_tipo,
                entidade_id=entidade_id,
                per_id=per_id,
                regra_codigo=regra_codigo,
                severidade=severidade,  # type: ignore[arg-type]
                campo=campo,
                valor_observado=valor_observado,
                mensagem=mensagem,
            )
        )

    # 1. Validações por artigo e registro editorial original
    articles = conn.execute(
        """
        SELECT a.art_id, a.per_id, a.id_editorial_principal, a.titulo_original,
               a.ano, a.data_publicacao, a.secao_original, a.doi_original, a.doi_normalizado,
               a.n_autores_informado, a.n_autores_observado, a.idioma_iso639_1,
               r.edicao_original, r.url_edicao_original, r.kw_pt_original, r.elegibilidade_status
        FROM artigo a
        LEFT JOIN registro_editorial_original r ON r.art_id = a.art_id
        ORDER BY a.per_id, a.art_id
        """
    ).fetchall()

    seen_art_ids: set[str] = set()
    for row in articles:
        art_id = row["art_id"]
        if art_id in seen_art_ids:
            continue
        seen_art_ids.add(art_id)
        per_id = row["per_id"]

        # VAL-001: Campos obrigatórios
        if not row["titulo_original"] or not row["titulo_original"].strip():
            add_finding("artigo", art_id, per_id, "VAL-001", "erro", "titulo_original", None,
                        f"Artigo {row['id_editorial_principal']} sem título original.")
        if row["ano"] is None:
            add_finding("artigo", art_id, per_id, "VAL-001", "erro", "ano", None,
                        f"Artigo {row['id_editorial_principal']} sem ano de fascículo.")
        else:
            # VAL-002: Ano fora do recorte 2015–2025
            if not (min_year <= int(row["ano"]) <= max_year):
                add_finding("artigo", art_id, per_id, "VAL-002", "erro", "ano", str(row["ano"]),
                            f"Ano do fascículo ({row['ano']}) fora do recorte [{min_year}-{max_year}].")

            # VAL-003: Ano do campo vs ano no rótulo da edição
            ed_label = row["edicao_original"] or ""
            years_in_ed = [int(y) for y in YEAR_4D_RE.findall(ed_label)]
            if years_in_ed and int(row["ano"]) not in years_in_ed:
                add_finding("artigo", art_id, per_id, "VAL-003", "alerta", "edicao_original", ed_label,
                            f"Ano informado ({row['ano']}) diverge do(s) ano(s) no rótulo da edição ({years_in_ed}).")

            # VAL-004: Ano da data de publicação eletrônica difere do ano do fascículo (informativo)
            dp = row["data_publicacao"] or ""
            m_dp = YEAR_4D_RE.search(dp)
            if m_dp and int(m_dp.group(1)) != int(row["ano"]):
                add_finding("artigo", art_id, per_id, "VAL-004", "info", "data_publicacao", dp,
                            f"Data eletrônica ({dp}) difere do ano editorial do fascículo ({row['ano']}); prevalece o ano do fascículo.")

        # VAL-005: Nº de autores informado vs contagem observada em ocorrencia_autoria
        n_inf = row["n_autores_informado"]
        n_obs = row["n_autores_observado"] or 0
        if n_obs == 0:
            add_finding("artigo", art_id, per_id, "VAL-005", "erro", "n_autores_observado", "0",
                        f"Artigo {row['id_editorial_principal']} não possui ocorrências de autoria.")
        elif n_inf is not None and int(n_inf) != int(n_obs):
            add_finding("artigo", art_id, per_id, "VAL-005", "erro", "n_autores_informado",
                        f"informado={n_inf}, observado={n_obs}",
                        f"Divergência entre Nº de autores ({n_inf}) e ocorrências de autoria ({n_obs}).")

        # VAL-009: Sintaxe DOI
        if row["doi_original"] and not is_valid_doi_syntax(row["doi_normalizado"]):
            add_finding("artigo", art_id, per_id, "VAL-009", "erro", "doi_original", row["doi_original"],
                        f"DOI com sintaxe inválida: '{row['doi_original']}'.")

        # VAL-010 / VAL-011: Elegibilidade editorial da seção
        elig = row["elegibilidade_status"]
        if elig == "inelegivel":
            add_finding("artigo", art_id, per_id, "VAL-010", "erro", "secao_original", row["secao_original"],
                        f"Seção potencialmente inelegível detectada no corpus: '{row['secao_original']}'.")
        elif elig == "revisao_humana":
            add_finding("artigo", art_id, per_id, "VAL-011", "alerta", "secao_original", row["secao_original"],
                        f"Seção fronteiriça/temática requer validação humana de elegibilidade: '{row['secao_original']}'.")

    # 2. Validações sobre ocorrências de autoria (ordem, ORCID checksum, ORCID duplicado no artigo, multi-afiliação)
    authorships = conn.execute(
        """
        SELECT o.oco_id, o.art_id, a.per_id, o.id_autoria_original, o.ordem,
               o.nome_original, o.orcid_original, o.orcid_normalizado, o.orcid_valido_iso7064,
               o.afiliacao_original, o.n_afiliacoes_informado
        FROM ocorrencia_autoria o
        JOIN artigo a ON a.art_id = o.art_id
        ORDER BY o.art_id, o.ordem
        """
    ).fetchall()

    orders_by_art: dict[str, list[tuple[int, str]]] = defaultdict(list)
    orcids_by_art: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))

    for au in authorships:
        oco_id = au["oco_id"]
        art_id = au["art_id"]
        per_id = au["per_id"]
        orders_by_art[art_id].append((au["ordem"], per_id))

        # VAL-007: ORCID inválido (formato ou ISO 7064)
        if au["orcid_original"] and au["orcid_valido_iso7064"] == 0:
            add_finding("ocorrencia_autoria", oco_id, per_id, "VAL-007", "erro", "orcid_original",
                        au["orcid_original"],
                        f"ORCID inválido (formato ou dígito verificador ISO 7064): '{au['orcid_original']}'.")

        if au["orcid_normalizado"] and au["orcid_valido_iso7064"] == 1:
            orcids_by_art[art_id][au["orcid_normalizado"]].append(au["nome_original"])

        # VAL-013: Múltiplas afiliações ou delimitador ambíguo para revisão
        afil = au["afiliacao_original"] or ""
        n_af = au["n_afiliacoes_informado"] or 0
        if n_af > 1 or "|" in afil:
            add_finding("ocorrencia_autoria", oco_id, per_id, "VAL-013", "alerta", "afiliacao_original",
                        afil[:160],
                        f"Afiliação múltipla ou com delimitador hierárquico/ambíguo (n_informado={n_af}); revisar segmentação na Etapa 7.")

    # VAL-006: Ordem contígua 1..N sem saltos/duplicações
    for art_id, items in orders_by_art.items():
        ords = sorted(x[0] for x in items)
        per_id = items[0][1]
        expected = list(range(1, len(ords) + 1))
        if ords != expected:
            add_finding("artigo", art_id, per_id, "VAL-006", "erro", "ordem", str(ords),
                        f"Ordem de autoria não contígua ou duplicada: observado {ords}, esperado {expected}.")

    # VAL-008: ORCID repetido em diferentes autores no mesmo artigo
    for art_id, orcid_map in orcids_by_art.items():
        per_id = orders_by_art[art_id][0][1]
        for orcid_val, names in orcid_map.items():
            if len(names) > 1:
                add_finding("artigo", art_id, per_id, "VAL-008", "erro", "orcid_normalizado",
                            f"{orcid_val} -> {', '.join(names)}",
                            f"Mesmo ORCID ({orcid_val}) atribuído a múltiplos autores no mesmo artigo: {', '.join(names)}.",
                            extra_key=orcid_val)

    # 3. VAL-012: Palavras-chave compostas preservadas para tratamento controlado
    comp_kws = conn.execute(
        """
        SELECT p.pal_id, a.per_id, p.termo_original
        FROM palavra_chave p
        JOIN artigo a ON a.art_id = p.art_id
        WHERE p.flag_termo_composto = 1
        """
    ).fetchall()
    for kw in comp_kws:
        add_finding("palavra_chave", kw["pal_id"], kw["per_id"], "VAL-012", "alerta", "termo_original",
                    kw["termo_original"][:160],
                    "Termo composto (múltiplas palavras-chave na mesma unidade); preservado intacto para normalização na Etapa 7.")

    # 4. Métricas de cobertura por periódico + VAL-014
    journal_rows = conn.execute(
        """
        SELECT DISTINCT p.per_id, p.sigla, p.titulo
        FROM periodico p
        JOIN artigo a ON a.per_id = p.per_id
        ORDER BY p.per_id
        """
    ).fetchall()

    journal_metrics: list[JournalQualityMetrics] = []
    for jr in journal_rows:
        per_id = jr["per_id"]
        sigla = jr["sigla"]

        art_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS n_art,
                SUM(CASE WHEN doi_normalizado IS NOT NULL THEN 1 ELSE 0 END) AS n_doi,
                SUM(CASE WHEN ano IS NULL OR ano < ? OR ano > ? THEN 1 ELSE 0 END) AS n_fora_ano,
                SUM(CASE WHEN idioma_iso639_1 IS NULL THEN 1 ELSE 0 END) AS n_sem_idioma
            FROM artigo WHERE per_id = ?
            """,
            (min_year, max_year, per_id),
        ).fetchone()

        reg_stats = conn.execute(
            """
            SELECT
                COUNT(DISTINCT CASE WHEN kw_pt_original IS NOT NULL AND TRIM(kw_pt_original) <> '' THEN art_id END) AS n_kw_pt,
                COUNT(DISTINCT CASE WHEN url_edicao_original IS NOT NULL AND TRIM(url_edicao_original) <> '' THEN art_id END) AS n_url_ed,
                COUNT(DISTINCT CASE WHEN elegibilidade_status = 'revisao_humana' THEN art_id END) AS n_sec_rev,
                COUNT(DISTINCT CASE WHEN elegibilidade_status = 'inelegivel' THEN art_id END) AS n_sec_ineleg
            FROM registro_editorial_original WHERE per_id = ?
            """,
            (per_id,),
        ).fetchone()

        au_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS n_aut,
                SUM(CASE WHEN o.afiliacao_ausente = 0 AND o.afiliacao_original IS NOT NULL THEN 1 ELSE 0 END) AS n_afil,
                SUM(CASE WHEN o.orcid_normalizado IS NOT NULL THEN 1 ELSE 0 END) AS n_orcid,
                SUM(CASE WHEN o.orcid_original IS NOT NULL AND o.orcid_valido_iso7064 = 0 THEN 1 ELSE 0 END) AS n_orcid_inv
            FROM ocorrencia_autoria o
            JOIN artigo a ON a.art_id = o.art_id
            WHERE a.per_id = ?
            """,
            (per_id,),
        ).fetchone()

        n_kw_rows = conn.execute(
            "SELECT COUNT(*) FROM palavra_chave p JOIN artigo a ON a.art_id = p.art_id WHERE a.per_id = ?",
            (per_id,),
        ).fetchone()[0]

        n_ed = conn.execute(
            "SELECT COUNT(*) FROM fasciculo WHERE per_id = ?",
            (per_id,),
        ).fetchone()[0]

        anos_cobertos = [
            int(r["ano"])
            for r in conn.execute(
                "SELECT DISTINCT ano FROM artigo WHERE per_id = ? AND ano IS NOT NULL ORDER BY ano",
                (per_id,),
            ).fetchall()
        ]

        n_art = art_stats["n_art"] or 0
        n_aut = au_stats["n_aut"] or 0
        n_doi = art_stats["n_doi"] or 0
        n_kw_pt = reg_stats["n_kw_pt"] or 0
        n_url_ed = reg_stats["n_url_ed"] or 0
        n_afil = au_stats["n_afil"] or 0
        n_orcid = au_stats["n_orcid"] or 0
        n_orcid_inv = au_stats["n_orcid_inv"] or 0
        n_sem_idioma = art_stats["n_sem_idioma"] or 0

        pct_doi = round(100.0 * n_doi / n_art, 2) if n_art else 0.0
        pct_kw_pt = round(100.0 * n_kw_pt / n_art, 2) if n_art else 0.0
        pct_url_ed = round(100.0 * n_url_ed / n_art, 2) if n_art else 0.0
        pct_afil = round(100.0 * n_afil / n_aut, 2) if n_aut else 0.0
        pct_orcid = round(100.0 * n_orcid / n_aut, 2) if n_aut else 0.0
        vies_inst = pct_afil < rules.coverage_thresholds.affiliation_bias_warning_pct

        if pct_kw_pt < rules.coverage_thresholds.keywords_pt_warning_pct:
            add_finding("periodico", per_id, per_id, "VAL-014", "alerta", "cobertura_kw_pt", f"{pct_kw_pt}%",
                        f"[{sigla}] Cobertura de palavras-chave em português ({pct_kw_pt}%) abaixo do limiar C6 ({rules.coverage_thresholds.keywords_pt_warning_pct}%).",
                        extra_key="kw_pt")
        if vies_inst:
            add_finding("periodico", per_id, per_id, "VAL-014", "alerta", "cobertura_afiliacao", f"{pct_afil}%",
                        f"[{sigla}] Cobertura de afiliação ({pct_afil}%) abaixo de {rules.coverage_thresholds.affiliation_bias_warning_pct}% — aplicar marca de viés institucional (Bloco I).",
                        extra_key="afil_bias")
        if pct_url_ed < rules.coverage_thresholds.issue_url_warning_pct:
            add_finding("periodico", per_id, per_id, "VAL-014", "alerta", "cobertura_url_edicao", f"{pct_url_ed}%",
                        f"[{sigla}] Cobertura de URL de edição ({pct_url_ed}%) abaixo de {rules.coverage_thresholds.issue_url_warning_pct}%.",
                        extra_key="url_ed")
        if n_art and (100.0 * n_sem_idioma / n_art) > 20.0:
            pct_sem = round(100.0 * n_sem_idioma / n_art, 2)
            add_finding("periodico", per_id, per_id, "VAL-014", "alerta", "idioma_ausente", f"{pct_sem}%",
                        f"[{sigla}] {pct_sem}% dos artigos sem idioma declarado (tratado como ausência explícita, sem imputação).",
                        extra_key="idioma")

        journal_metrics.append(
            JournalQualityMetrics(
                per_id=per_id,
                sigla=sigla,
                titulo=jr["titulo"],
                n_artigos=n_art,
                n_autorias=n_aut,
                n_palavras_chave=n_kw_rows,
                n_edicoes=n_ed,
                media_autores_por_artigo=round(n_aut / n_art, 2) if n_art else 0.0,
                artigos_com_doi=n_doi,
                pct_doi=pct_doi,
                artigos_com_kw_pt=n_kw_pt,
                pct_kw_pt=pct_kw_pt,
                artigos_com_url_edicao=n_url_ed,
                pct_url_edicao=pct_url_ed,
                autorias_com_afiliacao=n_afil,
                pct_afiliacao=pct_afil,
                marca_vies_institucional=vies_inst,
                autorias_com_orcid=n_orcid,
                pct_orcid=pct_orcid,
                autorias_orcid_invalido=n_orcid_inv,
                artigos_fora_recorte_ano=art_stats["n_fora_ano"] or 0,
                artigos_secao_revisao=reg_stats["n_sec_rev"] or 0,
                artigos_secao_inelegivel=reg_stats["n_sec_ineleg"] or 0,
                anos_cobertos=anos_cobertos,
            )
        )

    # 5. Persiste achados em achado_validacao (idempotente por achado_id)
    conn.executemany(
        """
        INSERT OR REPLACE INTO achado_validacao (
            achado_id, run_id, entidade_tipo, entidade_id, per_id,
            regra_codigo, severidade, campo, valor_observado, mensagem, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                f.achado_id, run_id, f.entidade_tipo, f.entidade_id, f.per_id,
                f.regra_codigo, f.severidade, f.campo, f.valor_observado, f.mensagem, now,
            )
            for f in findings
        ],
    )

    # Atualiza status_validacao nos artigos com base nos achados determinísticos desta rodada
    arts_with_errors = {f.entidade_id for f in findings if f.entidade_tipo == "artigo" and f.severidade == "erro"}
    arts_with_alerts = {f.entidade_id for f in findings if f.entidade_tipo == "artigo" and f.severidade == "alerta"}
    for art_id in seen_art_ids:
        if art_id in arts_with_errors:
            st = "divergente"
        elif art_id in arts_with_alerts:
            st = "incerto"
        else:
            st = "confirmado"
        conn.execute(
            "UPDATE artigo SET status_validacao = ?, validado_por = 'validador_deterministico_s1' WHERE art_id = ?",
            (st, art_id),
        )

    conn.commit()

    by_sev = Counter(f.severidade for f in findings)
    by_rule = Counter(f.regra_codigo for f in findings)

    return ValidationReport(
        run_id=run_id,
        generated_at=now,
        total_findings=len(findings),
        by_severity=dict(sorted(by_sev.items())),
        by_rule=dict(sorted(by_rule.items())),
        journal_metrics=journal_metrics,
        findings_sample=findings[:50],
    )
