/** Cliente HTTP tipado para a API FastAPI `/api/v1/...` do ScientiaGraph.
 *
 * Segurança:
 * - Zero credenciais/chaves do Supabase ou LLMs no bundle;
 * - Envia token de sessão (Modo B) e `X-ScientiaGraph-Reviewer` automaticamente;
 * - Retorna mensagens de erro sanitizadas.
 */

import type {
  AbductiveBoardResponse,
  AuditDecisionRecord,
  AuthorCandidateItem,
  BatchCurationCluster,
  BronzeOverviewResponse,
  DecisionResponse,
  ExportCatalogResponse,
  ForensicArticleRecord,
  GoldConfigResponse,
  GoldRunResponse,
  HealthResponse,
  InstitutionsOverviewResponse,
  JaccardMatrixResponse,
  LoginResponse,
  NetworkResponse,
  NullModelResponse,
  OjsAuditResponse,
  OrcidLookupResponse,
  PaginatedResponse,
  ProvenanceResponse,
  QualityDashboardResponse,
  RorLookupResponse,
  SensitivityAnalysisResponse,
  ThematicOverviewResponse,
  Val008ConflictItem,
} from '../shared/types';

const API_BASE = ((import.meta as any).env?.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') || '/api/v1';

let _sessionToken: string | null = null;
let _activeReviewer: string = 'pesquisador';

export function setApiAuthContext(token: string | null, reviewer: string) {
  _sessionToken = token;
  _activeReviewer = reviewer || 'pesquisador';
}

function buildHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = {
    'X-ScientiaGraph-Reviewer': _activeReviewer,
    ...(extra ?? {}),
  };
  if (_sessionToken) {
    headers.Authorization = `Bearer ${_sessionToken}`;
  }
  return headers;
}

async function parseError(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.error === 'string') return data.error;
    if (typeof data?.detail === 'string') return data.detail;
  } catch {
    // fallback silencioso
  }
  return `Erro de comunicação com o servidor (HTTP ${res.status}).`;
}

export async function apiGet<T>(path: string): Promise<T> {
  const url = path.startsWith('/api') ? path : `${API_BASE}${path}`;
  const res = await fetch(url, { headers: buildHeaders() });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as T;
}

