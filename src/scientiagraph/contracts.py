"""Contratos Pydantic de entrada e saída dos módulos do ScientiaGraph (Sprint 1)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


FileRole = Literal[
    "planilha_principal",
    "pacote_zip",
    "entrada_pre_auditoria",
    "csv_tabela",
    "csv_consolidado",
    "controle_auditoria",
    "config_json",
    "dado_bruto",
    "outro",
]

CompatibilityStatus = Literal[
    "compativel",
    "compativel_com_aliases",
    "incompativel",
    "informativa",
]

Severity = Literal["erro", "alerta", "info"]


class ScanRequest(BaseModel):
    source_folder: Path
    inspect_zips: bool = True
    include_extensions: tuple[str, ...] = (".xlsx", ".csv", ".json", ".zip")


class DiscoveredFile(BaseModel):
    arquivo_id: str
    caminho_relativo: str
    caminho_absoluto: str
    nome_arquivo: str
    extensao: str
    tamanho_bytes: int
    sha256: str
    parent_zip_arquivo_id: Optional[str] = None
    caminho_no_zip: Optional[str] = None
    papel_detectado: FileRole
    periodico_inferido: Optional[str] = None
    eh_duplicata_conteudo: bool = False
    canonical_arquivo_id: Optional[str] = None


class ScanResult(BaseModel):
    source_folder: str
    files: list[DiscoveredFile]
    summary_by_role: dict[str, int]
    duplicate_count: int
    warnings: list[str] = Field(default_factory=list)


class SheetCompatibility(BaseModel):
    esquema_id: str
    arquivo_id: str
    nome_arquivo: str
    caminho_relativo: str
    aba_ou_tabela: str
    papel_aba: Optional[str] = None
    n_linhas: int
    n_colunas: int
    colunas: list[str]
    mapeamento_resolvido: dict[str, str]
    colunas_nao_mapeadas: list[str]
    colunas_obrigatorias_faltantes: list[str]
    status_compatibilidade: CompatibilityStatus
    observacoes: Optional[str] = None


class CompatibilityReport(BaseModel):
    generated_at: str
    source_folder: str
    total_files_inspected: int
    compatible_files: int
    incompatible_files: int
    sheets: list[SheetCompatibility]
    journal_coverage_detected: list[str]
    missing_corpus_17_journals: list[str]
    warnings: list[str] = Field(default_factory=list)


class BronzeIngestSummary(BaseModel):
    run_id: str
    files_registered: int
    files_skipped_duplicate: int
    schemas_registered: int
    raw_rows_inserted: int
    raw_rows_already_present: int


class ParsedArticle(BaseModel):
    numero_linha: int
    id_editorial: str
    titulo_original: Optional[str] = None
    titulo_normalizado: Optional[str] = None
    titulo_en: Optional[str] = None
    autores_texto: Optional[str] = None
    n_autores_informado: Optional[int] = None
    kw_pt: Optional[str] = None
    kw_outros: Optional[str] = None
    doi_original: Optional[str] = None
    doi_normalizado: Optional[str] = None
    doi_fonte: Optional[str] = None
    data_publicacao: Optional[str] = None
    secao_original: Optional[str] = None
    edicao_original: Optional[str] = None
    titulo_edicao: Optional[str] = None
    url_edicao: Optional[str] = None
    ano_original: Optional[str] = None
    ano_extraido: Optional[int] = None
    volume: Optional[str] = None
    numero: Optional[str] = None
    paginas: Optional[str] = None
    idioma_original: Optional[str] = None
    idioma_iso639_1: Optional[str] = None
    url_artigo: Optional[str] = None
    id_oai: Optional[str] = None
    fontes: Optional[str] = None
    data_coleta: Optional[str] = None
    extras: dict[str, Any] = Field(default_factory=dict)
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class ParsedAuthorship(BaseModel):
    numero_linha: int
    id_autoria: str
    id_artigo: str
    ordem: Optional[int] = None
    nome_publicado: Optional[str] = None
    nome_oai: Optional[str] = None
    nome_normalizado: Optional[str] = None
    afiliacao_original: Optional[str] = None
    afiliacao_ausente: bool = False
    n_afiliacoes_informado: Optional[int] = None
    fonte_afiliacao: Optional[str] = None
    orcid_original: Optional[str] = None
    orcid_normalizado: Optional[str] = None
    orcid_valido_iso7064: Optional[bool] = None
    fonte_orcid: Optional[str] = None
    data_coleta: Optional[str] = None
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class ParsedKeyword(BaseModel):
    numero_linha: int
    id_artigo: str
    ordem: Optional[int] = None
    termo_original: Optional[str] = None
    termo_normalizado: Optional[str] = None
    idioma_declarado: Optional[str] = None
    idioma_iso639_1: Optional[str] = None
    flag_termo_composto: bool = False
    fonte: Optional[str] = None
    data_coleta: Optional[str] = None
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class ParsedIssue(BaseModel):
    numero_linha: int
    edicao: str
    url_edicao: Optional[str] = None
    n_artigos_informado: Optional[int] = None
    titulo_edicao: Optional[str] = None
    observacao: Optional[str] = None
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class ParsedJournalDataset(BaseModel):
    per_sigla: str
    arquivo_id: str
    nome_arquivo: str
    artigos: list[ParsedArticle] = Field(default_factory=list)
    autorias: list[ParsedAuthorship] = Field(default_factory=list)
    palavras_chave: list[ParsedKeyword] = Field(default_factory=list)
    edicoes: list[ParsedIssue] = Field(default_factory=list)
    parse_warnings: list[str] = Field(default_factory=list)


class SilverLoadSummary(BaseModel):
    run_id: str
    journals_loaded: int
    issues_upserted: int
    editorial_records_upserted: int
    articles_upserted: int
    authorships_upserted: int
    affiliations_upserted: int
    keywords_upserted: int
    orphan_authorships: int = 0
    orphan_keywords: int = 0


class ValidationFinding(BaseModel):
    achado_id: str
    entidade_tipo: str
    entidade_id: str
    per_id: Optional[str] = None
    regra_codigo: str
    severidade: Severity
    campo: Optional[str] = None
    valor_observado: Optional[str] = None
    mensagem: str


class JournalQualityMetrics(BaseModel):
    per_id: str
    sigla: str
    titulo: str
    n_artigos: int
    n_autorias: int
    n_palavras_chave: int
    n_edicoes: int
    media_autores_por_artigo: float
    artigos_com_doi: int
    pct_doi: float
    artigos_com_kw_pt: int
    pct_kw_pt: float
    artigos_com_url_edicao: int
    pct_url_edicao: float
    autorias_com_afiliacao: int
    pct_afiliacao: float
    marca_vies_institucional: bool
    autorias_com_orcid: int
    pct_orcid: float
    autorias_orcid_invalido: int
    artigos_fora_recorte_ano: int
    artigos_secao_revisao: int
    artigos_secao_inelegivel: int
    anos_cobertos: list[int]


class ValidationReport(BaseModel):
    run_id: str
    generated_at: str
    total_findings: int
    by_severity: dict[str, int]
    by_rule: dict[str, int]
    journal_metrics: list[JournalQualityMetrics]
    findings_sample: list[ValidationFinding] = Field(default_factory=list)


class DeduplicationReport(BaseModel):
    run_id: str
    exact_doi_candidates: int
    exact_oai_candidates: int
    similar_title_candidates: int
    total_candidates_registered: int
