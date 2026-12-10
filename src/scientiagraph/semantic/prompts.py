"""Prompts versionados e schemas JSON estritos (Pydantic) para tarefas semânticas delimitadas (§8)."""

from __future__ import annotations

import json
from typing import Any, Literal, Optional, Type

from pydantic import BaseModel, Field


PROMPT_VERSIONS: dict[str, str] = {
    "reconciliacao_institucional": "sem_inst_v1.0.0",
    "equivalencia_terminologica": "sem_term_v1.0.0",
    "classificacao_tematica": "sem_tema_v1.0.0",
    "organizacao_evidencias_revisao": "sem_evid_v1.0.0",
}


class InstitutionReconciliationSuggestion(BaseModel):
    mesma_instituicao: Literal["sim", "nao", "incerto"]
    confianca: float = Field(ge=0.0, le=1.0)
    nome_canonico_sugerido: Optional[str] = None
    sigla_sugerida: Optional[str] = None
    eh_hierarquia_interna: bool = False
    justificativa_curta: str = Field(max_length=400)
    requer_revisao_humana: Literal[True] = True


class TermEquivalenceSuggestion(BaseModel):
    equivalentes: Literal["sim", "nao", "incerto"]
    relacao: Literal["sinonimo", "variante_grafica", "traducao", "mais_especifico", "distintos", "incerto"]
    termo_preferencial_sugerido: Optional[str] = None
    confianca: float = Field(ge=0.0, le=1.0)
    justificativa_curta: str = Field(max_length=400)
    requer_revisao_humana: Literal[True] = True


class ThematicClassificationSuggestion(BaseModel):
    categoria_sugerida: str = Field(max_length=120)
    confianca: float = Field(ge=0.0, le=1.0)
    termos_evidencia: list[str] = Field(default_factory=list, max_length=10)
    justificativa_curta: str = Field(max_length=400)
    requer_revisao_humana: Literal[True] = True


class EvidenceBriefSuggestion(BaseModel):
    resumo_evidencias: str = Field(max_length=500)
    evidencias_favoraveis: list[str] = Field(default_factory=list, max_length=8)
    evidencias_contrarias: list[str] = Field(default_factory=list, max_length=8)
    lacunas_verificacao: list[str] = Field(default_factory=list, max_length=8)
    prioridade_revisao: Literal["alta", "media", "baixa"]
    recomendacao_acao: Literal[
        "revisar_com_prioridade",
        "verificar_fonte_externa",
        "manter_separado_ate_prova",
    ]
    requer_revisao_humana: Literal[True] = True


TASK_SCHEMAS: dict[str, Type[BaseModel]] = {
    "reconciliacao_institucional": InstitutionReconciliationSuggestion,
    "equivalencia_terminologica": TermEquivalenceSuggestion,
    "classificacao_tematica": ThematicClassificationSuggestion,
    "organizacao_evidencias_revisao": EvidenceBriefSuggestion,
}


SYSTEM_PROMPTS: dict[str, str] = {
    "reconciliacao_institucional": (
        "Você é um assistente técnico de curadoria bibliográfica em Ciência da Informação. "
        "Avalie apenas os dois registros institucionais fornecidos. "
        "Regras estritas: (1) responda exclusivamente em JSON válido conforme o schema; "
        "(2) nunca invente ROR, siglas ou fatos ausentes; "
        "(3) em caso de dúvida use mesma_instituicao='incerto'; "
        "(4) requer_revisao_humana deve ser sempre true."
    ),
    "equivalencia_terminologica": (
        "Você é um assistente técnico de organização do conhecimento em Ciência da Informação. "
        "Avalie se dois termos de palavras-chave são equivalentes para vocabulário controlado. "
        "Regras estritas: (1) responda exclusivamente em JSON válido conforme o schema; "
        "(2) não invente definições externas; (3) em caso de dúvida use equivalentes='incerto'; "
        "(4) requer_revisao_humana deve ser sempre true."
    ),
    "classificacao_tematica": (
        "Você é um assistente técnico de indexação em Ciência da Informação. "
        "Sugira uma categoria temática dentre as categorias permitidas fornecidas na entrada, "
        "usando exclusivamente o título e as palavras-chave fornecidos. "
        "Se nenhuma categoria se aplicar com clareza, use 'INDEFINIDA_REVISAO'. "
        "Responda exclusivamente em JSON válido com requer_revisao_humana=true."
    ),
    "organizacao_evidencias_revisao": (
        "Você é um assistente técnico de auditoria científica. "
        "Organize de forma objetiva as evidências já fornecidas para apoiar a revisão humana de um candidato de reconciliação. "
        "PROIBIDO recomendar fusão automática apenas por semelhança de nome ou inventar dados externos. "
        "Responda exclusivamente em JSON válido com requer_revisao_humana=true."
    ),
}


def build_prompt_messages(task: str, input_payload: dict[str, Any]) -> tuple[str, str, str]:
    """Monta (prompt_versao, system_prompt, user_prompt) curtos para caber em num_ctx=2048."""
    if task not in TASK_SCHEMAS:
        raise ValueError(f"Tarefa semântica não permitida: '{task}'. Permitidas: {sorted(TASK_SCHEMAS)}")

    schema_cls = TASK_SCHEMAS[task]
    schema_hint = json.dumps(schema_cls.model_json_schema(), ensure_ascii=False)
    input_str = json.dumps(input_payload, ensure_ascii=False, sort_keys=True)
    user_prompt = (
        f"DADOS DE ENTRADA:\n{input_str}\n\n"
        f"SCHEMA JSON OBRIGATÓRIO:\n{schema_hint}\n\n"
        "Retorne apenas o objeto JSON preenchido, sem markdown e sem texto adicional."
    )
    return PROMPT_VERSIONS[task], SYSTEM_PROMPTS[task], user_prompt
