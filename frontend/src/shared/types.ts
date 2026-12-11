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

// ---------------------------------------------------------------------------
// Tela 2 — Corpus Bronze & Auditoria OJS / OAI-PMH
// ---------------------------------------------------------------------------

export interface BronzeFileItem {
  arquivo_id: string;
  nome_arquivo: string;
  caminho_relativo: string;
  extensao: string;
  tamanho_bytes: number;
  sha256: string;
  papel_detectado: string;
  periodico_inferido: string | null;
  eh_duplicata_conteudo: boolean;
  ingested_at: string;
}

export interface PipelineRunItem {
  run_id: string;
  stage: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  config_hash: string;
  code_version: string;
  notes: string | null;
}

export interface MethodologicalDivergenceItem {
  div_id: string;
  codigo: string;
  categoria: string;
  titulo: string;
  descricao: string;
  fontes_conflitantes: string;
  status: string;
  decisao_pesquisador: string | null;
  decidido_por: string | null;
  decidido_em: string | null;
}

export interface JournalPortalItem {
  per_id: string;
  sigla: string;
  titulo: string;
  url_portal: string | null;
  url_acervo_ojs: string | null;
  url_edicao_atual: string | null;
  endpoint_oai: string | null;
  url_oai_identify: string | null;
  fasciculos_banco: number;
  artigos_banco: number;
}

export interface BronzeOverviewResponse {
  total_files: number;
  unique_sha256: number;
  duplicate_files: number;
  total_raw_rows: number;
  files: BronzeFileItem[];
  runs: PipelineRunItem[];
  divergences: MethodologicalDivergenceItem[];
  portals: JournalPortalItem[];
}

export interface OjsComparisonRow {
  status_confronto: 'presente_em_ambos' | 'somente_no_portal' | 'somente_no_banco';
  ano: number | null;
  rotulo_portal: string | null;
  rotulo_banco: string | null;
  n_artigos_banco: number;
  url_edicao: string | null;
}

export interface OjsByYearRow {
  ano: number;
  fasciculos_portal: number;
  fasciculos_banco: number;
  somente_no_portal: number;
  artigos_banco: number;
}

export interface OjsAuditResponse {
  per_id: string;
  sigla: string;
  titulo: string;
  archive_url: string | null;
  pages_fetched: number;
  portal_issues_total: number;
  errors: string[];
  comparison: {
    per_id: string;
    recorte_anos: string;
    counts: {
      presente_em_ambos: number;
      somente_no_portal: number;
      somente_no_banco: number;
    };
    rows: OjsComparisonRow[];
    by_year: OjsByYearRow[];
  };
  oai_sample: Record<string, unknown> | null;
  read_only: boolean;
}

// ---------------------------------------------------------------------------
// Tela 4 — Desambiguação de Autores & VAL-008
// ---------------------------------------------------------------------------

export interface AuthorCandidateItem {
  cand_id: string;
  entidade_a_id: string;
  entidade_b_id: string;
  score_deterministico: number;
  regra_disparo: string;
  status: string;
  evidencias: Record<string, unknown>;
  sugestao_ia: Record<string, unknown> | null;
  sugestao_ia_read_only: boolean;
}

export interface Val008OccurrenceItem {
  oco_id: string;
  ordem: number;
  nome_original: string;
  orcid_original: string | null;
  orcid_normalizado: string | null;
  afiliacao_original: string | null;
  status_validacao: string;
}

export interface Val008ConflictItem {
  achado_id: string;
  art_id: string;
  journal_sigla: string;
  ano: number | null;
  titulo: string;
  url_ojs: string | null;
  orcid_conflitante: string | null;
  mensagem: string;
  ocorrencias: Val008OccurrenceItem[];
}

export interface OrcidLookupResponse {
  orcid: string;
  url_publica: string;
  nome_oficial?: string | null;
  credit_name?: string | null;
  outros_nomes?: string[];
  cache_hit: boolean;
  erro: string | null;
  read_only: boolean;
}

// ---------------------------------------------------------------------------
// Tela 5 — Instituições, ROR & Endogenia
// ---------------------------------------------------------------------------

export interface InstitutionRowItem {
  ins_id: string;
  nome_canonico: string;
  sigla: string | null;
  pais: string | null;
  uf: string | null;
  ror_id: string | null;
  status_curadoria: string;
  n_ocorrencias: number;
  n_artigos: number;
  variantes: string[];
}

