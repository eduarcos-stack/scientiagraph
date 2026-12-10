"""Análise de sensibilidade (17 vs 6 títulos, ORCID-only) e modelo nulo por permutação (Sprint 5)."""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from typing import Any

import numpy as np

from scientiagraph.gold.presence import SchemeSpec, map_year_to_period


def run_sensitivity_analysis(
    conn: sqlite3.Connection,
    scheme: SchemeSpec,
) -> dict[str, Any]:
    """Compara o recorte principal contra os recortes de sensibilidade (6 títulos estritos e ORCID-only)
    sem alterar as tabelas Gold canônicas."""

    def _compute_slice(only_strict_6: bool, only_orcid: bool) -> dict[str, Any]:
        where = [
            "a.elegivel_flag = 1",
            "o.aut_id IS NOT NULL",
            "p.in_corpus_17 = 1",
            "a.ano IS NOT NULL",
        ]
        if only_strict_6:
            where.append("p.in_strict_6_subset = 1")
        if only_orcid:
            where.append("au.desambiguacao_metodo = 'orcid'")

        rows = conn.execute(
            f"""
            SELECT o.aut_id, a.per_id, a.art_id, a.ano
            FROM ocorrencia_autoria o
            JOIN artigo a ON a.art_id = o.art_id
            JOIN periodico p ON p.per_id = a.per_id
            JOIN autor au ON au.aut_id = o.aut_id
            WHERE {' AND '.join(where)}
            """
        ).fetchall()

        per_by_aut_period: dict[tuple[str, str], set[str]] = defaultdict(set)
        all_authors: set[str] = set()
        all_articles: set[str] = set()
        journals_active: set[str] = set()
        authors_by_per_jac: dict[str, set[str]] = defaultdict(set)
        y0, y1 = scheme.jaccard_year_range

        for r in rows:
            yr = int(r["ano"])
            pcode = map_year_to_period(yr, scheme.periods)
            if pcode is not None:
                per_by_aut_period[(r["aut_id"], pcode)].add(r["per_id"])
                all_authors.add(r["aut_id"])
                all_articles.add(r["art_id"])
                journals_active.add(r["per_id"])
            if y0 <= yr <= y1:
                authors_by_per_jac[r["per_id"]].add(r["aut_id"])

        period_codes = [p.code for p in scheme.periods]
        transitions = [(period_codes[i], period_codes[i + 1]) for i in range(len(period_codes) - 1)]
        total_moves = 0
        per_trans = {}
        for po, pd in transitions:
            cnt = 0
            for aid in all_authors:
                so = per_by_aut_period.get((aid, po), set())
                sd = per_by_aut_period.get((aid, pd), set())
                if not so or not sd:
                    continue
                for a in so:
                    for b in sd:
                        if a != b:
                            cnt += 1
            per_trans[f"{po}_{pd}"] = cnt
            total_moves += cnt

        # Jaccard médio entre pares ativos fora da diagonal
        active_list = sorted(authors_by_per_jac.keys())
        jacs = []
        for i in range(len(active_list)):
            for j in range(i + 1, len(active_list)):
                sa = authors_by_per_jac[active_list[i]]
                sb = authors_by_per_jac[active_list[j]]
                u = len(sa | sb)
                if u > 0:
                    jacs.append(len(sa & sb) / u)
        mean_jac = round(float(np.mean(jacs)), 5) if jacs else 0.0

        return {
            "periodicos_ativos": len(journals_active),
            "artigos_distintos": len(all_articles),
            "autores_distintos": len(all_authors),
            "total_movimentacoes": total_moves,
            "movimentacoes_por_transicao": per_trans,
            "jaccard_medio_pares_ativos": mean_jac,
        }

    return {
        "esquema_id": scheme.esquema_id,
        "cenarios": {
            "corpus_atual_completo": _compute_slice(only_strict_6=False, only_orcid=False),
            "corpus_atual_apenas_orcid": _compute_slice(only_strict_6=False, only_orcid=True),
            "subconjunto_estrito_6_enunciado": _compute_slice(only_strict_6=True, only_orcid=False),
            "subconjunto_estrito_6_apenas_orcid": _compute_slice(only_strict_6=True, only_orcid=True),
        },
        "nota_metodologica": (
            "O subconjunto estrito de 6 títulos corresponde ao critério original do enunciado (A1/A2 nos dois ciclos: "
            "I&I, EB, PCI, Em Questão, Transinformação e I&S). Enquanto PCI e Em Questão aguardam auditoria prévia, "
            "4 dos 6 títulos estritos estão ativos neste snapshot."
        ),
    }


