import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Building2,
  CheckSquare,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  GitMerge,
  RefreshCw,
  Search,
  Tag,
} from 'lucide-react';
import { fetchCurationClusters } from '../lib/api';
import type { BatchCurationCluster } from '../shared/types';
import {
  AbsentField,
  AiSuggestionBox,
  ApiErrorBanner,
  ConfirmDecisionModal,
  HumanValidatedBadge,
  LayerTag,
  SeverityBadge,
  SkeletonPanel,
} from '../components/EpistemicPrimitives';

interface BatchStudioScreenProps {
  reviewerName: string;
  reloadNonce?: number;
  onApproveCluster: (
    cluster: BatchCurationCluster,
    selectedVariantIds: string[],
    selectedVariantLabels: string[],
    justificativa: string,
    impactSummary: string
  ) => Promise<{ dec_id: string; utc: string }>;
  onPendingCountChange?: (count: number) => void;
  onNavigateToHistory: () => void;
}

type MethodChoice = 'fingerprint' | 'ngram_2' | 'rapidfuzz';

export const BatchStudioScreen: React.FC<BatchStudioScreenProps> = ({
  reviewerName,
  reloadNonce = 0,
  onApproveCluster,
  onPendingCountChange,
  onNavigateToHistory,
}) => {
  const [entityTab, setEntityTab] = useState<'instituicao' | 'palavra_chave'>('instituicao');
  const [metodo, setMetodo] = useState<MethodChoice>('rapidfuzz');
  const [statusFilter, setStatusFilter] = useState<'todos' | 'pendente' | 'aprovado'>('todos');
  const [search, setSearch] = useState('');

  const [clusters, setClusters] = useState<BatchCurationCluster[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({});
  const [selectedVariants, setSelectedVariants] = useState<Record<string, Record<string, boolean>>>(
    {}
  );
  const [modalCluster, setModalCluster] = useState<BatchCurationCluster | null>(null);

  const loadClusters = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const items = await fetchCurationClusters({
        tipo: entityTab,
        metodo,
        limit: 40,
      });
      setClusters(items);
      const pending = items.filter((c) => c.status === 'pendente').length;
      onPendingCountChange?.(pending);

      const nextSel: Record<string, Record<string, boolean>> = {};
      for (const c of items) {
        nextSel[c.cluster_id] = {};
        for (const v of c.variantes) {
          nextSel[c.cluster_id][v.id] = v.selecionado_padrao;
        }
      }
      setSelectedVariants(nextSel);
      if (items.length > 0) {
        setExpandedIds({ [items[0].cluster_id]: true });
      } else {
        setExpandedIds({});
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao carregar clusters de curadoria.');
    } finally {
      setLoading(false);
    }
  }, [entityTab, metodo, onPendingCountChange]);

  useEffect(() => {
    void loadClusters();
  }, [loadClusters, reloadNonce]);

  const visibleClusters = useMemo(() => {
    const q = search.trim().toLowerCase();
    return clusters.filter((c) => {
      if (statusFilter !== 'todos' && c.status !== statusFilter) return false;
      if (!q) return true;
      return (
        c.canonico_proposto.toLowerCase().includes(q) ||
        c.cluster_id.toLowerCase().includes(q) ||
        c.variantes.some((v) => v.rotulo_observado.toLowerCase().includes(q))
      );
    });
  }, [clusters, statusFilter, search]);

  const pendingInCurrentTab = useMemo(
    () => clusters.filter((c) => c.status === 'pendente').length,
    [clusters]
  );

  const toggleExpand = (clusterId: string) => {
    setExpandedIds((prev) => ({ ...prev, [clusterId]: !prev[clusterId] }));
  };

  const toggleVariant = (clusterId: string, variantId: string) => {
    setSelectedVariants((prev) => ({
      ...prev,
      [clusterId]: {
        ...(prev[clusterId] ?? {}),
        [variantId]: !(prev[clusterId]?.[variantId] ?? false),
      },
    }));
  };

  const setAllVariants = (cluster: BatchCurationCluster, checked: boolean) => {
    setSelectedVariants((prev) => {
      const next: Record<string, boolean> = {};
      for (const v of cluster.variantes) next[v.id] = checked;
      return { ...prev, [cluster.cluster_id]: next };
    });
  };

  const getSelectedForCluster = (cluster: BatchCurationCluster) => {
    const map = selectedVariants[cluster.cluster_id] ?? {};
    return cluster.variantes.filter((v) => map[v.id]);
  };

  const modalSelected = modalCluster ? getSelectedForCluster(modalCluster) : [];
  const modalAuthorships = modalSelected.reduce((acc, v) => acc + v.ocorrencias_autorias, 0);
  const modalArticles = modalSelected.reduce((acc, v) => acc + v.artigos_afetados, 0);

  const handleConfirmDecision = async (justificativa: string) => {
    if (!modalCluster || submitting) return;
    setSubmitting(true);
    setActionError(null);
    try {
      const selectedIds = modalSelected.map((v) => v.id);
      const selectedLabels = modalSelected.map((v) => v.rotulo_observado);
      const impactSummary = `${modalSelected.length} variantes fundidas · ${modalAuthorships.toLocaleString('pt-BR')} ocorrências (${modalArticles} artigos)`;
      const res = await onApproveCluster(
        modalCluster,
        selectedIds,
        selectedLabels,
        justificativa,
        impactSummary
      );
      setClusters((prev) =>
        prev.map((c) =>
          c.cluster_id === modalCluster.cluster_id
            ? {
                ...c,
                status: 'aprovado',
                aprovacao: {
                  dec_id: res.dec_id,
                  revisor: reviewerName,
                  utc: res.utc,
                  justificativa,
                  variantes_fundidas: selectedLabels,
                },
              }
            : c
        )
      );
      setModalCluster(null);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Erro ao registrar decisão DEC.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Cabeçalho */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <LayerTag layer="silver" />
            <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
              CURADORIA REVERSÍVEL EM LOTE · RAPIDFUZZ · FINGERPRINT · N-GRAM · ROR
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            Estúdio de Curadoria em Lote &amp; APIs Externas
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5">
            Inspecione clusters léxicos calculados sobre a Camada Silver, selecione variantes individualmente e aprove fusões auditáveis com registro <span className="sg-tabular">DEC-xxxx</span> reversível.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void loadClusters()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12.5px] font-medium whitespace-nowrap transition-colors hover:bg-[var(--sg-bg-hover)] cursor-pointer disabled:opacity-50"
            style={{
              backgroundColor: 'var(--sg-bg-surface)',
              borderColor: 'var(--sg-border-default)',
              color: 'var(--sg-fg-secondary)',
            }}
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Atualizar</span>
          </button>

          <button
            type="button"
            onClick={onNavigateToHistory}
            className="rounded-[6px] border px-3 py-1.5 text-[12.5px] font-medium whitespace-nowrap transition-colors hover:bg-[var(--sg-bg-hover)] cursor-pointer"
            style={{
              backgroundColor: 'var(--sg-bg-surface)',
              borderColor: 'var(--sg-border-strong)',
              color: 'var(--sg-brand-primary)',
            }}
          >
            Ver Histórico &amp; Reversão (Tela 9)
          </button>
        </div>
      </div>

      {actionError && (
        <ApiErrorBanner message={actionError} onRetry={() => setActionError(null)} />
      )}

      {/* Abas de entidade + filtros */}
      <div
        className="rounded-[8px] border p-3.5 flex flex-wrap items-center justify-between gap-3"
        style={{
          backgroundColor: 'var(--sg-bg-surface)',
          borderColor: 'var(--sg-border-default)',
        }}
      >
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setEntityTab('instituicao')}
            className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12.5px] font-semibold transition-colors cursor-pointer"
            style={{
              backgroundColor:
                entityTab === 'instituicao' ? 'var(--sg-brand-primary)' : 'var(--sg-bg-canvas)',
              color: entityTab === 'instituicao' ? '#FFFFFF' : 'var(--sg-fg-secondary)',
              borderColor:
                entityTab === 'instituicao' ? 'var(--sg-brand-primary)' : 'var(--sg-border-default)',
            }}
          >
            <Building2 className="w-3.5 h-3.5" />
            <span>Instituições</span>
            {entityTab === 'instituicao' && !loading && (
              <span className="sg-tabular text-[11px] opacity-85">({pendingInCurrentTab} pend.)</span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setEntityTab('palavra_chave')}
            className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12.5px] font-semibold transition-colors cursor-pointer"
            style={{
              backgroundColor:
                entityTab === 'palavra_chave' ? 'var(--sg-brand-primary)' : 'var(--sg-bg-canvas)',
              color: entityTab === 'palavra_chave' ? '#FFFFFF' : 'var(--sg-fg-secondary)',
              borderColor:
                entityTab === 'palavra_chave'
                  ? 'var(--sg-brand-primary)'
                  : 'var(--sg-border-default)',
            }}
          >
            <Tag className="w-3.5 h-3.5" />
            <span>Palavras-chave</span>
            {entityTab === 'palavra_chave' && !loading && (
              <span className="sg-tabular text-[11px] opacity-85">({pendingInCurrentTab} pend.)</span>
            )}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative w-56">
            <Search className="w-3.5 h-3.5 text-[var(--sg-fg-muted)] absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar cluster ou variante..."
              className="w-full rounded-[6px] border pl-8 pr-2.5 py-1.5 text-[12.5px]"
              style={{
                backgroundColor: 'var(--sg-bg-canvas)',
                borderColor: 'var(--sg-border-strong)',
                color: 'var(--sg-fg-primary)',
              }}
            />
          </div>

          <select
            aria-label="Selecionar algoritmo de clustering"
            value={metodo}
            onChange={(e) => setMetodo(e.target.value as MethodChoice)}
            className="rounded-[6px] border px-2.5 py-1.5 text-[12.5px]"
            style={{
              backgroundColor: 'var(--sg-bg-canvas)',
              borderColor: 'var(--sg-border-strong)',
              color: 'var(--sg-fg-primary)',
            }}
          >
            <option value="rapidfuzz">Algoritmo: RapidFuzz</option>
            <option value="fingerprint">Algoritmo: Fingerprint</option>
            <option value="ngram_2">Algoritmo: N-Gram (2)</option>
          </select>

          <select
            aria-label="Filtrar por status do cluster"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as 'todos' | 'pendente' | 'aprovado')}
            className="rounded-[6px] border px-2.5 py-1.5 text-[12.5px]"
            style={{
              backgroundColor: 'var(--sg-bg-canvas)',
              borderColor: 'var(--sg-border-strong)',
              color: 'var(--sg-fg-primary)',
            }}
          >
            <option value="todos">Status: Todos</option>
            <option value="pendente">Pendentes</option>
            <option value="aprovado">Validados por humano</option>
          </select>
        </div>
      </div>

      {/* Estados de carregamento / erro / lista */}
      {loading ? (
        <SkeletonPanel rows={6} label="Calculando clusters léxicos na Camada Silver..." />
      ) : error ? (
        <ApiErrorBanner message={error} onRetry={() => void loadClusters()} />
      ) : (
        <div className="space-y-3">
          {visibleClusters.map((cluster) => {
            const isOpen = !!expandedIds[cluster.cluster_id];
            const chosen = getSelectedForCluster(cluster);
            const totalAuthorships = cluster.variantes.reduce(
              (acc, v) => acc + v.ocorrencias_autorias,
              0
            );
            const selectedAuthorships = chosen.reduce((acc, v) => acc + v.ocorrencias_autorias, 0);

            return (
              <article
                key={cluster.cluster_id}
                className="sg-stratum-silver rounded-[8px] border overflow-hidden"
                style={{
                  backgroundColor: 'var(--sg-bg-surface)',
                  borderColor: 'var(--sg-border-default)',
                }}
              >
                {/* Cabeçalho clicável do Accordion */}
                <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 hover:bg-[var(--sg-bg-hover)] transition-colors">
                  <button
                    type="button"
                    onClick={() => toggleExpand(cluster.cluster_id)}
                    aria-expanded={isOpen}
                    className="flex items-center gap-3 text-left flex-1 min-w-[260px] cursor-pointer"
                  >
                    <span className="text-[var(--sg-fg-muted)] shrink-0">
                      {isOpen ? (
                        <ChevronDown className="w-4 h-4" />
                      ) : (
                        <ChevronRight className="w-4 h-4" />
                      )}
                    </span>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="sg-tabular text-[11.5px] font-semibold text-[var(--sg-fg-muted)]">
                          {cluster.cluster_id}
                        </span>
                        <span className="text-[14.5px] font-semibold text-[var(--sg-fg-primary)]">
                          {cluster.canonico_proposto}
                        </span>
                      </div>
                      <div className="text-[12px] text-[var(--sg-fg-secondary)] mt-0.5 flex flex-wrap items-center gap-x-2">
                        <span>
                          <strong className="sg-tabular">{cluster.variantes.length}</strong> variantes observadas
                        </span>
                        <span>·</span>
                        <span>
                          <strong className="sg-tabular">{totalAuthorships.toLocaleString('pt-BR')}</strong> ocorrências impactadas
                        </span>
                      </div>
                    </div>
                  </button>

                  {/* Metadados algorítmicos & status */}
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span
                      className="sg-tabular rounded-[4px] border px-2 py-0.5 text-[11.5px] font-medium"
                      style={{
                        backgroundColor: 'var(--sg-bg-subtle)',
                        borderColor: 'var(--sg-border-default)',
                        color: 'var(--sg-brand-primary)',
                      }}
                    >
                      {cluster.algoritmo}
                    </span>

                    <span
                      className="sg-tabular rounded-[4px] border px-2 py-0.5 text-[12px] font-semibold"
                      style={{
                        backgroundColor: 'var(--sg-bg-canvas)',
                        borderColor: 'var(--sg-border-strong)',
                        color: 'var(--sg-fg-primary)',
                      }}
                      title="Escore médio de similaridade lexical do cluster"
                    >
                      escore {cluster.escore_cluster.toFixed(2)}
                    </span>

                    {cluster.status === 'aprovado' && cluster.aprovacao ? (
                      <HumanValidatedBadge
                        revisor={cluster.aprovacao.revisor}
                        utc={cluster.aprovacao.utc}
                        decId={cluster.aprovacao.dec_id}
                      />
                    ) : (
                      <SeverityBadge severity="info" label="Pendente de adjudicação" />
                    )}
                  </div>
                </div>

                {/* Corpo expandido do Accordion */}
                {isOpen && (
                  <div
                    className="border-t p-4 grid grid-cols-1 xl:grid-cols-12 gap-4"
                    style={{
                      backgroundColor: 'var(--sg-bg-canvas)',
                      borderColor: 'var(--sg-border-default)',
                    }}
                  >
                    {/* Coluna esquerda (7 cols): tabela de variantes com checkboxes individuais */}
                    <div className="xl:col-span-7 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2 text-[12.5px] font-semibold text-[var(--sg-fg-primary)]">
                          <CheckSquare className="w-4 h-4 text-[var(--sg-brand-accent-text)]" />
                          <span>Variantes observadas (seleção individual)</span>
                        </div>
                        {cluster.status === 'pendente' && (
                          <div className="flex items-center gap-2 text-[11.5px]">
                            <button
                              type="button"
                              onClick={() => setAllVariants(cluster, true)}
                              className="text-[var(--sg-brand-accent-text)] hover:underline cursor-pointer"
                            >
                              Selecionar todas
                            </button>
                            <span className="text-[var(--sg-fg-muted)]">·</span>
                            <button
                              type="button"
                              onClick={() => setAllVariants(cluster, false)}
                              className="text-[var(--sg-fg-muted)] hover:underline cursor-pointer"
                            >
                              Limpar
                            </button>
                          </div>
                        )}
                      </div>

                      <div
                        className="rounded-[6px] border overflow-hidden"
                        style={{
                          backgroundColor: 'var(--sg-bg-surface)',
                          borderColor: 'var(--sg-border-default)',
                        }}
                      >
                        <table className="w-full border-collapse text-left text-[12.5px]">
                          <thead>
                            <tr
                              className="border-b text-[11px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)]"
                              style={{
                                backgroundColor: 'var(--sg-bg-subtle)',
                                borderColor: 'var(--sg-border-default)',
                              }}
                            >
                              <th className="py-2 px-3 w-9">Sel.</th>
                              <th className="py-2 px-2.5">Rótulo observado (Silver)</th>
                              <th className="py-2 px-2.5 text-right">Escore</th>
                              <th className="py-2 px-2.5 text-right">Ocorrências</th>
                              <th className="py-2 px-3">Periódicos</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[var(--sg-border-default)]">
                            {cluster.variantes.map((v) => {
                              const checked = !!(selectedVariants[cluster.cluster_id]?.[v.id] ?? false);
                              return (
                                <tr
                                  key={v.id}
                                  className="hover:bg-[var(--sg-bg-hover)] transition-colors"
                                >
                                  <td className="py-2 px-3">
                                    <input
                                      type="checkbox"
                                      checked={checked}
                                      disabled={cluster.status === 'aprovado'}
                                      onChange={() => toggleVariant(cluster.cluster_id, v.id)}
                                      aria-label={`Selecionar variante ${v.rotulo_observado}`}
                                      className="w-4 h-4 accent-[#0F766E] rounded cursor-pointer disabled:opacity-50"
                                    />
                                  </td>
                                  <td className="py-2 px-2.5">
                                    <div className="font-medium text-[var(--sg-fg-primary)]">
                                      {v.rotulo_observado}
                                    </div>
                                    <div className="sg-tabular text-[11px] text-[var(--sg-fg-muted)]">
                                      {v.id} · {v.artigos_afetados} artigos
                                    </div>
                                  </td>
                                  <td className="py-2 px-2.5 text-right sg-tabular font-semibold text-[var(--sg-fg-primary)]">
                                    {v.escore_similaridade.toFixed(2)}
                                  </td>
                                  <td className="py-2 px-2.5 text-right sg-tabular text-[var(--sg-fg-secondary)]">
                                    {v.ocorrencias_autorias}
                                  </td>
                                  <td className="py-2 px-3">
                                    {v.periodicos_presentes.length > 0 ? (
                                      <div className="flex flex-wrap gap-1">
                                        {v.periodicos_presentes.map((sig) => (
                                          <span
                                            key={sig}
                                            className="sg-tabular text-[10.5px] px-1.5 py-0.5 rounded-[4px] bg-[var(--sg-bg-subtle)] text-[var(--sg-fg-secondary)] border border-[var(--sg-border-default)]"
                                          >
                                            {sig}
                                          </span>
                                        ))}
                                      </div>
                                    ) : (
                                      <AbsentField />
                                    )}
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>

                      {/* Ação de aprovação ou resumo de decisão registrada */}
                      {cluster.status === 'pendente' ? (
                        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                          <div className="text-[12px] text-[var(--sg-fg-secondary)]">
                            <strong className="sg-tabular text-[var(--sg-fg-primary)]">
                              {chosen.length}
                            </strong>{' '}
                            variante(s) selecionada(s) ·{' '}
                            <strong className="sg-tabular text-[var(--sg-fg-primary)]">
                              {selectedAuthorships}
                            </strong>{' '}
                            ocorrências serão mapeadas para{' '}
                            <span className="font-semibold text-[var(--sg-brand-primary)]">
                              {cluster.canonico_proposto}
                            </span>
                          </div>
                          <button
                            type="button"
                            disabled={chosen.length < 2 || submitting}
                            onClick={() => setModalCluster(cluster)}
                            className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-2 text-[12.5px] font-semibold text-white whitespace-nowrap transition-opacity disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
                            style={{ backgroundColor: '#0F766E' }}
                          >
                            <GitMerge className="w-3.5 h-3.5" />
                            <span>Aprovar Fusão Selecionada</span>
                          </button>
                        </div>
                      ) : (
                        cluster.aprovacao && (
                          <div
                            className="rounded-[6px] border p-3 text-[12.5px] space-y-1"
                            style={{
                              backgroundColor: 'var(--sg-status-ok-bg)',
                              borderColor: 'var(--sg-status-ok-border)',
                              color: 'var(--sg-status-ok-fg)',
                            }}
                          >
                            <div className="flex items-center justify-between gap-2 font-semibold">
                              <span>Fusão registrada em {cluster.aprovacao.dec_id}</span>
                              <span className="sg-tabular text-[11.5px]">{cluster.aprovacao.utc}</span>
                            </div>
                            <p className="text-[12px] leading-relaxed">
                              Justificativa ({cluster.aprovacao.revisor}): {cluster.aprovacao.justificativa}
                            </p>
                            <button
                              type="button"
                              onClick={onNavigateToHistory}
                              className="text-[12px] font-semibold underline cursor-pointer pt-0.5"
                            >
                              Reverter em 1 clique na Tela 9 →
                            </button>
                          </div>
                        )
                      )}
                    </div>

                    {/* Coluna direita (5 cols): Card de Sugestão API ROR / IA tracejado índigo (Somente leitura) */}
                    <div className="xl:col-span-5 space-y-3">
                      <AiSuggestionBox
                        sourceLabel={
                          cluster.sugestao_externa.read_only
                            ? 'Sugestão Consultiva (Read-Only)'
                            : 'Sugestão IA'
                        }
                        modelName={cluster.sugestao_externa.modelo_ia}
                      >
                        <div className="space-y-2.5">
                          <div className="flex items-start justify-between gap-2 pb-2 border-b border-dashed border-[var(--sg-status-ai-border)]/40">
                            <div>
                              <div className="text-[11px] font-semibold uppercase tracking-wider opacity-80">
                                {cluster.sugestao_externa.fonte}
                              </div>
                              <div className="text-[13.5px] font-semibold mt-0.5">
                                {cluster.sugestao_externa.rotulo_sugerido}
                              </div>
                              <div className="text-[11.5px] opacity-85">
                                {cluster.sugestao_externa.pais_ou_escopo ?? <AbsentField />}
                              </div>
                            </div>
                            {cluster.sugestao_externa.url_externa && (
                              <a
                                href={cluster.sugestao_externa.url_externa}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 rounded-[4px] border border-dashed border-[var(--sg-status-ai-border)] px-2 py-1 text-[11px] sg-tabular font-semibold hover:opacity-80 shrink-0"
                              >
                                <span>Abrir API</span>
                                <ExternalLink className="w-3 h-3" />
                              </a>
                            )}
                          </div>

                          <div className="sg-tabular text-[11.5px] break-all opacity-90">
                            ID externo:{' '}
                            {cluster.sugestao_externa.identificador_externo ?? <AbsentField />}
                          </div>

                          <p className="text-[12.5px] leading-relaxed">
                            {cluster.sugestao_externa.racional_ia}
                          </p>

                          <div className="pt-2 border-t border-dashed border-[var(--sg-status-ai-border)]/40 text-[11.5px] font-medium">
                            Política epistêmica: esta sugestão é estritamente consultiva (
                            <span className="sg-tabular">read_only: true</span>) e jamais é auto-aplicada ao corpus sem adjudicação humana via{' '}
                            <span className="sg-tabular">ConfirmDecisionModal</span>.
                          </div>
                        </div>
                      </AiSuggestionBox>
                    </div>
                  </div>
                )}
              </article>
            );
          })}

          {visibleClusters.length === 0 && (
            <div
              className="rounded-[8px] border p-10 text-center text-[13px] text-[var(--sg-fg-muted)]"
              style={{
                backgroundColor: 'var(--sg-bg-surface)',
                borderColor: 'var(--sg-border-default)',
              }}
            >
              Nenhum cluster encontrado para os filtros atuais.
            </div>
          )}
        </div>
      )}

      {/* ConfirmDecisionModal obrigatório */}
      <ConfirmDecisionModal
        open={modalCluster !== null}
        title={
          modalCluster
            ? `Aprovar fusão em lote · ${modalCluster.canonico_proposto}`
            : ''
        }
        actionLabel={submitting ? 'Registrando DEC...' : 'Confirmar e Registrar DEC'}
        reviewerName={reviewerName}
        impactMetrics={[
          { label: 'Variantes fundidas', value: String(modalSelected.length) },
          { label: 'Ocorrências impactadas', value: modalAuthorships.toLocaleString('pt-BR') },
          { label: 'Artigos afetados', value: modalArticles.toLocaleString('pt-BR') },
        ]}
        diffBefore={modalSelected.map((v) => v.rotulo_observado)}
        diffAfter={modalCluster?.canonico_proposto ?? ''}
        defaultJustification={
          modalCluster
            ? `Variantes confirmadas como equivalentes sob ${modalCluster.canonico_proposto} (${modalCluster.algoritmo}, escore ${modalCluster.escore_cluster.toFixed(2)}).`
            : ''
        }
        onCancel={() => {
          if (!submitting) setModalCluster(null);
        }}
        onConfirm={(justificativa) => {
          void handleConfirmDecision(justificativa);
        }}
      />
    </div>
  );
};