export async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  const url = path.startsWith('/api') ? path : `${API_BASE}${path}`;
  const res = await fetch(url, {
    method: 'POST',
    headers: buildHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(body ?? {}),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as T;
}

export async function apiPut<T>(path: string, body?: unknown): Promise<T> {
  const url = path.startsWith('/api') ? path : `${API_BASE}${path}`;
  const res = await fetch(url, {
    method: 'PUT',
    headers: buildHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(body ?? {}),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as T;
}

// ---------------------------------------------------------------------------
// Endpoints canônicos `/api/v1/...`
// ---------------------------------------------------------------------------

export const fetchHealth = () => apiGet<HealthResponse>('/health');

export const loginApi = (reviewer: string, password: string) =>
  apiPost<LoginResponse>('/auth/login', { reviewer, password });

export const fetchQualityDashboard = () => apiGet<QualityDashboardResponse>('/dashboard/quality');

export const fetchArticles = (params: {
  page: number;
  pageSize: number;
  journal?: string;
  status?: string;
  search?: string;
}) => {
  const qs = new URLSearchParams();
  qs.set('page', String(params.page));
  qs.set('page_size', String(params.pageSize));
  if (params.journal && params.journal !== 'ALL') qs.set('journal', params.journal);
  if (params.status && params.status !== 'todos') qs.set('status', params.status);
  if (params.search && params.search.trim()) qs.set('search', params.search.trim());
  return apiGet<PaginatedResponse<ForensicArticleRecord>>(`/articles?${qs.toString()}`);
};

export const fetchArticleProvenance = (artId: string) =>
  apiGet<ProvenanceResponse>(`/articles/${encodeURIComponent(artId)}/provenance`);

export const fetchCurationClusters = (params: {
  tipo: 'instituicao' | 'palavra_chave' | 'todos';
  metodo?: 'fingerprint' | 'ngram_2' | 'rapidfuzz';
  limit?: number;
}) => {
  const qs = new URLSearchParams();
  qs.set('tipo', params.tipo);
  if (params.metodo) qs.set('metodo', params.metodo);
  if (params.limit) qs.set('limit', String(params.limit));
  return apiGet<BatchCurationCluster[]>(`/curation/clusters?${qs.toString()}`);
};

export const decideClusterApi = (
  clusterId: string,
  payload: {
    tipo: 'instituicao' | 'palavra_chave';
    canonical_id: string;
    selected_variant_ids: string[];
    canonical_label: string;
    reviewer: string;
    justification: string;
  }
) => apiPost<DecisionResponse>(`/curation/clusters/${encodeURIComponent(clusterId)}/decide`, payload);

export const fetchGoldNetworks = (params: { esquemaId: string; subset?: string; minWeight?: number }) => {
  const qs = new URLSearchParams();
  qs.set('esquema_id', params.esquemaId);
  if (params.subset) qs.set('subset', params.subset);
  if (params.minWeight) qs.set('min_weight', String(params.minWeight));
  return apiGet<NetworkResponse>(`/gold/networks?${qs.toString()}`);
};

export const fetchGoldJaccard = (esquemaId: string) =>
  apiGet<JaccardMatrixResponse>(`/gold/jaccard?esquema_id=${encodeURIComponent(esquemaId)}`);

export const fetchGoldAbductive = () => apiGet<AbductiveBoardResponse>('/gold/abductive');

export const fetchDecisions = (limit = 100) =>
  apiGet<AuditDecisionRecord[]>(`/decisions?limit=${limit}`);

export const revertDecisionApi = (decId: string, reviewer: string, justification: string) =>
  apiPost<DecisionResponse>(`/decisions/${encodeURIComponent(decId)}/revert`, {
    reviewer,
    justification,
  });

// Tela 2 — Bronze & OJS / OAI-PMH
export const fetchBronzeOverview = () => apiGet<BronzeOverviewResponse>('/bronze/overview');

export const runLiveOjsAuditApi = (payload: {
  per_id: string;
  max_pages?: number;
  min_year?: number;
  max_year?: number;
  check_oai?: boolean;
}) => apiPost<OjsAuditResponse>('/bronze/ojs-audit', payload);

// Tela 4 — Autores & VAL-008
export const fetchVal008Conflicts = () => apiGet<Val008ConflictItem[]>('/curation/authors/val008');

export const lookupOrcidReadonlyApi = (orcid: string) =>
  apiPost<OrcidLookupResponse>('/curation/authors/val008/orcid-lookup', { orcid });

export const resolveVal008Api = (payload: {
  art_id: string;
  keep_oco_id: string;
  clear_oco_ids: string[];
  reviewer: string;
  justification: string;
  evidencia_fonte?: string | null;
}) => apiPost<DecisionResponse>('/curation/authors/val008/resolve', payload);

export const fetchAuthorCandidates = (params?: { status?: string; minScore?: number; limit?: number }) => {
  const qs = new URLSearchParams();
  if (params?.status) qs.set('status', params.status);
  if (params?.minScore !== undefined) qs.set('min_score', String(params.minScore));
  if (params?.limit) qs.set('limit', String(params.limit));
  return apiGet<AuthorCandidateItem[]>(`/curation/authors/candidates?${qs.toString()}`);
};

export const decideAuthorCandidateApi = (payload: {
  cand_id: string;
  decision: 'aprovado' | 'rejeitado' | 'adiado';
  reviewer: string;
  justification: string;
  evidencia_fonte?: string | null;
}) => apiPost<DecisionResponse>('/curation/authors/merge', payload);

// Tela 5 — Instituições, ROR & Endogenia
export const fetchInstitutionsOverview = (params: {
  page: number;
  pageSize: number;
  search?: string;
  onlyWithoutRor?: boolean;
  status?: string;
}) => {
  const qs = new URLSearchParams();
  qs.set('page', String(params.page));
  qs.set('page_size', String(params.pageSize));
  if (params.search && params.search.trim()) qs.set('search', params.search.trim());
  if (params.onlyWithoutRor) qs.set('only_without_ror', 'true');
  if (params.status && params.status !== 'todos') qs.set('status', params.status);
  return apiGet<InstitutionsOverviewResponse>(`/curation/institutions?${qs.toString()}`);
};

export const lookupInstitutionRorApi = (insId: string) =>
  apiPost<RorLookupResponse>(`/curation/institutions/${encodeURIComponent(insId)}/ror-lookup`);

export const applyInstitutionRorApi = (
  insId: string,
  payload: {
    ror_id: string;
    nome_canonico: string;
    sigla?: string | null;
    pais?: string | null;
    reviewer: string;
    justification: string;
  }
) => apiPost<DecisionResponse>(`/curation/institutions/${encodeURIComponent(insId)}/ror-apply`, payload);

// Tela 6 — Curadoria Temática
export const fetchThematicOverview = (params: {
  page: number;
  pageSize: number;
  search?: string;
  catId?: string;
}) => {
  const qs = new URLSearchParams();
  qs.set('page', String(params.page));
  qs.set('page_size', String(params.pageSize));
  if (params.search && params.search.trim()) qs.set('search', params.search.trim());
  if (params.catId && params.catId !== 'ALL') qs.set('cat_id', params.catId);
  return apiGet<ThematicOverviewResponse>(`/curation/thematic/overview?${qs.toString()}`);
};

export const createThematicCategoryApi = (payload: {
  rotulo: string;
  definicao: string;
  reviewer: string;
}) => apiPost<{ cat_id: string; rotulo: string }>('/curation/thematic/categories', payload);

export const assignTermCategoryApi = (
  termoAutId: string,
  payload: { cat_id: string | null; reviewer: string; justification: string }
) => apiPost<DecisionResponse>(`/curation/thematic/terms/${encodeURIComponent(termoAutId)}/assign`, payload);

export const splitCompoundKeywordsApi = (payload: {
  pal_ids: string[];
  reviewer: string;
  justification: string;
}) => apiPost<DecisionResponse>('/curation/thematic/compound/split', payload);

// Tela 7 — Periodização, Sensibilidade & Modelo Nulo
export const fetchGoldConfig = () => apiGet<GoldConfigResponse>('/gold/config');

export const runGoldBuildApi = (payload: {
  esquema_id: string;
  only_orcid_confirmed?: boolean;
  only_strict_6?: boolean;
}) => apiPost<GoldRunResponse>('/gold/run', payload);

export const fetchGoldSensitivity = (esquemaId: string) =>
  apiGet<SensitivityAnalysisResponse>(`/gold/sensitivity?esquema_id=${encodeURIComponent(esquemaId)}`);

export const runNullModelApi = (payload: {
  esquema_id: string;
  n_permutations: number;
  seed?: number;
  only_orcid_confirmed?: boolean;
}) => apiPost<NullModelResponse>('/gold/null-model', payload);

export const createCustomSchemeApi = (payload: {
  esquema_id: string;
  nome: string;
  descricao: string;
  periods: Array<{ code: string; label?: string; start_year: number; end_year: number }>;
  jaccard_range: [number, number];
}) => apiPost<{ esquema_id: string; nome: string }>('/gold/schemes', payload);

// Tela 10 — Exportação Científica
export const fetchExportCatalog = (esquemaId?: string) => {
  const qs = esquemaId ? `?esquema_id=${encodeURIComponent(esquemaId)}` : '';
  return apiGet<ExportCatalogResponse>(`/exports/catalog${qs}`);
};

export async function downloadApiExport(fmt: string, esquemaId: string, fallbackFilename: string) {
  const url = `${API_BASE}/exports/${encodeURIComponent(fmt)}?esquema_id=${encodeURIComponent(esquemaId)}`;
  const res = await fetch(url, { headers: buildHeaders() });
  if (!res.ok) throw new Error(await parseError(res));
  const blob = await res.blob();
  const disp = res.headers.get('Content-Disposition') || '';
  const match = disp.match(/filename="?([^"]+)"?/i);
  const filename = match?.[1] || fallbackFilename;
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = objUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}

export function downloadTextFile(filename: string, content: string, mime = 'text/plain;charset=utf-8') {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
