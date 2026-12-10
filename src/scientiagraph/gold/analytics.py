"""Indicadores relativos de circulação, trajetórias autorais, endogenia editorial e evolução temporal (Sprint 5)."""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from typing import Any

from scientiagraph.config import normalize_token
from scientiagraph.gold.presence import SchemeSpec, map_year_to_period


def compute_author_trajectories(
    conn: sqlite3.Connection,
    scheme: SchemeSpec,
) -> dict[str, Any]:
    """Classifica trajetórias autorais por transição (permanência, expansão, migração, entrada, saída)
    e calcula indicadores relativos por periódico e por autor."""
    pres_rows = conn.execute(
        """
        SELECT gp.entidade_id AS aut_id, gp.per_id, p.sigla, gp.periodo_codigo, gp.n_artigos
        FROM gold_presenca gp
        JOIN periodico p ON p.per_id = gp.per_id
        WHERE gp.esquema_id = ? AND gp.entidade_tipo = 'autor'
        """,
        (scheme.esquema_id,),
    ).fetchall()

    per_by_aut_period: dict[tuple[str, str], set[str]] = defaultdict(set)
    journals_by_aut: dict[str, set[str]] = defaultdict(set)
    periods_by_aut: dict[str, set[str]] = defaultdict(set)
    authors_by_per_period: dict[tuple[str, str], set[str]] = defaultdict(set)
    all_authors: set[str] = set()

    for r in pres_rows:
        aid = r["aut_id"]
        pid = r["per_id"]
        pcode = r["periodo_codigo"]
        per_by_aut_period[(aid, pcode)].add(pid)
        journals_by_aut[aid].add(pid)
        periods_by_aut[aid].add(pcode)
        authors_by_per_period[(pid, pcode)].add(aid)
        all_authors.add(aid)

    period_codes = [p.code for p in scheme.periods]
    transitions = [(period_codes[i], period_codes[i + 1]) for i in range(len(period_codes) - 1)]

    by_transition: list[dict[str, Any]] = []
    global_counts: Counter[str] = Counter()

    for p_orig, p_dest in transitions:
        counts: Counter[str] = Counter()
        for aid in all_authors:
            s_orig = per_by_aut_period.get((aid, p_orig), set())
            s_dest = per_by_aut_period.get((aid, p_dest), set())
            if not s_orig and not s_dest:
                continue
            if not s_orig and s_dest:
                cat = "entrada"
            elif s_orig and not s_dest:
                cat = "saida"
            elif s_dest.issubset(s_orig):
                cat = "permanencia"
            elif s_orig & s_dest:
                cat = "expansao"
            else:
                cat = "migracao"
            counts[cat] += 1
            global_counts[cat] += 1

        active_both = counts["permanencia"] + counts["expansao"] + counts["migracao"]
        by_transition.append(
            {
                "transicao": f"{p_orig}_{p_dest}",
                "permanencia": counts["permanencia"],
                "expansao": counts["expansao"],
                "migracao": counts["migracao"],
                "entrada": counts["entrada"],
                "saida": counts["saida"],
                "ativos_em_ambos": active_both,
                "taxa_circulacao_sobre_ativos_pct": round(
                    100.0 * (counts["expansao"] + counts["migracao"]) / active_both, 2
                )
                if active_both
                else 0.0,
            }
        )

    # Indicadores relativos de circulação por periódico
    siglas = {
        r["per_id"]: r["sigla"]
        for r in conn.execute("SELECT per_id, sigla FROM periodico WHERE in_corpus_17 = 1").fetchall()
    }
    mov_rows = conn.execute(
        """
        SELECT per_origem_id, per_destino_id, periodo_origem, periodo_destino, eh_circulacao_nova
        FROM gold_movimentacao
        WHERE esquema_id = ? AND entidade_tipo = 'autor'
        """,
        (scheme.esquema_id,),
    ).fetchall()

    out_by_per: Counter[str] = Counter()
    in_by_per: Counter[str] = Counter()
    new_in_by_per: Counter[str] = Counter()
    for m in mov_rows:
        out_by_per[m["per_origem_id"]] += 1
        in_by_per[m["per_destino_id"]] += 1
        if m["eh_circulacao_nova"] == 1:
            new_in_by_per[m["per_destino_id"]] += 1

    # Retenção por periódico (autores presentes em P_t e que permanecem no mesmo periódico em P_{t+1})
    retained_by_per: Counter[str] = Counter()
    eligible_ret_by_per: Counter[str] = Counter()
    for p_orig, p_dest in transitions:
        for pid in siglas:
            a_orig = authors_by_per_period.get((pid, p_orig), set())
            a_dest = authors_by_per_period.get((pid, p_dest), set())
            eligible_ret_by_per[pid] += len(a_orig)
            retained_by_per[pid] += len(a_orig & a_dest)

    journal_indicators: list[dict[str, Any]] = []
    for pid, sigla in sorted(siglas.items()):
        total_distinct = len({aid for aid, jset in journals_by_aut.items() if pid in jset})
        out_n = out_by_per[pid]
        in_n = in_by_per[pid]
        ret_den = eligible_ret_by_per[pid]
        ret_rate = round(100.0 * retained_by_per[pid] / ret_den, 2) if ret_den else 0.0
        balance = in_n - out_n
        journal_indicators.append(
            {
                "per_id": pid,
                "sigla": sigla,
                "autores_distintos_esquema": total_distinct,
                "saidas_movimentacao": out_n,
                "entradas_movimentacao": in_n,
                "entradas_circulacao_nova": new_in_by_per[pid],
                "saldo_circulacao": balance,
                "taxa_retencao_pct": ret_rate,
                "razao_entrada_saida": round(in_n / out_n, 3) if out_n else None,
            }
        )

    # Distribuição de mobilidade autoral (nº de periódicos distintos por autor)
    mob_dist = Counter(len(jset) for jset in journals_by_aut.values())
    multi_journal_authors = sum(v for k, v in mob_dist.items() if k >= 2)

    return {
        "esquema_id": scheme.esquema_id,
        "total_autores_no_esquema": len(all_authors),
        "autores_em_2_ou_mais_periodicos": multi_journal_authors,
        "pct_autores_circulantes": round(100.0 * multi_journal_authors / len(all_authors), 2) if all_authors else 0.0,
        "distribuicao_periodicos_por_autor": dict(sorted(mob_dist.items())),
        "trajetorias_por_transicao": by_transition,
        "trajetorias_agregadas": dict(global_counts),
        "indicadores_por_periodico": journal_indicators,
    }


