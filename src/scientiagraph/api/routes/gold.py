"""Rotas das Telas 7 e 8: Esquemas temporais, execução Gold, 4 redes direcionadas, Jaccard 17×17 e Quadro Abdutivo."""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

import networkx as nx
from fastapi import APIRouter, Depends, HTTPException, Query, status

from scientiagraph.api.deps import get_active_reviewer, get_db
from scientiagraph.api.schemas import (
    AbductiveBlock,
    AbductiveBoardResponse,
    AbductiveItemCard,
    GoldConfigResponse,
    GoldRunRequest,
    GoldRunResponse,
    JaccardCellItem,
    JaccardJournalItem,
    JaccardMatrixResponse,
    NetworkEdgeItem,
    NetworkNodeItem,
    NetworkResponse,
    NetworkTransitionItem,
    PeriodizationSchemeItem,
    SchemePeriodItem,
)
from scientiagraph.config import load_config
from scientiagraph.db.connection import finish_run, start_run
from scientiagraph.gold.abductive import list_abductive_hypotheses, seed_bloco1_candidate_hypotheses
from scientiagraph.gold.jaccard import build_jaccard_matrix
from scientiagraph.gold.movements import build_movement_networks, ensure_fixed_node_layout
from scientiagraph.gold.presence import (
    build_author_presence,
    distinct_articles_by_journal_period,
    load_periodization_scheme,
)
from scientiagraph.gold.sensitivity_and_null import (
    run_permutation_null_model,
    run_sensitivity_analysis,
)
from scientiagraph.gold.reproducibility import save_custom_periodization_scheme
from pydantic import BaseModel, Field

router = APIRouter(prefix="/gold", tags=["gold"])


def _resolve_scheme_id(conn: Any, raw_scheme: str) -> str:
    """Aceita tanto o esquema_id canônico (`bienal_2016_2025`, `qualis_2015_2025`) quanto rótulos curtos da UI (`P1–P5`, `T1–T4`, `Q1–Q2`)."""
    alias_map = {
        "P1–P5": "bienal_2016_2025",
        "P1-P5": "bienal_2016_2025",
        "T1–T4": "bienal_2016_2025",
        "T1-T4": "bienal_2016_2025",
        "Q1–Q2": "qualis_2015_2025",
        "Q1-Q2": "qualis_2015_2025",
    }
    candidate = alias_map.get(raw_scheme.strip(), raw_scheme.strip())
    exists = conn.execute(
        "SELECT esquema_id FROM esquema_periodizacao WHERE esquema_id = ?",
        (candidate,),
    ).fetchone()
    if exists:
        return str(exists["esquema_id"])
    default_row = conn.execute(
        "SELECT esquema_id FROM esquema_periodizacao ORDER BY eh_padrao DESC, esquema_id LIMIT 1"
    ).fetchone()
    return str(default_row["esquema_id"]) if default_row else "bienal_2016_2025"


