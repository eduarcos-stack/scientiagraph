"""Módulo de interpretação abdutiva estruturada (§11 / Bloco V — Etapa 13).

Separa obrigatoriamente:
1. Evidências empíricas observadas (com referência rastreável a tabela/métrica).
2. Hipótese explicativa principal.
3. Hipóteses concorrentes (explicações alternativas a confrontar).
4. Testes complementares necessários para discriminar entre hipóteses.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from scientiagraph.db.connection import utc_now_iso


HypothesisStatus = Literal["em_avaliacao", "corroborada", "refutada", "inconclusiva"]


class EmpiricalEvidenceItem(BaseModel):
    fonte: str
    indicador: str
    valor: str
    ressalva: Optional[str] = None


class AbductiveHypothesisInput(BaseModel):
    hip_id: Optional[str] = None
    titulo: str = Field(min_length=5)
    evidencias_empiricas: list[EmpiricalEvidenceItem] = Field(min_length=1)
    hipotese_explicativa: str = Field(min_length=10)
    hipoteses_concorrentes: list[str] = Field(min_length=1)
    testes_complementares: list[str] = Field(min_length=1)
    status: HypothesisStatus = "em_avaliacao"
    autor: str = "grupo_pbl3"


def save_abductive_hypothesis(
    conn: sqlite3.Connection,
    item: AbductiveHypothesisInput,
) -> str:
    """Persiste (ou atualiza) uma hipótese abdutiva estruturada em gold_hipotese_abdutiva."""
    now = utc_now_iso()
    hip_id = item.hip_id or f"HIP-{uuid.uuid4().hex[:10]}"
    conn.execute(
        """
        INSERT INTO gold_hipotese_abdutiva (
            hip_id, titulo, evidencias_empiricas_json, hipotese_explicativa,
            hipoteses_concorrentes_json, testes_complementares_json,
            status, autor, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(hip_id) DO UPDATE SET
            titulo = excluded.titulo,
            evidencias_empiricas_json = excluded.evidencias_empiricas_json,
            hipotese_explicativa = excluded.hipotese_explicativa,
            hipoteses_concorrentes_json = excluded.hipoteses_concorrentes_json,
            testes_complementares_json = excluded.testes_complementares_json,
            status = excluded.status,
            updated_at = excluded.updated_at
        """,
        (
            hip_id,
            item.titulo,
            json.dumps([e.model_dump() for e in item.evidencias_empiricas], ensure_ascii=False),
            item.hipotese_explicativa,
            json.dumps(item.hipoteses_concorrentes, ensure_ascii=False),
            json.dumps(item.testes_complementares, ensure_ascii=False),
            item.status,
            item.autor,
            now,
            now,
        ),
    )
    conn.commit()
    return hip_id


def list_abductive_hypotheses(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM gold_hipotese_abdutiva ORDER BY hip_id"
    ).fetchall()
    out = []
    for r in rows:
        out.append(
            {
                "hip_id": r["hip_id"],
                "titulo": r["titulo"],
                "evidencias_empiricas": json.loads(r["evidencias_empiricas_json"]),
                "hipotese_explicativa": r["hipotese_explicativa"],
                "hipoteses_concorrentes": json.loads(r["hipoteses_concorrentes_json"]),
                "testes_complementares": json.loads(r["testes_complementares_json"]),
                "status": r["status"],
                "autor": r["autor"],
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
        )
    return out


def seed_bloco1_candidate_hypotheses(conn: sqlite3.Connection) -> list[str]:
    """Pré-registra como 'em_avaliacao' as 4 hipóteses candidatas documentadas no Bloco I (p.13),
    sem gerar conclusões científicas fictícias."""
    candidates = [
        AbductiveHypothesisInput(
            hip_id="HIP-B1-01",
            titulo="Reclassificação Qualis 2021–2024 como indutora de redirecionamento de submissões",
            evidencias_empiricas=[
                EmpiricalEvidenceItem(
                    fonte="Bloco I §1.1 (Sucupira)",
                    indicador="Volatilidade Qualis",
                    valor="RDBCI (A3->A1), BJIS (A4->A1), Liinc (A3->A1), CIINF/AtoZ/Logeion/P2P (A4->A2)",
                    ressalva="Efeito sobre circulação requer validação pós-curadoria integral de autores e 17 periódicos.",
                )
            ],
            hipotese_explicativa="A ascensão de periódicos para estratos A1/A2 no ciclo 2021–2024 alterou o saldo líquido de atração de autores (entradas > saídas) em P4/P5.",
            hipoteses_concorrentes=[
                "Aumento de volume editorial (adoção de fluxo contínuo) explica mecanicamente o aumento de entradas sem mudança de preferência.",
                "Expansão da cobertura de ORCID a partir de 2019–2021 eleva artificialmente as transições detectadas antes da curadoria humana.",
            ],
            testes_complementares=[
                "Comparar razão Observado ÷ Esperado e z-score do modelo nulo por permutação (controlando volume) antes e depois de 2021.",
                "Executar análise de sensibilidade apenas com autores ORCID-confirmados e após curadoria dos candidatos multi-evidência.",
            ],
            status="em_avaliacao",
            autor="Bloco I (p.13)",
        ),
        AbductiveHypothesisInput(
            hip_id="HIP-B1-02",
            titulo="Efeito de dossiês temáticos na circulação pontual entre periódicos",
            evidencias_empiricas=[
                EmpiricalEvidenceItem(
                    fonte="Silver (artigo.em_dossie)",
                    indicador="Presença de seções temáticas e dossiês",
                    valor="Dossiês identificados em EB, I&I, RDBCI, CIINF, AtoZ, BJIS, Liinc, MI, RBBD e Transinformação",
                    ressalva="Mensuração causal pendente de controle por variável em_dossie nas transições.",
                )
            ],
            hipotese_explicativa="Picos de circulação nova em transições específicas resultam da publicação de dossiês temáticos que atraem redes de coautoria externas ao periódico.",
            hipoteses_concorrentes=[
                "Circulação decorre de integração contínua da comunidade de CI, independentemente de chamadas temáticas.",
            ],
            testes_complementares=[
                "Recalcular movimentações excluindo artigos com em_dossie = 1 e medir variação no peso das arestas.",
                "Cruzar picos de circulação nova com afinidade temática e datas de publicação dos dossiês.",
            ],
            status="em_avaliacao",
            autor="Bloco I (p.13)",
        ),
        AbductiveHypothesisInput(
            hip_id="HIP-B1-03",
            titulo="Variações de volume e reconfiguração de fluxos no biênio pandêmico (2020–2021)",
            evidencias_empiricas=[
                EmpiricalEvidenceItem(
                    fonte="Gold (evolucao_temporal)",
                    indicador="Série anual de artigos 2015–2025",
                    valor="Oscilações acentuadas em 2020–2021 (ex.: queda abrupta da I&S de 75 em 2020 para 7 em 2021; pico em I&I e MI)",
                    ressalva="Pendente incorporação auditada de Em Questão e PCI.",
                )
            ],
            hipotese_explicativa="Choques de volume editorial em 2020–2021 (como a retração da I&S) deslocaram autores recorrentes para outros títulos do núcleo.",
            hipoteses_concorrentes=[
                "Mudanças de política editorial e adoção de publicação contínua independentes da pandemia explicam o deslocamento.",
            ],
            testes_complementares=[
                "Acompanhar trajetórias individuais (migração vs saída) dos autores presentes na I&S em P2/P3 durante P4/P5.",
                "Verificar se a razão Observado ÷ Esperado neutraliza o efeito de volume.",
            ],
            status="em_avaliacao",
            autor="Bloco I (p.13)",
        ),
        AbductiveHypothesisInput(
            hip_id="HIP-B1-04",
            titulo="Associação entre centralidade em coautoria e circulação entre periódicos",
            evidencias_empiricas=[
                EmpiricalEvidenceItem(
                    fonte="Gold (coautoria × circulação)",
                    indicador="Correlação de Spearman (grau/força na coautoria vs nº de periódicos)",
                    valor="Calculada dinamicamente em run-analytics (Objetivo Específico 5)",
                    ressalva="Confirmar estabilidade da correlação com peso inteiro vs fracionado e pós-desambiguação humana.",
                )
            ],
            hipotese_explicativa="Autores com maior capital relacional em redes de coautoria circulam por mais periódicos porque colaboram com grupos ligados a diferentes nichos editoriais.",
            hipoteses_concorrentes=[
                "Efeito puramente mecânico de produtividade: autores com mais artigos têm maior probabilidade tanto de ter mais coautores quanto de aparecer em mais periódicos.",
            ],
            testes_complementares=[
                "Estimar correlação parcial controlando pelo número total de artigos do autor.",
                "Comparar peso de coautoria inteiro vs fracionado (DIV-M8).",
            ],
            status="em_avaliacao",
            autor="Bloco I (Obj. 5)",
        ),
    ]
    return [save_abductive_hypothesis(conn, c) for c in candidates]


def build_abductive_markdown(conn: sqlite3.Connection) -> str:
    items = list_abductive_hypotheses(conn)
    lines = ["# Quadro de Interpretação Abdutiva (ScientiaGraph — Etapa 13)\n"]
    for h in items:
        lines.append(f"## {h['hip_id']} — {h['titulo']} (`{h['status']}`)\n")
        lines.append("### Evidências empíricas")
        for ev in h["evidencias_empiricas"]:
            ress = f" *(Ressalva: {ev['ressalva']})*" if ev.get("ressalva") else ""
            lines.append(f"- **{ev['fonte']} — {ev['indicador']}:** {ev['valor']}{ress}")
        lines.append("\n### Hipótese explicativa")
        lines.append(h["hipotese_explicativa"])
        lines.append("\n### Hipóteses concorrentes")
        for hc in h["hipoteses_concorrentes"]:
            lines.append(f"- {hc}")
        lines.append("\n### Testes complementares")
        for tc in h["testes_complementares"]:
            lines.append(f"- {tc}")
        lines.append("\n---\n")
    return "\n".join(lines)


def export_abductive_markdown(conn: sqlite3.Connection, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(build_abductive_markdown(conn), encoding="utf-8")
    return dest
