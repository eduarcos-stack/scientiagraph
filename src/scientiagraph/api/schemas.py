"""Schemas Pydantic v2 da API REST `/api/v1/...` do ScientiaGraph.

Garantias epistêmicas:
- Valores ausentes na fonte trafegam explicitamente como `None` (JSON `null`), nunca `0` nem `""`.
- Sugestões de IA / APIs externas sempre expõem `read_only: bool = True`.
- Toda ação de curadoria/reversão exige `reviewer` e `justification` não vazios.
"""

from __future__ import annotations

from typing import Any, Generic, Literal, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Health & Auth
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    version: str
    backend: Literal["sqlite", "postgres"]
    auth_required: bool
    articles_count: int
    journals_active: int


class LoginRequest(BaseModel):
    reviewer: str = Field(..., min_length=2, max_length=120)
    password: str = Field(default="")


class LoginResponse(BaseModel):
    token: str
    reviewer: str
    backend: Literal["sqlite", "postgres"]
    auth_required: bool


class MeResponse(BaseModel):
    reviewer: str
    backend: Literal["sqlite", "postgres"]
    auth_required: bool


# ---------------------------------------------------------------------------
# Tela 1 — Dashboard de Qualidade
# ---------------------------------------------------------------------------


class JournalCoverageItem(BaseModel):
    per_id: str
    sigla: str
    titulo: str
    qualis_2021_2024: Optional[str] = None
    in_strict_6_subset: bool = False
    instituicao_editora: Optional[str] = None
    issn: Optional[str] = None
    artigos: int
    autorias: int
    cobertura_institucional_pct: Optional[float] = None
    cobertura_doi_pct: Optional[float] = None
    cobertura_orcid_pct: Optional[float] = None
    cobertura_kw_pct: Optional[float] = None
    val008_abertos: int
    url_portal: Optional[str] = None
    url_acervo_ojs: Optional[str] = None
    nota_metodologica: Optional[str] = None


class ValidationRuleSummary(BaseModel):
    codigo: str
    nome: str
    severidade: Literal["erro", "alerta", "info"]
    ocorrencias_abertas: int
    descricao: str


class CorpusTotals(BaseModel):
    artigos: int
    artigos_elegiveis: int
    autorias: int
    periodicos: int
    periodicos_ativos: int
    regras_validacao: int
    val008_abertos: int
    alertas_abertos: int
    cobertura_institucional_media_pct: Optional[float] = None
    cobertura_orcid_media_pct: Optional[float] = None
    periodicos_com_doi: int
    janela_temporal: str = "2015–2025"
    config_hash: str


class QualityDashboardResponse(BaseModel):
    totals: CorpusTotals
    journals: list[JournalCoverageItem]
    rules: list[ValidationRuleSummary]


# ---------------------------------------------------------------------------
# Tela 3 — Explorador Forense & Proveniência
# ---------------------------------------------------------------------------


class HumanValidationMeta(BaseModel):
    revisor: str
    utc: str
    dec_id: str


class ProvenanceBlockII(BaseModel):
    fonte_coleta: Optional[str] = None
    arquivo_origem: Optional[str] = None
    linha_planilha: Optional[int] = None
    data_coleta_utc: Optional[str] = None
    versao_pipeline: Optional[str] = None
    regras_aplicadas: list[str] = Field(default_factory=list)
    sha256: Optional[str] = None
    fonte_registro: Optional[str] = None
    status_validacao: Optional[str] = None
    validado_por: Optional[str] = None


class ArticleForensicItem(BaseModel):
    art_id: str
    autor_id: Optional[str] = None
    journal_sigla: str
    journal_titulo: str
    ano: Optional[int] = None
    periodo: Optional[str] = None
    titulo_observado: Optional[str] = None
    titulo_normalizado: Optional[str] = None
    autor_observado: Optional[str] = None
    autor_normalizado: Optional[str] = None
    afiliacao_observada: Optional[str] = None
    afiliacao_normalizada: Optional[str] = None
    orcid_observado: Optional[str] = None
    orcid_normalizado: Optional[str] = None
    doi_observado: Optional[str] = None
    doi_normalizado: Optional[str] = None
    palavras_chave_observadas: Optional[str] = None
    palavras_chave_normalizadas: Optional[list[str]] = None
    url_ojs: Optional[str] = None
    url_acervo_ojs: Optional[str] = None
    url_fasciculo: Optional[str] = None
    status_epistemico: Literal["validado_humano", "conflito_val008", "pendente_revisao"]
    val008_detalhe: Optional[str] = None
    validacao_humana: Optional[HumanValidationMeta] = None


