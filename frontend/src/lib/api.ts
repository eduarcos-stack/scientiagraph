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
  BatchCurationCluster,
  DecisionResponse,
  ForensicArticleRecord,
  HealthResponse,
  JaccardMatrixResponse,
  LoginResponse,
  NetworkResponse,
  PaginatedResponse,
  ProvenanceResponse,
  QualityDashboardResponse,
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