@router.get("/config", response_model=GoldConfigResponse)
def get_gold_config(
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> GoldConfigResponse:
    cfg = load_config()
    rows = conn.execute(
        "SELECT esquema_id, nome, descricao, eh_padrao, periodos_json, jaccard_range_json FROM esquema_periodizacao ORDER BY eh_padrao DESC, esquema_id"
    ).fetchall()
    schemes: list[PeriodizationSchemeItem] = []
    default_scheme = "bienal_2016_2025"
    for r in rows:
        if r["eh_padrao"]:
            default_scheme = r["esquema_id"]
        jr = json.loads(r["jaccard_range_json"])
        schemes.append(
            PeriodizationSchemeItem(
                esquema_id=r["esquema_id"],
                nome=r["nome"],
                descricao=r["descricao"],
                eh_padrao=bool(r["eh_padrao"]),
                periods=[SchemePeriodItem(**p) for p in json.loads(r["periodos_json"])],
                jaccard_year_range=(int(jr[0]), int(jr[1])),
            )
        )
    return GoldConfigResponse(
        schemes=schemes,
        default_scheme=default_scheme,
        config_hash=cfg.config_hash[:12],
    )


@router.post("/run", response_model=GoldRunResponse)
def run_gold_build(
    payload: GoldRunRequest,
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> GoldRunResponse:
    cfg = load_config()
    esquema_id = _resolve_scheme_id(conn, payload.esquema_id)
    run_id = start_run(conn, stage="gold_build", config_hash=cfg.config_hash, notes=f"api_gold:{esquema_id}")
    try:
        scheme = load_periodization_scheme(conn, esquema_id)
        pres = build_author_presence(
            conn,
            run_id,
            scheme,
            only_orcid_confirmed=payload.only_orcid_confirmed,
            only_strict_6=payload.only_strict_6,
        )
        mov = build_movement_networks(conn, run_id, scheme, only_strict_6=payload.only_strict_6)
        jac = build_jaccard_matrix(
            conn,
            run_id,
            scheme,
            only_orcid_confirmed=payload.only_orcid_confirmed,
            only_strict_6=payload.only_strict_6,
        )
        finish_run(conn, run_id, status="completed", summary={"esquema_id": esquema_id, "presence": pres})
        return GoldRunResponse(
            run_id=run_id,
            esquema_id=esquema_id,
            presence_rows=int(pres["linhas_presenca"]),
            total_movements=int(mov["total_movimentacoes_individuais"]),
            jaccard_active_journals=int(jac["periodicos_com_dados"]),
        )
    except Exception as exc:
        finish_run(conn, run_id, status="failed", notes=str(exc))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Falha ao executar Camada Gold.") from exc


@router.get("/networks", response_model=NetworkResponse)
def get_gold_networks(
    esquema_id: str = Query(default="bienal_2016_2025"),
    subset: str = Query(default="17"),
    min_weight: int = Query(default=1, ge=1, le=50),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> NetworkResponse:
    cfg = load_config()
    resolved = _resolve_scheme_id(conn, esquema_id)
    only_strict_6 = subset.strip() in ("6", "6 estritos", "strict6")

    scheme = load_periodization_scheme(conn, resolved)
    coords_raw = ensure_fixed_node_layout(conn, scheme)
    art_counts = distinct_articles_by_journal_period(conn, scheme, only_strict_6=only_strict_6)

    j_rows = conn.execute(
        """
        SELECT per_id, sigla, titulo, qualis_2021_2024, in_strict_6_subset
        FROM periodico
        WHERE in_corpus_17 = 1
        ORDER BY per_id
        """
    ).fetchall()
    if only_strict_6:
        j_rows = [j for j in j_rows if j["in_strict_6_subset"] == 1]

    allowed_pids = {j["per_id"] for j in j_rows}
    sigla_by_pid = {j["per_id"]: str(j["sigla"]).upper() for j in j_rows}

    # Projeta coordenadas fixas (-500..500) para viewBox SVG (1000×640) mantendo posições travadas nas 4 redes
    nodes: list[NetworkNodeItem] = []
    for j in j_rows:
        pid = j["per_id"]
        rx, ry = coords_raw.get(pid, (0.0, 0.0))
        svg_x = round(500.0 + (rx / 500.0) * 390.0, 2)
        svg_y = round(320.0 - (ry / 500.0) * 235.0, 2)
        total_art = sum(art_counts.get((pid, p.code), 0) for p in scheme.periods)
        nodes.append(
            NetworkNodeItem(
                per_id=pid,
                sigla=sigla_by_pid[pid],
                titulo=j["titulo"],
                qualis=j["qualis_2021_2024"],
                x=svg_x,
                y=svg_y,
                artigos_periodo=total_art,
            )
        )

    edge_rows = conn.execute(
        """
        SELECT periodo_origem, periodo_destino, per_origem_id, per_destino_id,
               COUNT(*) AS peso_autores,
               SUM(CASE WHEN eh_circulacao_nova = 1 THEN 1 ELSE 0 END) AS peso_nova
        FROM gold_movimentacao
        WHERE esquema_id = ? AND entidade_tipo = 'autor'
        GROUP BY periodo_origem, periodo_destino, per_origem_id, per_destino_id
        """,
        (resolved,),
    ).fetchall()

    distinct_aut_rows = conn.execute(
        """
        SELECT periodo_origem, periodo_destino, COUNT(DISTINCT entidade_id) AS n_aut
        FROM gold_movimentacao
        WHERE esquema_id = ? AND entidade_tipo = 'autor'
        GROUP BY periodo_origem, periodo_destino
        """,
        (resolved,),
    ).fetchall()
    aut_by_tr = {(r["periodo_origem"], r["periodo_destino"]): int(r["n_aut"]) for r in distinct_aut_rows}

    p_codes = [p.code for p in scheme.periods]
    p_labels = {p.code: p.label for p in scheme.periods}
    transitions_spec = [(p_codes[i], p_codes[i + 1]) for i in range(len(p_codes) - 1)]

    by_tr: dict[tuple[str, str], list[Any]] = defaultdict(list)
    for r in edge_rows:
        if r["per_origem_id"] in allowed_pids and r["per_destino_id"] in allowed_pids:
            by_tr[(r["periodo_origem"], r["periodo_destino"])].append(r)

    transitions_out: list[NetworkTransitionItem] = []
    n_nodes = max(1, len(nodes))
    for po, pd_c in transitions_spec:
        tr_rows = by_tr.get((po, pd_c), [])
        out_tot: dict[str, int] = defaultdict(int)
        in_tot: dict[str, int] = defaultdict(int)
        for r in tr_rows:
            w = int(r["peso_autores"])
            out_tot[r["per_origem_id"]] += w
            in_tot[r["per_destino_id"]] += w
        total_in_all = sum(in_tot.values())

        edges: list[NetworkEdgeItem] = []
        g_und = nx.Graph()
        for nd in nodes:
            g_und.add_node(nd.sigla)

        for r in tr_rows:
            obs = int(r["peso_autores"])
            if obs < min_weight:
                continue
            src_pid = r["per_origem_id"]
            dst_pid = r["per_destino_id"]
            denom = total_in_all - in_tot[src_pid]
            expected = (out_tot[src_pid] * in_tot[dst_pid] / denom) if denom > 0 else 0.0
            ratio_oe = round(obs / expected, 2) if expected > 0 else 0.0
            src_sig = sigla_by_pid[src_pid]
            dst_sig = sigla_by_pid[dst_pid]
            edges.append(
                NetworkEdgeItem(
                    source=src_sig,
                    target=dst_sig,
                    peso_abs=obs,
                    peso_circulacao_nova=int(r["peso_nova"] or 0),
                    razao_oe=ratio_oe,
                )
            )
            prev_w = g_und[src_sig][dst_sig]["weight"] if g_und.has_edge(src_sig, dst_sig) else 0
            g_und.add_edge(src_sig, dst_sig, weight=prev_w + obs)

        edges.sort(key=lambda e: (-e.peso_abs, e.source, e.target))
        max_dir_edges = n_nodes * (n_nodes - 1) if n_nodes > 1 else 1
        densidade = round(len(edges) / max_dir_edges, 4)
        mod_q = 0.0
        if g_und.number_of_edges() > 0:
            try:
                comms = nx.community.louvain_communities(g_und, weight="weight", seed=42)
                mod_q = round(float(nx.community.modularity(g_und, comms, weight="weight")), 3)
            except Exception:
                mod_q = 0.0

        transitions_out.append(
            NetworkTransitionItem(
                id=f"{po}_{pd_c}",
                codigo=f"{po} → {pd_c}",
                rotulo=f"{p_labels[po]} → {p_labels[pd_c]}",
                autores_circulantes=aut_by_tr.get((po, pd_c), 0),
                arestas_ativas=len(edges),
                densidade=densidade,
                modularidade_q=mod_q,
                edges=edges,
            )
        )

    return NetworkResponse(
        esquema_id=resolved,
        subset="6 estritos" if only_strict_6 else "17 periódicos",
        config_hash=cfg.config_hash[:12],
        janela_temporal=f"{scheme.jaccard_year_range[0]}–{scheme.jaccard_year_range[1]}",
        nodes=nodes,
        transitions=transitions_out,
    )


@router.get("/jaccard", response_model=JaccardMatrixResponse)
def get_gold_jaccard(
    esquema_id: str = Query(default="bienal_2016_2025"),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> JaccardMatrixResponse:
    cfg = load_config()
    resolved = _resolve_scheme_id(conn, esquema_id)

    j_rows = conn.execute(
        "SELECT per_id, sigla, titulo FROM periodico WHERE in_corpus_17 = 1 ORDER BY per_id"
    ).fetchall()
    journals = [
        JaccardJournalItem(per_id=r["per_id"], sigla=str(r["sigla"]).upper(), titulo=r["titulo"])
        for r in j_rows
    ]
    pid_index = {j.per_id: idx for idx, j in enumerate(journals)}
    n = len(journals)

    matrix: list[list[JaccardCellItem]] = [
        [
            JaccardCellItem(value=None if i == j else 0.0, sharedAuthors=0, n_a=0, n_b=0, uniao=0)
            for j in range(n)
        ]
        for i in range(n)
    ]

    rows = conn.execute(
        """
        SELECT per_a_id, per_b_id, n_a, n_b, intersecao, uniao, jaccard, periodo_escopo
        FROM gold_jaccard
        WHERE esquema_id = ? AND entidade_tipo = 'autor'
        """,
        (resolved,),
    ).fetchall()
    periodo_escopo = str(rows[0]["periodo_escopo"]) if rows else "2016–2025"

    for r in rows:
        i = pid_index.get(r["per_a_id"])
        j = pid_index.get(r["per_b_id"])
        if i is None or j is None:
            continue
        is_diag = i == j
        matrix[i][j] = JaccardCellItem(
            value=None if is_diag else round(float(r["jaccard"]), 4),
            sharedAuthors=int(r["intersecao"] or 0),
            n_a=int(r["n_a"] or 0),
            n_b=int(r["n_b"] or 0),
            uniao=int(r["uniao"] or 0),
        )

    return JaccardMatrixResponse(
        esquema_id=resolved,
        periodo_escopo=periodo_escopo,
        config_hash=cfg.config_hash[:12],
        journals=journals,
        matrix=matrix,
    )


@router.get("/abductive", response_model=AbductiveBoardResponse)
def get_gold_abductive(
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> AbductiveBoardResponse:
    items = list_abductive_hypotheses(conn)
    if not items:
        seed_bloco1_candidate_hypotheses(conn)
        items = list_abductive_hypotheses(conn)

    evid_cards: list[AbductiveItemCard] = []
    hip_cards: list[AbductiveItemCard] = []
    conc_cards: list[AbductiveItemCard] = []
    test_cards: list[AbductiveItemCard] = []

    for h in items:
        hid = h["hip_id"]
        for e_idx, ev in enumerate(h["evidencias_empiricas"], start=1):
            desc = str(ev.get("valor") or "")
            if ev.get("ressalva"):
                desc += f" (Ressalva: {ev['ressalva']})"
            evid_cards.append(
                AbductiveItemCard(
                    codigo=f"EV-{hid.split('-')[-1]}.{e_idx}",
                    titulo=str(ev.get("indicador") or h["titulo"]),
                    descricao=desc,
                    evidencia_ref=str(ev.get("fonte") or hid),
                )
            )
        hip_cards.append(
            AbductiveItemCard(
                codigo=hid,
                titulo=h["titulo"],
                descricao=h["hipotese_explicativa"],
                evidencia_ref=f"Status: {h['status']}",
            )
        )
        for c_idx, hc in enumerate(h["hipoteses_concorrentes"], start=1):
            conc_cards.append(
                AbductiveItemCard(
                    codigo=f"HC-{hid.split('-')[-1]}.{c_idx}",
                    titulo=f"Concorrente a {hid}",
                    descricao=hc,
                    evidencia_ref=hid,
                )
            )
        for t_idx, tc in enumerate(h["testes_complementares"], start=1):
            test_cards.append(
                AbductiveItemCard(
                    codigo=f"TC-{hid.split('-')[-1]}.{t_idx}",
                    titulo=f"Teste para {hid}",
                    descricao=tc,
                    evidencia_ref=hid,
                )
            )

    blocks = [
        AbductiveBlock(
            id="evidencias",
            variante="navy",
            titulo="1. Evidências Empíricas Observadas",
            subtitulo="Fatos auditados diretamente nas camadas Silver e Gold (com ressalvas explícitas)",
            itens=evid_cards,
        ),
        AbductiveBlock(
            id="hipoteses",
            variante="teal",
            titulo="2. Hipóteses Explicativas Principais",
            subtitulo="Inferências abdutivas rastreadas às evidências empíricas do Bloco I–V",
            itens=hip_cards,
        ),
        AbductiveBlock(
            id="concorrentes",
            variante="amber",
            titulo="3. Hipóteses Concorrentes",
            subtitulo="Explicações alternativas (viés de cobertura, volume editorial, produtividade)",
            itens=conc_cards,
        ),
        AbductiveBlock(
            id="testes",
            variante="dashed",
            titulo="4. Testes Complementares Necessários",
            subtitulo="Protocolos de verificação pendentes antes de afirmação causal (somente leitura)",
            itens=test_cards,
        ),
    ]
    return AbductiveBoardResponse(blocks=blocks, total_hypotheses=len(items))


class NullModelRequest(BaseModel):
    esquema_id: str = "bienal_2016_2025"
    n_permutations: int = Field(default=200, ge=20, le=1000)
    seed: int = Field(default=42)
    only_orcid_confirmed: bool = False


class CustomSchemePeriodInput(BaseModel):
    code: str = Field(..., min_length=1)
    label: Optional[str] = None
    start_year: int = Field(..., ge=1990, le=2035)
    end_year: int = Field(..., ge=1990, le=2035)


class CreateSchemeRequest(BaseModel):
    esquema_id: str = Field(..., min_length=3)
    nome: str = Field(..., min_length=3)
    descricao: str = ""
    periods: list[CustomSchemePeriodInput] = Field(..., min_length=2)
    jaccard_range: tuple[int, int] = (2015, 2025)


@router.get("/sensitivity")
def get_sensitivity_analysis(
    esquema_id: str = Query(default="bienal_2016_2025"),
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> dict[str, Any]:
    resolved = _resolve_scheme_id(conn, esquema_id)
    scheme = load_periodization_scheme(conn, resolved)
    return run_sensitivity_analysis(conn, scheme)


@router.post("/null-model")
def run_null_model_endpoint(
    payload: NullModelRequest,
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> dict[str, Any]:
    resolved = _resolve_scheme_id(conn, payload.esquema_id)
    scheme = load_periodization_scheme(conn, resolved)
    return run_permutation_null_model(
        conn,
        scheme,
        n_permutations=payload.n_permutations,
        seed=payload.seed,
        only_orcid_confirmed=payload.only_orcid_confirmed,
    )


@router.post("/schemes")
def create_custom_scheme_endpoint(
    payload: CreateSchemeRequest,
    conn: Any = Depends(get_db),
    _reviewer: str = Depends(get_active_reviewer),
) -> dict[str, Any]:
    try:
        eid = save_custom_periodization_scheme(
            conn,
            esquema_id=payload.esquema_id,
            nome=payload.nome,
            periods=[p.model_dump() for p in payload.periods],
            jaccard_range=payload.jaccard_range,
            descricao=payload.descricao,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"esquema_id": eid, "nome": payload.nome.strip()}