def run_permutation_null_model(
    conn: sqlite3.Connection,
    scheme: SchemeSpec,
    *,
    n_permutations: int = 200,
    seed: int = 42,
    only_orcid_confirmed: bool = False,
) -> dict[str, Any]:
    """Modelo nulo por permutação com marginais fixadas por período (Bloco I §5.1).

    Premissas estatísticas documentadas:
    1. Em cada período P_t, preserva-se exatamente:
       (a) o número de presenças (autor, periódico) de cada autor naquele período, e
       (b) o número total de presenças atribuídas a cada periódico naquele período.
    2. Permuta-se aleatoriamente o vetor de periódicos dentro de cada período (PRNG PCG64, semente fixa),
       destruindo a preferência específica autor-periódico e a continuidade editorial entre P_t e P_{t+1}.
    3. Testa-se a hipótese nula H0 de que a taxa observada de circulação interperiódicos (e os fluxos
       direcionados A -> B) não difere do acaso condicionada ao volume de cada periódico e atividade autoral.
    4. p-valor empírico corrigido segundo Phipson & Smyth (2010): (1 + contagem_extremos) / (n_perm + 1).
    """
    where = [
        "gp.esquema_id = ?",
        "gp.entidade_tipo = 'autor'",
    ]
    params: list[Any] = [scheme.esquema_id]
    if only_orcid_confirmed:
        where.append("au.desambiguacao_metodo = 'orcid'")

    rows = conn.execute(
        f"""
        SELECT gp.entidade_id AS aut_id, gp.per_id, gp.periodo_codigo
        FROM gold_presenca gp
        JOIN autor au ON au.aut_id = gp.entidade_id
        WHERE {' AND '.join(where)}
        ORDER BY gp.periodo_codigo, gp.entidade_id, gp.per_id
        """,
        params,
    ).fetchall()

    siglas = {
        r["per_id"]: r["sigla"]
        for r in conn.execute("SELECT per_id, sigla FROM periodico WHERE in_corpus_17 = 1").fetchall()
    }

    period_codes = [p.code for p in scheme.periods]
    transitions = [(period_codes[i], period_codes[i + 1]) for i in range(len(period_codes) - 1)]

    # Mapeia autores e periódicos para inteiros para vetorização rápida em NumPy
    aut_list = sorted({r["aut_id"] for r in rows})
    per_list = sorted({r["per_id"] for r in rows})
    aut_to_idx = {a: i for i, a in enumerate(aut_list)}
    per_to_idx = {p: i for i, p in enumerate(per_list)}

    by_period_aut: dict[str, np.ndarray] = {}
    by_period_per: dict[str, np.ndarray] = {}
    tmp_a: dict[str, list[int]] = defaultdict(list)
    tmp_p: dict[str, list[int]] = defaultdict(list)
    for r in rows:
        pc = r["periodo_codigo"]
        tmp_a[pc].append(aut_to_idx[r["aut_id"]])
        tmp_p[pc].append(per_to_idx[r["per_id"]])
    for pc in period_codes:
        by_period_aut[pc] = np.array(tmp_a.get(pc, []), dtype=np.int32)
        by_period_per[pc] = np.array(tmp_p.get(pc, []), dtype=np.int32)

    def _eval_transitions(per_vectors: dict[str, np.ndarray]) -> tuple[dict[str, int], dict[str, Counter[tuple[int, int]]]]:
        totals: dict[str, int] = {}
        edges: dict[str, Counter[tuple[int, int]]] = {}
        # Constrói conjuntos (autor -> set(per_idx)) por período
        sets_by_period: dict[str, dict[int, set[int]]] = {}
        for pc in period_codes:
            d: dict[int, set[int]] = defaultdict(set)
            av = by_period_aut[pc]
            pv = per_vectors[pc]
            for a_i, p_i in zip(av.tolist(), pv.tolist()):
                d[a_i].add(p_i)
            sets_by_period[pc] = d

        for po, pd in transitions:
            key = f"{po}_{pd}"
            so = sets_by_period[po]
            sd = sets_by_period[pd]
            common_auts = set(so.keys()) & set(sd.keys())
            ec: Counter[tuple[int, int]] = Counter()
            tot = 0
            for a_i in common_auts:
                for p_o in so[a_i]:
                    for p_d in sd[a_i]:
                        if p_o != p_d:
                            ec[(p_o, p_d)] += 1
                            tot += 1
            totals[key] = tot
            edges[key] = ec
        return totals, edges

    obs_totals, obs_edges = _eval_transitions(by_period_per)

    # Seleciona os top 15 pares direcionados observados (agregados) para rastrear significância sob permutação
    agg_obs_edges: Counter[tuple[int, int]] = Counter()
    for ec in obs_edges.values():
        agg_obs_edges.update(ec)
    tracked_pairs = [pair for pair, _ in agg_obs_edges.most_common(15)]

    rng = np.random.Generator(np.random.PCG64(seed))
    null_totals: dict[str, list[int]] = {f"{po}_{pd}": [] for po, pd in transitions}
    null_tracked: dict[tuple[int, int], list[int]] = {pair: [] for pair in tracked_pairs}

    for _ in range(n_permutations):
        perm_vecs = {
            pc: rng.permutation(by_period_per[pc]) if len(by_period_per[pc]) > 1 else by_period_per[pc]
            for pc in period_codes
        }
        nt, ne = _eval_transitions(perm_vecs)
        for k, v in nt.items():
            null_totals[k].append(v)
        agg_n: Counter[tuple[int, int]] = Counter()
        for ec in ne.values():
            agg_n.update(ec)
        for pair in tracked_pairs:
            null_tracked[pair].append(agg_n.get(pair, 0))

    trans_stats = []
    for po, pd in transitions:
        k = f"{po}_{pd}"
        obs = obs_totals[k]
        arr = np.array(null_totals[k], dtype=float)
        mean = float(np.mean(arr)) if len(arr) else 0.0
        std = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
        z = ((obs - mean) / std) if std > 0 else None
        # p-valor empírico bilateral corrigido (Phipson & Smyth)
        extremes = int(np.sum(np.abs(arr - mean) >= abs(obs - mean) - 1e-12))
        p_val = (1.0 + extremes) / (n_permutations + 1.0)
        trans_stats.append(
            {
                "transicao": k,
                "observado": obs,
                "media_nula": round(mean, 2),
                "dp_nulo": round(std, 2),
                "razao_obs_nulo": round(obs / mean, 4) if mean > 0 else None,
                "z_score": round(z, 3) if z is not None else None,
                "p_valor_empirico_bilateral": round(p_val, 5),
            }
        )

    pair_stats = []
    for pair in tracked_pairs:
        obs = agg_obs_edges[pair]
        arr = np.array(null_tracked[pair], dtype=float)
        mean = float(np.mean(arr)) if len(arr) else 0.0
        std = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
        z = ((obs - mean) / std) if std > 0 else None
        p_upper = (1.0 + int(np.sum(arr >= obs - 1e-12))) / (n_permutations + 1.0)
        pair_stats.append(
            {
                "origem": siglas.get(per_list[pair[0]], per_list[pair[0]]),
                "destino": siglas.get(per_list[pair[1]], per_list[pair[1]]),
                "observado_agregado": obs,
                "media_nula": round(mean, 2),
                "dp_nulo": round(std, 2),
                "razao_obs_nulo": round(obs / mean, 4) if mean > 0 else None,
                "z_score": round(z, 3) if z is not None else None,
                "p_valor_excesso_unilateral": round(p_upper, 5),
            }
        )

    return {
        "esquema_id": scheme.esquema_id,
        "only_orcid_confirmed": only_orcid_confirmed,
        "n_permutations": n_permutations,
        "seed": seed,
        "prng": "numpy.random.PCG64",
        "premissas_estatisticas": [
            "Marginais fixadas por período: nº de presenças de cada autor em P_t e volume total de presenças de cada periódico em P_t.",
            "Permutação aleatória uniforme do vetor de periódicos dentro de cada período (H0: ausência de preferência editorial específica e de continuidade temática/comunitária entre periódicos).",
            "p-valor empírico com correção de continuidade (1 + extremos) / (N + 1) (Phipson & Smyth, 2010), evitando p = 0.",
            "Nota de cautela: enquanto autores sem ORCID aguardam curadoria humana (Sprint 2), autores sem ORCID aparecem como singletons e não contribuem para transições nem no observado nem no nulo.",
        ],
        "por_transicao": trans_stats,
        "top_15_fluxos_direcionados": pair_stats,
    }