class ProvenanceResponse(ArticleForensicItem):
    proveniencia_bloco2: ProvenanceBlockII
    payload_bronze_json: Optional[dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Telas 4 & 11 — Curadoria em Lote & Desambiguação
# ---------------------------------------------------------------------------


class ClusterVariantItem(BaseModel):
    id: str
    rotulo_observado: str
    escore_similaridade: float
    ocorrencias_autorias: int
    artigos_afetados: int
    periodicos_presentes: list[str]
    selecionado_padrao: bool = True
    sigla: Optional[str] = None
    ror_id: Optional[str] = None
    pais: Optional[str] = None


class ClusterExternalSuggestion(BaseModel):
    read_only: bool = True
    fonte: str
    modelo_ia: str
    rotulo_sugerido: str
    identificador_externo: Optional[str] = None
    pais_ou_escopo: Optional[str] = None
    url_externa: Optional[str] = None
    racional_ia: str


class ClusterApprovalMeta(BaseModel):
    dec_id: str
    revisor: str
    utc: str
    justificativa: str
    variantes_fundidas: list[str]


class ClusterItem(BaseModel):
    cluster_id: str
    tipo: Literal["instituicao", "palavra_chave"]
    canonico_id: str
    canonico_proposto: str
    algoritmo: Literal["Fingerprint", "N-Gram", "RapidFuzz"]
    escore_cluster: float
    status: Literal["pendente", "aprovado"] = "pendente"
    variantes: list[ClusterVariantItem]
    sugestao_externa: ClusterExternalSuggestion
    aprovacao: Optional[ClusterApprovalMeta] = None


class DecisionRequest(BaseModel):
    tipo: Literal["instituicao", "palavra_chave"] = "instituicao"
    canonical_id: str
    selected_variant_ids: list[str] = Field(..., min_length=2)
    canonical_label: str = Field(..., min_length=1)
    reviewer: str = Field(..., min_length=2)
    justification: str = Field(..., min_length=5)
    sigla: Optional[str] = None
    ror_id: Optional[str] = None
    pais: Optional[str] = None


class DecisionResponse(BaseModel):
    dec_id: str
    status: str
    revisor: str
    utc: str
    merged_count: int = 0
    reassigned_occurrences: int = 0
    message: str


class AuthorCandidateItem(BaseModel):
    cand_id: str
    entidade_a_id: str
    entidade_b_id: str
    score_deterministico: float
    regra_disparo: str
    status: str
    evidencias: dict[str, Any]
    sugestao_ia: Optional[dict[str, Any]] = None
    sugestao_ia_read_only: bool = True


class AuthorMergeRequest(BaseModel):
    cand_id: str
    decision: Literal["aprovado", "rejeitado", "adiado"]
    reviewer: str = Field(..., min_length=2)
    justification: str = Field(..., min_length=5)
    evidencia_fonte: Optional[str] = None


# ---------------------------------------------------------------------------
# Telas 7 & 8 — Camada Gold, Redes, Jaccard & Abdutivo
# ---------------------------------------------------------------------------


class SchemePeriodItem(BaseModel):
    code: str
    label: str
    start_year: int
    end_year: int


class PeriodizationSchemeItem(BaseModel):
    esquema_id: str
    nome: str
    descricao: Optional[str] = None
    eh_padrao: bool
    periods: list[SchemePeriodItem]
    jaccard_year_range: tuple[int, int]


class GoldConfigResponse(BaseModel):
    schemes: list[PeriodizationSchemeItem]
    default_scheme: str
    config_hash: str


class GoldRunRequest(BaseModel):
    esquema_id: str = "bienal_2016_2025"
    only_orcid_confirmed: bool = False
    only_strict_6: bool = False


class GoldRunResponse(BaseModel):
    run_id: str
    esquema_id: str
    presence_rows: int
    total_movements: int
    jaccard_active_journals: int


class NetworkNodeItem(BaseModel):
    per_id: str
    sigla: str
    titulo: str
    qualis: Optional[str] = None
    x: float
    y: float
    artigos_periodo: int


class NetworkEdgeItem(BaseModel):
    source: str
    target: str
    peso_abs: int
    peso_circulacao_nova: int
    razao_oe: float


class NetworkTransitionItem(BaseModel):
    id: str
    codigo: str
    rotulo: str
    autores_circulantes: int
    arestas_ativas: int
    densidade: float
    modularidade_q: float
    edges: list[NetworkEdgeItem]


class NetworkResponse(BaseModel):
    esquema_id: str
    subset: str
    config_hash: str
    janela_temporal: str
    nodes: list[NetworkNodeItem]
    transitions: list[NetworkTransitionItem]


class JaccardJournalItem(BaseModel):
    per_id: str
    sigla: str
    titulo: str


class JaccardCellItem(BaseModel):
    value: Optional[float] = None
    sharedAuthors: int
    n_a: int
    n_b: int
    uniao: int


class JaccardMatrixResponse(BaseModel):
    esquema_id: str
    periodo_escopo: str
    config_hash: str
    journals: list[JaccardJournalItem]
    matrix: list[list[JaccardCellItem]]


class AbductiveItemCard(BaseModel):
    codigo: str
    titulo: str
    descricao: str
    evidencia_ref: str


class AbductiveBlock(BaseModel):
    id: str
    variante: Literal["navy", "teal", "amber", "dashed"]
    titulo: str
    subtitulo: str
    itens: list[AbductiveItemCard]


class AbductiveBoardResponse(BaseModel):
    blocks: list[AbductiveBlock]
    total_hypotheses: int


# ---------------------------------------------------------------------------
# Telas 9 & 10 — Governança & Reversão
# ---------------------------------------------------------------------------


class DecisionHistoryItem(BaseModel):
    dec_id: str
    tela_origem: str
    acao: str
    entidade_tipo: str
    entidade_alvo: str
    revisor: str
    utc: str
    justificativa: str
    impacto_resumo: str
    antes: list[str]
    depois: str
    status: Literal["ativa", "revertida"]
    revertida_em_utc: Optional[str] = None
    revertida_por_decisao_id: Optional[str] = None


class RevertRequest(BaseModel):
    reviewer: str = Field(..., min_length=2)
    justification: str = Field(..., min_length=5)