export interface JournalEndogenyRow {
  per_id: string;
  sigla: string;
  titulo: string;
  instituicao_editora: string | null;
  autorias_total: number;
  autorias_com_afil: number;
  cobertura_institucional_pct: number | null;
  ressalva_lt_50: boolean;
  autorias_endogenas: number;
  taxa_endogenia_pct: number | null;
}

export interface InstitutionsOverviewResponse {
  total_active: number;
  with_ror: number;
  without_ror: number;
  page: number;
  page_size: number;
  total_filtered: number;
  total_pages: number;
  items: InstitutionRowItem[];
  endogeny: JournalEndogenyRow[];
}

export interface RorCandidate {
  ror_id: string;
  nome_oficial: string;
  sigla: string | null;
  pais: string | null;
  score: number;
  chosen?: boolean;
}

export interface RorLookupResponse {
  ins_id: string;
  query: string;
  provedor: string;
  cache_hit: boolean;
  url: string;
  melhor_sugestao: RorCandidate | null;
  candidatos: RorCandidate[];
  erro: string | null;
  read_only: boolean;
}

// ---------------------------------------------------------------------------
// Tela 6 — Curadoria Temática & Vocabulário Controlado
// ---------------------------------------------------------------------------

export interface ThematicCategoryItem {
  cat_id: string;
  rotulo: string;
  definicao: string | null;
  vocabulario_versao: string;
  n_termos: number;
  n_artigos: number;
}

export interface ThematicTermItem {
  termo_aut_id: string;
  termo_normalizado: string;
  cat_id: string | null;
  cat_rotulo: string | null;
  status_curadoria: string;
  n_ocorrencias: number;
  n_artigos: number;
}

export interface CompoundKeywordItem {
  pal_id: string;
  art_id: string;
  journal_sigla: string;
  termo_original: string;
  tokens_preview: string[];
}

export interface ThematicOverviewResponse {
  total_terms: number;
  classified_terms: number;
  compound_pending_total: number;
  categories: ThematicCategoryItem[];
  terms: PaginatedResponse<ThematicTermItem>;
  compound_samples: CompoundKeywordItem[];
}

// ---------------------------------------------------------------------------
// Tela 7 — Periodização, Sensibilidade & Modelo Nulo
// ---------------------------------------------------------------------------

export interface SchemePeriodItem {
  code: string;
  label: string;
  start_year: number;
  end_year: number;
}

export interface PeriodizationSchemeItem {
  esquema_id: string;
  nome: string;
  descricao: string | null;
  eh_padrao: boolean;
  periods: SchemePeriodItem[];
  jaccard_year_range: [number, number];
}

export interface GoldConfigResponse {
  schemes: PeriodizationSchemeItem[];
  default_scheme: string;
  config_hash: string;
}

export interface GoldRunResponse {
  run_id: string;
  esquema_id: string;
  presence_rows: number;
  total_movements: number;
  jaccard_active_journals: number;
}

export interface SensitivityScenarioMetrics {
  periodicos_ativos: number;
  artigos_distintos: number;
  autores_distintos: number;
  total_movimentacoes: number;
  movimentacoes_por_transicao: Record<string, number>;
  jaccard_medio_pares_ativos: number;
}

export interface SensitivityAnalysisResponse {
  esquema_id: string;
  cenarios: Record<string, SensitivityScenarioMetrics>;
  nota_metodologica: string;
}

export interface NullModelTransitionStat {
  transicao: string;
  observado: number;
  media_nula: number;
  dp_nulo: number;
  razao_obs_nulo: number | null;
  z_score: number | null;
  p_valor_empirico_bilateral: number;
}

export interface NullModelFlowStat {
  origem: string;
  destino: string;
  observado_agregado: number;
  media_nula: number;
  dp_nulo: number;
  razao_obs_nulo: number | null;
  z_score: number | null;
  p_valor_excesso_unilateral: number;
}

export interface NullModelResponse {
  esquema_id: string;
  n_permutations: number;
  seed: number;
  prng: string;
  only_orcid_confirmed: boolean;
  premissas_estatisticas: string[];
  por_transicao: NullModelTransitionStat[];
  top_15_fluxos_direcionados: NullModelFlowStat[];
}

// ---------------------------------------------------------------------------
// Tela 10 — Exportação Científica
// ---------------------------------------------------------------------------

export interface ExportCatalogResponse {
  esquema_id: string;
  version: string;
  config_hash: string;
  utc: string;
  artigos: number;
  autorias: number;
  periodicos_ativos: number;
  decisoes_ativas: number;
  gold_ready: boolean;
  schemes: Array<{ esquema_id: string; nome: string; eh_padrao: boolean }>;
}