def compute_editorial_endogeneity(
    conn: sqlite3.Connection,
    *,
    include_student_ties: bool = True,
    coverage_bias_threshold_pct: float = 50.0,
) -> dict[str, Any]:
    """Calcula endogenia editorial por periódico (parcela de ocorrências da instituição editora).

    Princípio 8: ocorrências sem afiliação são reportadas à parte e NUNCA contadas como não-endógenas.
    """
    journals = conn.execute(
        """
        SELECT p.per_id, p.sigla, p.titulo, p.ins_editora_id,
               p.instituicao_editora_original, i.sigla AS editora_sigla
        FROM periodico p
        LEFT JOIN instituicao i ON i.ins_id = p.ins_editora_id
        WHERE p.in_corpus_17 = 1
        ORDER BY p.per_id
        """
    ).fetchall()

    # Mapa auxiliar de siglas conhecidas das instituições editoras dos 17 periódicos
    publisher_acronyms: dict[str, list[str]] = {
        "ii": ["uel", "universidade estadual de londrina"],
        "eb": ["ufsc", "universidade federal de santa catarina"],
        "pci": ["ufmg", "universidade federal de minas gerais"],
        "emq": ["ufrgs", "universidade federal do rio grande do sul"],
        "transinfo": ["puc-campinas", "puc campinas", "pontificia universidade catolica de campinas"],
        "ies": ["ufpb", "universidade federal da paraiba"],
        "rdbci": ["unicamp", "universidade estadual de campinas"],
        "ciinf": ["ibict", "instituto brasileiro de informacao em ciencia e tecnologia"],
        "atoz": ["ufpr", "universidade federal do parana"],
        "bjis": ["unesp", "universidade estadual paulista"],
        "liinc": ["ibict", "instituto brasileiro de informacao em ciencia e tecnologia"],
        "logeion": ["ibict", "instituto brasileiro de informacao em ciencia e tecnologia"],
        "mi": ["unb", "universidade de brasilia"],
        "p2p": ["ibict", "instituto brasileiro de informacao em ciencia e tecnologia"],
        "racb": ["acb", "associacao catarinense de bibliotecarios"],
        "rbbd": ["febab", "federacao brasileira de associacoes de bibliotecarios"],
        "rici": ["unb", "universidade de brasilia"],
    }

    results: list[dict[str, Any]] = []
    for j in journals:
        per_id = j["per_id"]
        sigla = j["sigla"]
        ed_ins_id = j["ins_editora_id"]
        ed_name = j["instituicao_editora_original"] or ""
        match_keys = set(publisher_acronyms.get(sigla, []))
        if ed_name:
            match_keys.add(normalize_token(ed_name))

        # Total de ocorrências de autoria em artigos elegíveis do periódico
        ocos = conn.execute(
            """
            SELECT o.oco_id, o.afiliacao_ausente, o.afiliacao_original
            FROM ocorrencia_autoria o
            JOIN artigo a ON a.art_id = o.art_id
            WHERE a.per_id = ? AND a.elegivel_flag = 1
            """,
            (per_id,),
        ).fetchall()

        total_ocos = len(ocos)
        if total_ocos == 0:
            results.append(
                {
                    "per_id": per_id,
                    "sigla": sigla,
                    "instituicao_editora": ed_name,
                    "total_ocorrencias": 0,
                    "ocorrencias_com_afiliacao": 0,
                    "ocorrencias_sem_afiliacao": 0,
                    "pct_cobertura_afiliacao": 0.0,
                    "ocorrencias_endogenas": 0,
                    "pct_endogenia_sobre_conhecidas": None,
                    "marca_vies_cobertura": True,
                }
            )
            continue

        # Busca segmentos institucionais por ocorrência
        seg_sql = """
            SELECT oi.oco_id, oi.ins_id, oi.afiliacao_segmento_original, oi.afiliacao_normalizada, oi.eh_vinculo_discente
            FROM ocorrencia_instituicao oi
            JOIN ocorrencia_autoria o ON o.oco_id = oi.oco_id
            JOIN artigo a ON a.art_id = o.art_id
            WHERE a.per_id = ? AND a.elegivel_flag = 1
        """
        if not include_student_ties:
            seg_sql += " AND oi.eh_vinculo_discente = 0"

        segs_by_oco: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for s in conn.execute(seg_sql, (per_id,)).fetchall():
            segs_by_oco[s["oco_id"]].append(s)

        with_affil = 0
        without_affil = 0
        endogenous = 0

        for o in ocos:
            segs = segs_by_oco.get(o["oco_id"], [])
            if o["afiliacao_ausente"] == 1 or not segs:
                without_affil += 1
                continue
            with_affil += 1
            is_endo = False
            for s in segs:
                if ed_ins_id and s["ins_id"] == ed_ins_id:
                    is_endo = True
                    break
                norm_s = normalize_token(s["afiliacao_normalizada"] or s["afiliacao_segmento_original"] or "")
                tokens_s = set(norm_s.replace("-", " ").replace("/", " ").replace("(", " ").replace(")", " ").split())
                for mk in match_keys:
                    if len(mk) <= 5:
                        if mk in tokens_s:
                            is_endo = True
                            break
                    elif mk in norm_s:
                        is_endo = True
                        break
                if is_endo:
                    break
            if is_endo:
                endogenous += 1

        pct_cov = round(100.0 * with_affil / total_ocos, 2)
        pct_endo = round(100.0 * endogenous / with_affil, 2) if with_affil else None
        results.append(
            {
                "per_id": per_id,
                "sigla": sigla,
                "instituicao_editora": ed_name,
                "total_ocorrencias": total_ocos,
                "ocorrencias_com_afiliacao": with_affil,
                "ocorrencias_sem_afiliacao": without_affil,
                "pct_cobertura_afiliacao": pct_cov,
                "ocorrencias_endogenas": endogenous,
                "pct_endogenia_sobre_conhecidas": pct_endo,
                "marca_vies_cobertura": pct_cov < coverage_bias_threshold_pct,
            }
        )

    return {
        "include_student_ties": include_student_ties,
        "nota_metodologica": "Denominador da endogenia = ocorrências com afiliação observada (ausências mantidas separadas conforme Princípio 8).",
        "por_periodico": results,
    }


