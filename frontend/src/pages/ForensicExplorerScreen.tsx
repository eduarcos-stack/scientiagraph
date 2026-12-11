import React, { useCallback, useEffect, useState } from 'react';
import {
  Check,
  ChevronLeft,
  ChevronRight,
  Copy,
  ExternalLink,
  FileCode2,
  FileText,
  Fingerprint,
  Search,
  X,
} from 'lucide-react';
import { fetchArticleProvenance, fetchArticles } from '../lib/api';
import type {
  ForensicArticleRecord,
  JournalCoverageRow,
  ProvenanceResponse,
} from '../shared/types';
import {
  AbsentField,
  ApiErrorBanner,
  HumanValidatedBadge,
  LayerTag,
  SeverityBadge,
  SkeletonPanel,
} from '../components/EpistemicPrimitives';

interface ForensicExplorerScreenProps {
  initialJournalFilter?: string;
  journals?: JournalCoverageRow[];
}

type StatusFilter = 'todos' | 'validado_humano' | 'conflito_val008' | 'pendente_revisao' | 'com_ausentes';
type DrawerTab = 'comparacao' | 'proveniencia' | 'payload';

const PAGE_SIZE = 15;

export const ForensicExplorerScreen: React.FC<ForensicExplorerScreenProps> = ({
  initialJournalFilter = 'ALL',
  journals = [],
}) => {
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [journalFilter, setJournalFilter] = useState(initialJournalFilter);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('todos');
  const [page, setPage] = useState(1);

  const [rows, setRows] = useState<ForensicArticleRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedRecord, setSelectedRecord] = useState<ProvenanceResponse | null>(null);
  const [drawerLoading, setDrawerLoading] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [drawerTab, setDrawerTab] = useState<DrawerTab>('comparacao');
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  useEffect(() => {
    setJournalFilter(initialJournalFilter);
    setPage(1);
  }, [initialJournalFilter]);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedSearch(search), 250);
    return () => window.clearTimeout(t);
  }, [search]);

  const loadArticles = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchArticles({
        page,
        pageSize: PAGE_SIZE,
        journal: journalFilter,
        status: statusFilter,
        search: debouncedSearch,
      });
      setRows(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao consultar artigos.');
    } finally {
      setLoading(false);
    }
  }, [page, journalFilter, statusFilter, debouncedSearch]);

  useEffect(() => {
    void loadArticles();
  }, [loadArticles]);

  useEffect(() => {
    if (!drawerOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setDrawerOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [drawerOpen]);

  const openRowDrawer = async (rec: ForensicArticleRecord) => {
    setDrawerOpen(true);
    setDrawerLoading(true);
    try {
      const full = await fetchArticleProvenance(rec.art_id);
      setSelectedRecord(full);
    } catch {
      setSelectedRecord(null);
    } finally {
      setDrawerLoading(false);
    }
  };

  const safePage = Math.min(page, totalPages);
  const paginatedRows = rows;

  const handleCopy = (key: string, text: string) => {
    navigator.clipboard?.writeText(text).catch(() => {});
    setCopiedKey(key);
    window.setTimeout(() => setCopiedKey(null), 1800);
  };

  return (
    <div className="space-y-4">
      {/* Cabeçalho */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <LayerTag layer="bronze" />
            <LayerTag layer="silver" />
            <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
              RASTREABILIDADE POR LINHA · BLOCO II
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            Explorador Forense de Artigos &amp; Proveniência
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5">
            Clique em qualquer registro para inspecionar o comparativo <strong>Observado × Normalizado</strong>, os 6 campos de proveniência do Bloco II e o payload Bronze imutável.
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            if (selectedRecord) setDrawerOpen(true);
            else if (rows[0]) void openRowDrawer(rows[0]);
          }}
          disabled={!selectedRecord && rows.length === 0}
          className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12.5px] font-medium whitespace-nowrap transition-colors hover:bg-[var(--sg-bg-hover)] cursor-pointer disabled:opacity-45"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-strong)',
            color: 'var(--sg-brand-primary)',
          }}
        >
          <Fingerprint className="w-3.5 h-3.5" />
          <span>Abrir ProvenanceDrawer ({selectedRecord?.art_id ?? 'ART-'})</span>
        </button>
      </div>

      {/* Barra de filtros do ForensicDataTable */}
      <div
        className="rounded-[8px] border p-3.5 flex flex-wrap items-center gap-3"
        style={{
          backgroundColor: 'var(--sg-bg-surface)',
          borderColor: 'var(--sg-border-default)',
        }}
      >
        <div className="relative flex-1 min-w-[240px]">
          <Search className="w-3.5 h-3.5 text-[var(--sg-fg-muted)] absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Buscar por ART-ID, AUT-ID, título, autor, DOI ou ORCID..."
            className="w-full rounded-[6px] border pl-8 pr-3 py-1.5 text-[13px]"
            style={{
              backgroundColor: 'var(--sg-bg-canvas)',
              borderColor: 'var(--sg-border-strong)',
              color: 'var(--sg-fg-primary)',
            }}
          />
        </div>

        <select
          aria-label="Filtrar por periódico"
          value={journalFilter}
          onChange={(e) => {
            setJournalFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-[6px] border px-3 py-1.5 text-[12.5px]"
          style={{
            backgroundColor: 'var(--sg-bg-canvas)',
            borderColor: 'var(--sg-border-strong)',
            color: 'var(--sg-fg-primary)',
          }}
        >
          <option value="ALL">Todos os periódicos ({journals.length || 17})</option>
          {journals.map((j) => (
            <option key={j.per_id} value={j.sigla}>
              {j.sigla} — {j.titulo}
            </option>
          ))}
        </select>

        <select
          aria-label="Filtrar por status epistêmico"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value as StatusFilter);
            setPage(1);
          }}
          className="rounded-[6px] border px-3 py-1.5 text-[12.5px]"
          style={{
            backgroundColor: 'var(--sg-bg-canvas)',
            borderColor: 'var(--sg-border-strong)',
            color: 'var(--sg-fg-primary)',
          }}
        >
          <option value="todos">Todos os status</option>
          <option value="validado_humano">Validado por humano</option>
          <option value="conflito_val008">Conflito VAL-008</option>
          <option value="pendente_revisao">Pendente de revisão</option>
          <option value="com_ausentes">Com campos ausentes na fonte</option>
        </select>

        {(journalFilter !== 'ALL' || statusFilter !== 'todos' || search.trim() !== '') && (
          <button
            type="button"
            onClick={() => {
              setSearch('');
              setJournalFilter('ALL');
              setStatusFilter('todos');
              setPage(1);
            }}
            className="text-[12px] font-medium text-[var(--sg-brand-accent-text)] hover:underline cursor-pointer"
          >
            Limpar filtros
          </button>
        )}
      </div>

      {error && <ApiErrorBanner message={error} onRetry={() => void loadArticles()} />}

      {/* ForensicDataTable */}
      {loading && rows.length === 0 ? (
        <SkeletonPanel rows={8} label="Consultando registros paginados no servidor..." />
      ) : (
      <section
        aria-label="Tabela forense de artigos"
        className="rounded-[8px] border overflow-hidden"
        style={{
          backgroundColor: 'var(--sg-bg-surface)',
          borderColor: 'var(--sg-border-default)',
        }}
      >
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr
                className="border-b text-[11.5px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-default)',
                }}
              >
                <th className="py-2.5 px-3.5">ART-ID / Ano</th>
                <th className="py-2.5 px-3">Artigo &amp; Periódico</th>
                <th className="py-2.5 px-3">Autor Principal / Afiliação</th>
                <th className="py-2.5 px-3">Identificadores (OJS · DOI · ORCID)</th>
                <th className="py-2.5 px-3">Status Epistêmico</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--sg-border-default)] text-[13px]">
              {paginatedRows.map((rec) => {
                const isSelected = drawerOpen && selectedRecord?.art_id === rec.art_id;
                return (
                  <tr
                    key={rec.art_id}
                    onClick={() => openRowDrawer(rec)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        openRowDrawer(rec);
                      }
                    }}
                    tabIndex={0}
                    className="cursor-pointer transition-colors hover:bg-[var(--sg-bg-hover)]"
                    style={isSelected ? { backgroundColor: 'var(--sg-bg-selected)' } : undefined}
                  >
                    <td className="py-3 px-3.5 align-top whitespace-nowrap">
                      <div className="sg-tabular text-[12px] font-semibold text-[var(--sg-brand-primary)]">
                        {rec.art_id}
                      </div>
                      <div className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)] mt-0.5">
                        {rec.ano ?? '—'} {rec.periodo ? `· ${rec.periodo}` : ''}
                      </div>
                    </td>

                    <td className="py-3 px-3 align-top max-w-md">
                      <div className="font-medium text-[var(--sg-fg-primary)] leading-snug">
                        {rec.titulo_normalizado}
                      </div>
                      <div className="text-[11.5px] text-[var(--sg-fg-muted)] mt-1 flex items-center gap-1.5">
                        <span className="sg-tabular font-semibold text-[var(--sg-fg-secondary)]">
                          {rec.journal_sigla}
                        </span>
                        <span>·</span>
                        <span>{rec.journal_titulo}</span>
                      </div>
                    </td>

                    <td className="py-3 px-3 align-top">
                      <div className="font-medium text-[var(--sg-fg-primary)]">
                        {rec.autor_normalizado ?? <AbsentField compact />}
                      </div>
                      <div className="sg-tabular text-[11px] text-[var(--sg-fg-muted)] mb-1">
                        {rec.autor_id ?? '—'}
                      </div>
                      {rec.afiliacao_normalizada ? (
                        <div className="text-[12px] text-[var(--sg-fg-secondary)]">
                          {rec.afiliacao_normalizada}
                        </div>
                      ) : (
                        <AbsentField />
                      )}
                    </td>

                    <td
                      className="py-3 px-3 align-top space-y-1.5"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <div className="flex flex-wrap items-center gap-1.5">
                        {rec.url_ojs ? (
                          <a
                            href={rec.url_ojs}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-[4px] border px-1.5 py-0.5 text-[11px] font-semibold text-[var(--sg-brand-primary)] hover:bg-[var(--sg-bg-subtle)]"
                            style={{ borderColor: 'var(--sg-border-strong)' }}
                          >
                            <span>OJS</span>
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        ) : (
                          <AbsentField compact />
                        )}
                        {rec.url_acervo_ojs && (
                          <a
                            href={rec.url_acervo_ojs}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-[4px] border px-1.5 py-0.5 text-[11px] font-medium text-[var(--sg-fg-secondary)] hover:bg-[var(--sg-bg-subtle)]"
                            style={{ borderColor: 'var(--sg-border-default)' }}
                            title="Abrir Acervo OJS (/issue/archive)"
                          >
                            <span>Acervo</span>
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        )}

                        {rec.doi_normalizado ? (
                          <a
                            href={`https://doi.org/${rec.doi_normalizado}`}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-[4px] border px-1.5 py-0.5 text-[11px] sg-tabular text-[var(--sg-brand-accent-text)] hover:bg-[var(--sg-bg-subtle)]"
                            style={{ borderColor: 'var(--sg-border-strong)' }}
                            title={`DOI ${rec.doi_normalizado}`}
                          >
                            <span>DOI</span>
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        ) : (
                          <AbsentField compact />
                        )}
                      </div>

                      <div>
                        {rec.orcid_normalizado ? (
                          <a
                            href={`https://orcid.org/${rec.orcid_normalizado}`}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1.5 text-[11.5px] sg-tabular hover:underline"
                            style={{ color: 'var(--sg-orcid-text)' }}
                          >
                            <span
                              className="inline-flex items-center justify-center w-4 h-4 rounded-full text-[9px] font-bold text-slate-900 shrink-0"
                              style={{ backgroundColor: 'var(--sg-orcid-green)' }}
                            >
                              iD
                            </span>
                            <span>{rec.orcid_normalizado}</span>
                          </a>
                        ) : (
                          <AbsentField />
                        )}
                      </div>
                    </td>

                    <td className="py-3 px-3 align-top">
                      {rec.status_epistemico === 'validado_humano' && rec.validacao_humana && (
                        <HumanValidatedBadge
                          revisor={rec.validacao_humana.revisor}
                          utc={rec.validacao_humana.utc}
                          decId={rec.validacao_humana.dec_id}
                        />
                      )}
                      {rec.status_epistemico === 'conflito_val008' && (
                        <SeverityBadge severity="erro" label="VAL-008 Conflito ORCID" />
                      )}
                      {rec.status_epistemico === 'pendente_revisao' && (
                        <SeverityBadge severity="info" label="Pendente de revisão" />
                      )}
                    </td>
                  </tr>
                );
              })}

              {paginatedRows.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-10 text-center text-[13px] text-[var(--sg-fg-muted)]">
                    Nenhum artigo encontrado para os critérios selecionados.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {/* Paginação */}
        <div
          className="flex items-center justify-between gap-3 px-4 py-2.5 border-t text-[12.5px]"
          style={{
            backgroundColor: 'var(--sg-bg-subtle)',
            borderColor: 'var(--sg-border-default)',
          }}
        >
          <div className="text-[var(--sg-fg-secondary)]">
            Exibindo{' '}
            <span className="sg-tabular font-semibold text-[var(--sg-fg-primary)]">
              {total === 0 ? 0 : (safePage - 1) * PAGE_SIZE + 1}–
              {Math.min(safePage * PAGE_SIZE, total)}
            </span>{' '}
            de <span className="sg-tabular font-semibold">{total.toLocaleString('pt-BR')}</span> registros no servidor
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 rounded-[6px] border px-2.5 py-1 text-[12px] font-medium disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed hover:bg-[var(--sg-bg-hover)]"
              style={{
                backgroundColor: 'var(--sg-bg-surface)',
                borderColor: 'var(--sg-border-strong)',
                color: 'var(--sg-fg-primary)',
              }}
            >
              <ChevronLeft className="w-3.5 h-3.5" />
              <span>Anterior</span>
            </button>
            <span className="sg-tabular px-2 text-[12px] text-[var(--sg-fg-muted)]">
              Página {safePage} / {totalPages}
            </span>
            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="inline-flex items-center gap-1 rounded-[6px] border px-2.5 py-1 text-[12px] font-medium disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed hover:bg-[var(--sg-bg-hover)]"
              style={{
                backgroundColor: 'var(--sg-bg-surface)',
                borderColor: 'var(--sg-border-strong)',
                color: 'var(--sg-fg-primary)',
              }}
            >
              <span>Próxima</span>
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </section>
      )}

      {/* ProvenanceDrawer (480px à direita com 3 abas) */}
      {drawerOpen && (drawerLoading || selectedRecord) && (
        <div
          className="fixed inset-0 z-40 flex justify-end bg-slate-950/35"
          onClick={(e) => {
            if (e.target === e.currentTarget) setDrawerOpen(false);
          }}
        >
          <aside
            role="dialog"
            aria-modal="true"
            aria-label={`Proveniência de ${selectedRecord?.art_id ?? ''}`}
            className="w-full max-w-[480px] h-full flex flex-col border-l"
            style={{
              backgroundColor: 'var(--sg-bg-surface)',
              borderColor: 'var(--sg-border-strong)',
              boxShadow: 'var(--sg-shadow-popover)',
            }}
          >
            {drawerLoading || !selectedRecord ? (
              <div className="p-5">
                <SkeletonPanel rows={6} label="Carregando proveniência Bloco II e payload Bronze..." />
              </div>
            ) : (
            <>
            {/* Header do Drawer */}
            <div
              className="px-5 py-4 border-b flex items-start justify-between gap-3"
              style={{
                backgroundColor: 'var(--sg-bg-subtle)',
                borderColor: 'var(--sg-border-default)',
              }}
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="sg-tabular text-[12.5px] font-semibold text-[var(--sg-brand-primary)]">
                    {selectedRecord.art_id}
                  </span>
                  <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
                    {selectedRecord.journal_sigla} · {selectedRecord.ano}
                  </span>
                </div>
                <h2 className="text-[14.5px] font-semibold text-[var(--sg-fg-primary)] leading-snug mt-1">
                  {selectedRecord.titulo_normalizado}
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="p-1.5 rounded-[6px] text-[var(--sg-fg-muted)] hover:bg-[var(--sg-bg-hover)] hover:text-[var(--sg-fg-primary)] cursor-pointer"
                aria-label="Fechar painel de proveniência"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* 3 Abas do ProvenanceDrawer */}
            <div
              className="grid grid-cols-3 border-b text-[12px] font-medium"
              style={{
                backgroundColor: 'var(--sg-bg-canvas)',
                borderColor: 'var(--sg-border-default)',
              }}
              role="tablist"
            >
              {[
                { id: 'comparacao' as const, label: 'Observado × Normalizado', Icon: FileText },
                { id: 'proveniencia' as const, label: 'Proveniência Bloco II', Icon: Fingerprint },
                { id: 'payload' as const, label: 'Payload Bronze JSON', Icon: FileCode2 },
              ].map(({ id, label, Icon }) => {
                const active = drawerTab === id;
                return (
                  <button
                    key={id}
                    role="tab"
                    aria-selected={active}
                    type="button"
                    onClick={() => setDrawerTab(id)}
                    className="flex items-center justify-center gap-1.5 py-2.5 px-2 border-b-2 transition-colors cursor-pointer"
                    style={{
                      borderBottomColor: active ? 'var(--sg-brand-accent-graphic)' : 'transparent',
                      color: active ? 'var(--sg-brand-primary)' : 'var(--sg-fg-muted)',
                      backgroundColor: active ? 'var(--sg-bg-surface)' : 'transparent',
                    }}
                  >
                    <Icon className="w-3.5 h-3.5 shrink-0" />
                    <span className="truncate">{label}</span>
                  </button>
                );
              })}
            </div>

            {/* Conteúdo rolável do Drawer */}
            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {selectedRecord.status_epistemico === 'conflito_val008' && selectedRecord.val008_detalhe && (
                <div
                  className="rounded-[6px] border p-3 text-[12.5px]"
                  style={{
                    backgroundColor: 'var(--sg-status-error-bg)',
                    borderColor: 'var(--sg-status-error-border)',
                    color: 'var(--sg-status-error-fg)',
                  }}
                >
                  <div className="font-semibold mb-1">VAL-008 · Conflito Crítico de ORCID</div>
                  <p className="leading-relaxed">{selectedRecord.val008_detalhe}</p>
                </div>
              )}

              {selectedRecord.status_epistemico === 'validado_humano' && selectedRecord.validacao_humana && (
                <div className="flex items-center justify-between gap-2">
                  <HumanValidatedBadge
                    revisor={selectedRecord.validacao_humana.revisor}
                    utc={selectedRecord.validacao_humana.utc}
                    decId={selectedRecord.validacao_humana.dec_id}
                  />
                  <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
                    {selectedRecord.validacao_humana.dec_id}
                  </span>
                </div>
              )}

              {/* ABA 1: Observado × Normalizado (lado a lado Bronze vs Silver) */}
              {drawerTab === 'comparacao' && (
                <div className="space-y-3">
                  <div className="grid grid-cols-2 gap-2.5">
                    <div
                      className="sg-stratum-bronze rounded-[6px] border p-2.5"
                      style={{
                        backgroundColor: 'var(--sg-layer-bronze-bg)',
                        borderColor: 'var(--sg-border-default)',
                      }}
                    >
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--sg-layer-bronze-fg)]">
                        Camada Bronze
                      </div>
                      <div className="text-[11.5px] text-[var(--sg-fg-secondary)]">
                        Dado bruto observado na fonte
                      </div>
                    </div>
                    <div
                      className="sg-stratum-silver rounded-[6px] border p-2.5"
                      style={{
                        backgroundColor: 'var(--sg-layer-silver-bg)',
                        borderColor: 'var(--sg-border-default)',
                      }}
                    >
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--sg-layer-silver-fg)]">
                        Camada Silver
                      </div>
                      <div className="text-[11.5px] text-[var(--sg-fg-secondary)]">
                        Normalizado &amp; reconciliado
                      </div>
                    </div>
                  </div>

                  {[
                    {
                      campo: 'Título',
                      bronze: selectedRecord.titulo_observado,
                      silver: selectedRecord.titulo_normalizado,
                      mono: false,
                    },
                    {
                      campo: 'Autor principal',
                      bronze: selectedRecord.autor_observado,
                      silver: selectedRecord.autor_normalizado,
                      mono: false,
                    },
                    {
                      campo: 'Afiliação institucional',
                      bronze: selectedRecord.afiliacao_observada,
                      silver: selectedRecord.afiliacao_normalizada,
                      mono: false,
                    },
                    {
                      campo: 'ORCID',
                      bronze: selectedRecord.orcid_observado,
                      silver: selectedRecord.orcid_normalizado,
                      mono: true,
                    },
                    {
                      campo: 'DOI',
                      bronze: selectedRecord.doi_observado,
                      silver: selectedRecord.doi_normalizado,
                      mono: true,
                    },
                    {
                      campo: 'Palavras-chave',
                      bronze: selectedRecord.palavras_chave_observadas,
                      silver: selectedRecord.palavras_chave_normalizadas
                        ? selectedRecord.palavras_chave_normalizadas.join(' · ')
                        : null,
                      mono: false,
                    },
                  ].map((item) => (
                    <div key={item.campo} className="space-y-1">
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)]">
                        {item.campo}
                      </div>
                      <div className="grid grid-cols-2 gap-2.5">
                        <div
                          className="sg-stratum-bronze rounded-[6px] border p-2.5 text-[12.5px] break-words"
                          style={{
                            backgroundColor: 'var(--sg-bg-canvas)',
                            borderColor: 'var(--sg-border-default)',
                          }}
                        >
                          {item.bronze ? (
                            <span className={item.mono ? 'sg-tabular text-[11.5px]' : ''}>
                              {item.bronze}
                            </span>
                          ) : (
                            <AbsentField />
                          )}
                        </div>
                        <div
                          className="sg-stratum-silver rounded-[6px] border p-2.5 text-[12.5px] break-words"
                          style={{
                            backgroundColor: 'var(--sg-bg-canvas)',
                            borderColor: 'var(--sg-border-default)',
                          }}
                        >
                          {item.silver ? (
                            <span
                              className={
                                item.mono
                                  ? 'sg-tabular text-[11.5px] font-medium text-[var(--sg-brand-primary)]'
                                  : 'font-medium text-[var(--sg-fg-primary)]'
                              }
                            >
                              {item.silver}
                            </span>
                          ) : (
                            <AbsentField />
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* ABA 2: Proveniência Bloco II (6 campos obrigatórios + SHA-256) */}
              {drawerTab === 'proveniencia' && (
                <div className="space-y-3">
                  <p className="text-[12.5px] text-[var(--sg-fg-secondary)]">
                    Os 6 campos obrigatórios de rastreabilidade do Bloco II garantem auditoria integral da origem editorial até a camada analítica Gold.
                  </p>
                  <dl className="divide-y divide-[var(--sg-border-default)] rounded-[8px] border border-[var(--sg-border-default)] overflow-hidden">
                    {[
                      {
                        num: '01',
                        label: 'Fonte de coleta',
                        value: selectedRecord.proveniencia_bloco2.fonte_coleta,
                        mono: false,
                      },
                      {
                        num: '02',
                        label: 'Arquivo de origem',
                        value: selectedRecord.proveniencia_bloco2.arquivo_origem,
                        mono: true,
                      },
                      {
                        num: '03',
                        label: 'Linha na planilha / registro',
                        value:
                          selectedRecord.proveniencia_bloco2.linha_planilha !== null
                            ? `Linha #${selectedRecord.proveniencia_bloco2.linha_planilha}`
                            : '— Ausente na fonte',
                        mono: true,
                      },
                      {
                        num: '04',
                        label: 'Data da coleta (UTC)',
                        value: selectedRecord.proveniencia_bloco2.data_coleta_utc ?? '— Ausente na fonte',
                        mono: true,
                      },
                      {
                        num: '05',
                        label: 'Versão do pipeline',
                        value: selectedRecord.proveniencia_bloco2.versao_pipeline ?? '—',
                        mono: true,
                      },
                      {
                        num: '06',
                        label: 'Regras de validação aplicadas',
                        value: selectedRecord.proveniencia_bloco2.regras_aplicadas.join(', ') || '—',
                        mono: true,
                      },
                    ].map((field) => (
                      <div
                        key={field.num}
                        className="px-3.5 py-2.5 flex flex-col gap-0.5"
                        style={{ backgroundColor: 'var(--sg-bg-canvas)' }}
                      >
                        <dt className="text-[11px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)] flex items-center gap-1.5">
                          <span className="sg-tabular text-[var(--sg-brand-accent-text)]">
                            {field.num}
                          </span>
                          <span>{field.label}</span>
                        </dt>
                        <dd
                          className={`text-[12.5px] text-[var(--sg-fg-primary)] break-words ${
                            field.mono ? 'sg-tabular' : ''
                          }`}
                        >
                          {field.value ?? <AbsentField compact />}
                        </dd>
                      </div>
                    ))}
                  </dl>

                  {/* Hash SHA-256 */}
                  <div
                    className="sg-stratum-bronze rounded-[8px] border p-3.5"
                    style={{
                      backgroundColor: 'var(--sg-bg-subtle)',
                      borderColor: 'var(--sg-border-default)',
                    }}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1.5">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--sg-layer-bronze-fg)]">
                        Assinatura Criptográfica SHA-256 (Bronze)
                      </span>
                      {selectedRecord.proveniencia_bloco2.sha256 && (
                        <button
                          type="button"
                          onClick={() =>
                            handleCopy('sha256', selectedRecord.proveniencia_bloco2.sha256 ?? '')
                          }
                          className="inline-flex items-center gap-1 text-[11.5px] font-medium text-[var(--sg-brand-accent-text)] hover:underline cursor-pointer"
                        >
                          {copiedKey === 'sha256' ? (
                            <>
                              <Check className="w-3.5 h-3.5" />
                              <span>Copiado</span>
                            </>
                          ) : (
                            <>
                              <Copy className="w-3.5 h-3.5" />
                              <span>Copiar</span>
                            </>
                          )}
                        </button>
                      )}
                    </div>
                    {selectedRecord.proveniencia_bloco2.sha256 ? (
                      <code className="sg-tabular block text-[11.5px] break-all text-[var(--sg-fg-primary)]">
                        {selectedRecord.proveniencia_bloco2.sha256}
                      </code>
                    ) : (
                      <AbsentField />
                    )}
                  </div>
                </div>
              )}

              {/* ABA 3: Payload Bronze JSON */}
              {drawerTab === 'payload' && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <LayerTag layer="bronze" />
                      <span className="text-[12px] text-[var(--sg-fg-muted)]">
                        Somente leitura · Imutável
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        handleCopy(
                          'json',
                          JSON.stringify(selectedRecord.payload_bronze_json, null, 2)
                        )
                      }
                      className="inline-flex items-center gap-1.5 rounded-[6px] border px-2.5 py-1 text-[12px] font-medium transition-colors hover:bg-[var(--sg-bg-hover)] cursor-pointer"
                      style={{
                        backgroundColor: 'var(--sg-bg-surface)',
                        borderColor: 'var(--sg-border-strong)',
                        color: 'var(--sg-fg-primary)',
                      }}
                    >
                      {copiedKey === 'json' ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-[#166534] dark:text-[#86EFAC]" />
                          <span>JSON copiado</span>
                        </>
                      ) : (
                        <>
                          <Copy className="w-3.5 h-3.5" />
                          <span>Copiar JSON</span>
                        </>
                      )}
                    </button>
                  </div>

                  <pre
                    className="sg-stratum-bronze sg-tabular rounded-[8px] border p-3.5 text-[11.5px] leading-relaxed overflow-x-auto select-all"
                    style={{
                      backgroundColor: 'var(--sg-bg-canvas)',
                      borderColor: 'var(--sg-border-default)',
                      color: 'var(--sg-fg-primary)',
                    }}
                  >
                    {JSON.stringify(selectedRecord.payload_bronze_json, null, 2)}
                  </pre>
                </div>
              )}
            </div>
            </>
            )}
          </aside>
        </div>
      )}
    </div>
  );
};
