/** Contratos TypeScript canônicos da API `/api/v1/...` do ScientiaGraph. */

export type LayerStratum = 'bronze' | 'silver' | 'gold';

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface HealthResponse {
  status: 'ok';
  version: string;
  backend: 'sqlite' | 'postgres';
  auth_required: boolean;
  articles_count: number;
  journals_active: number;
}

export interface LoginResponse {
  token: string;
  reviewer: string;
  backend: 'sqlite' | 'postgres';
  auth_required: boolean;
}

export interface CorpusTotals {
  artigos: number;
  artigos_elegiveis: number;
  autorias: number;
  periodicos: number;
  periodicos_ativos: number;
  regras_validacao: number;
  val008_abertos: number;
  alertas_abertos: number;
  cobertura_institucional_media_pct: number | null;
  cobertura_orcid_media_pct: number | null;
  periodicos_com_doi: number;
  janela_temporal: string;
  config_hash: string;
}

export interface JournalCoverageRow {
  per_id: string;
  sigla: string;
  titulo: string;
  qualis_2021_2024: string | null;
  in_strict_6_subset: boolean;
  instituicao_editora: string | null;
  issn: string | null;
  artigos: number;
  autorias: number;
  cobertura_institucional_pct: number | null;
  cobertura_doi_pct: number | null;
  cobertura_orcid_pct: number | null;
  cobertura_kw_pct: number | null;
  val008_abertos: number;
  url_portal: string | null;
  url_acervo_ojs: string | null;
  nota_metodologica: string | null;
}

export interface ValidationRuleSummary {
  codigo: string;
  nome: string;
  severidade: 'erro' | 'alerta' | 'info';
  ocorrencias_abertas: number;
  descricao: string;
}

export interface QualityDashboardResponse {
  totals: CorpusTotals;
  journals: JournalCoverageRow[];
  rules: ValidationRuleSummary[];
}

export interface HumanValidationMeta {
  revisor: string;
  utc: string;
  dec_id: string;
}

export interface ProvenanceBlockII {
  fonte_coleta: string | null;
  arquivo_origem: string | null;
  linha_planilha: number | null;
  data_coleta_utc: string | null;
  versao_pipeline: string | null;
  regras_aplicadas: string[];
  sha256: string | null;
  fonte_registro: string | null;
  status_validacao: string | null;
  validado_por: string | null;
}

export interface ForensicArticleRecord {
  art_id: string;
  autor_id: string | null;
  journal_sigla: string;
  journal_titulo: string;
  ano: number | null;
  periodo: string | null;
  titulo_observado: string | null;
  titulo_normalizado: string | null;
  autor_observado: string | null;
  autor_normalizado: string | null;
  afiliacao_observada: string | null;
  afiliacao_normalizada: string | null;
  orcid_observado: string | null;
  orcid_normalizado: string | null;
  doi_observado: string | null;
  doi_normalizado: string | null;
  palavras_chave_observadas: string | null;
  palavras_chave_normalizadas: string[] | null;
  url_ojs: string | null;
  url_acervo_ojs: string | null;
  url_fasciculo: string | null;
  status_epistemico: 'validado_humano' | 'conflito_val008' | 'pendente_revisao';
  val008_detalhe: string | null;
  validacao_humana: HumanValidationMeta | null;
}

export interface ProvenanceResponse extends ForensicArticleRecord {
  proveniencia_bloco2: ProvenanceBlockII;
  payload_bronze_json: Record<string, unknown> | null;
}

export interface BatchCurationVariant {
  id: string;
  rotulo_observado: string;
  escore_similaridade: number;
  ocorrencias_autorias: number;
  artigos_afetados: number;
  periodicos_presentes: string[];
  selecionado_padrao: boolean;
  sigla?: string | null;
  ror_id?: string | null;
  pais?: string | null;
}

export interface BatchCurationCluster {
  cluster_id: string;
  tipo: 'instituicao' | 'palavra_chave';
  canonico_id: string;
  canonico_proposto: string;
  algoritmo: 'Fingerprint' | 'N-Gram' | 'RapidFuzz';
  escore_cluster: number;
  status: 'pendente' | 'aprovado';
  variantes: BatchCurationVariant[];
  sugestao_externa: {
    read_only: boolean;
    fonte: string;
    modelo_ia: string;
    rotulo_sugerido: string;
    identificador_externo: string | null;
    pais_ou_escopo: string | null;
    url_externa: string | null;
    racional_ia: string;
  };
  aprovacao?: {
    dec_id: string;
    revisor: string;
    utc: string;
    justificativa: string;
    variantes_fundidas: string[];
  };
}

export interface DecisionResponse {
  dec_id: string;
  status: string;
  revisor: string;
  utc: string;
  merged_count: number;
  reassigned_occurrences: number;
  message: string;
}

export interface AuditDecisionRecord {
  dec_id: string;
  tela_origem: string;
  acao: string;
  entidade_tipo: string;
  entidade_alvo: string;
  revisor: string;
  utc: string;
  justificativa: string;
  impacto_resumo: string;
  antes: string[];
  depois: string;
  status: 'ativa' | 'revertida';
  revertida_em_utc?: string | null;
  revertida_por_decisao_id?: string | null;
  cluster_id?: string;
}

export interface FixedNetworkNode {
  per_id: string;
  sigla: string;
  titulo: string;
  qualis: string | null;
  x: number;
  y: number;
  artigos_periodo: number;
}

export interface NetworkTransitionEdge {
  source: string;
  target: string;
  peso_abs: number;
  peso_circulacao_nova: number;
  razao_oe: number;
}

export interface DirectedNetworkTransition {
  id: string;
  codigo: string;
  rotulo: string;
  autores_circulantes: number;
  arestas_ativas: number;
  densidade: number;
  modularidade_q: number;
  edges: NetworkTransitionEdge[];
}

export interface NetworkResponse {
  esquema_id: string;
  subset: string;
  config_hash: string;
  janela_temporal: string;
  nodes: FixedNetworkNode[];
  transitions: DirectedNetworkTransition[];
}

export interface JaccardJournalItem {
  per_id: string;
  sigla: string;
  titulo: string;
}

export interface JaccardCellItem {
  value: number | null;
  sharedAuthors: number;
  n_a: number;
  n_b: number;
  uniao: number;
}

export interface JaccardMatrixResponse {
  esquema_id: string;
  periodo_escopo: string;
  config_hash: string;
  journals: JaccardJournalItem[];
  matrix: JaccardCellItem[][];
}

export interface AbductiveItemCard {
  codigo: string;
  titulo: string;
  descricao: string;
  evidencia_ref: string;
}

export interface AbductiveBlock {
  id: string;
  variante: 'navy' | 'teal' | 'amber' | 'dashed';
  titulo: string;
  subtitulo: string;
  itens: AbductiveItemCard[];
}

export interface AbductiveBoardResponse {
  blocks: AbductiveBlock[];
  total_hypotheses: number;
}