def compute_temporal_evolution(conn: sqlite3.Connection) -> dict[str, Any]:
    """Calcula série temporal anual (2015–2025) de artigos, autorias, média de coautoria e taxa de colaboração."""
    rows = conn.execute(
        """
        SELECT a.ano, COUNT(DISTINCT a.art_id) AS n_artigos,
               SUM(CASE WHEN a.n_autores_observado >= 2 THEN 1 ELSE 0 END) AS n_coautoria,
               SUM(a.n_autores_observado) AS n_autorias,
               COUNT(DISTINCT a.per_id) AS n_periodicos_ativos
        FROM artigo a
        JOIN periodico p ON p.per_id = a.per_id
        WHERE a.elegivel_flag = 1 AND p.in_corpus_17 = 1 AND a.ano IS NOT NULL
        GROUP BY a.ano
        ORDER BY a.ano
        """
    ).fetchall()

    series = []
    for r in rows:
        n_art = r["n_artigos"] or 0
        n_aut = r["n_autorias"] or 0
        n_co = r["n_coautoria"] or 0
        series.append(
            {
                "ano": int(r["ano"]),
                "n_artigos": n_art,
                "n_autorias": n_aut,
                "n_periodicos_ativos": r["n_periodicos_ativos"],
                "media_autores_por_artigo": round(n_aut / n_art, 3) if n_art else 0.0,
                "pct_artigos_em_coautoria": round(100.0 * n_co / n_art, 2) if n_art else 0.0,
            }
        )
    return {"serie_anual": series}
