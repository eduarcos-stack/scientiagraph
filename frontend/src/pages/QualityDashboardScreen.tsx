import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpDown,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileSearch,
  Radar,
  Search,
  ShieldAlert,
} from 'lucide-react';
import { fetchQualityDashboard } from '../lib/api';
import type { JournalCoverageRow, QualityDashboardResponse } from '../shared/types';
import {
  AbsentField,
  ApiErrorBanner,
  LayerTag,
  SeverityBadge,
  SkeletonPanel,
} from '../components/EpistemicPrimitives';

interface QualityDashboardScreenProps {
  onOpenForensicForJournal: (sigla: string) => void;
  onInspectJournalOjs: (perId: string) => void;
  onNavigateScreen: (screenId: string) => void;
  onSummaryLoaded?: (val008Total: number, journals: JournalCoverageRow[]) => void;
}

type CoverageFilter = 'todos' | 'alerta_50' | 'val008';
type SortKey = 'per_id' | 'artigos' | 'autorias' | 'cobertura_institucional_pct' | 'val008_abertos';

export const QualityDashboardScreen: React.FC<QualityDashboardScreenProps> = ({
  onOpenForensicForJournal,
  onInspectJournalOjs,
  onNavigateScreen,
  onSummaryLoaded,
}) => {
  const [data, setData] = useState<QualityDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<CoverageFilter>('todos');
  const [sortKey, setSortKey] = useState<SortKey>('per_id');
  const [sortAsc, setSortAsc] = useState(true);
  const [showRulesDrawer, setShowRulesDrawer] = useState(false);
  const [inspectPerId, setInspectPerId] = useState<string>('');

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchQualityDashboard();
      setData(res);
      if (res.journals.length > 0) {
        setInspectPerId((prev) => prev || res.journals[0].per_id);
      }
      onSummaryLoaded?.(res.totals.val008_abertos, res.journals);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao carregar dashboard de qualidade.');
    } finally {
      setLoading(false);
    }
  }, [onSummaryLoaded]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const journals = data?.journals ?? [];
  const rules = data?.rules ?? [];
  const totals = data?.totals;

  const lowCoverageJournals = useMemo(
    () => journals.filter((j) => j.cobertura_institucional_pct !== null && j.cobertura_institucional_pct < 50),
    [journals]
  );
  const totalVal008 = totals?.val008_abertos ?? 0;
  const countLowCoverage = lowCoverageJournals.length;
  const countWithVal008 = useMemo(
    () => journals.filter((j) => j.val008_abertos > 0).length,
    [journals]
  );

  const filteredRows = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = journals.filter((row) => {
      if (filter === 'alerta_50' && (row.cobertura_institucional_pct === null || row.cobertura_institucional_pct >= 50)) {
        return false;
      }
      if (filter === 'val008' && row.val008_abertos === 0) return false;
      if (!q) return true;
      return (
        row.titulo.toLowerCase().includes(q) ||
        row.sigla.toLowerCase().includes(q) ||
        row.per_id.toLowerCase().includes(q) ||
        (row.instituicao_editora?.toLowerCase().includes(q) ?? false) ||
        (row.issn?.toLowerCase().includes(q) ?? false)
      );
    });

    return [...list].sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (av === null && bv === null) return 0;
      if (av === null) return 1;
      if (bv === null) return -1;
      if (typeof av === 'number' && typeof bv === 'number') {
        return sortAsc ? av - bv : bv - av;
      }
      return sortAsc
        ? String(av).localeCompare(String(bv))
        : String(bv).localeCompare(String(av));
    });
  }, [journals, search, filter, sortKey, sortAsc]);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setSortAsc(!sortAsc);
    else {
      setSortKey(key);
      setSortAsc(key === 'per_id');
    }
  };

  const formatPtNumber = (n: number) => n.toLocaleString('pt-BR');
  const formatPct = (n: number) => `${n.toFixed(2).replace('.', ',')}%`;

  const renderCoverageCell = (row: JournalCoverageRow) => {
    if (row.cobertura_institucional_pct === null) {
      return <AbsentField compact />;
    }
    const isLow = row.cobertura_institucional_pct < 50;
    return (
      <div className="flex items-center justify-end gap-2">
        <div className="w-20 h-1.5 rounded-full overflow-hidden bg-[var(--sg-bg-subtle)] border border-[var(--sg-border-default)] hidden xl:block">
          <div
            className="h-full"
            style={{
              width: `${Math.min(100, row.cobertura_institucional_pct)}%`,
              backgroundColor: isLow ? '#B45309' : '#0D9488',
            }}
          />
        </div>
        {isLow ? (
          <SeverityBadge
            severity="alerta"
            label={`${formatPct(row.cobertura_institucional_pct)} (< 50%)`}
            className="sg-tabular"
          />
        ) : (
          <span className="sg-tabular text-[13px] font-medium text-[var(--sg-fg-primary)]">
            {formatPct(row.cobertura_institucional_pct)}
          </span>
        )}
      </div>
    );
  };

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <SkeletonPanel rows={4} label="Carregando métricas de qualidade do corpus..." />
        <SkeletonPanel rows={8} label="Carregando cobertura dos 17 periódicos..." />
      </div>
    );
  }

  if (error && !data) {
    return <ApiErrorBanner message={error} onRetry={() => void loadData()} />;
  }

  const avgAuthors =
    totals && totals.artigos > 0 ? (totals.autorias / totals.artigos).toFixed(2).replace('.', ',') : '—';
  const qualisA1 = journals.filter((j) => j.qualis_2021_2024 === 'A1').length;
  const qualisA2 = journals.filter((j) => j.qualis_2021_2024 === 'A2').length;

  return (
    <div className="space-y-5">
      {/* Cabeçalho contextual da Tela 1 */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <LayerTag layer="silver" />
            <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
              CORPUS BRAPCI / PPGCI-UFES · {totals?.janela_temporal ?? '2015–2025'}
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            Dashboard de Qualidade do Corpus
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5">
            Cobertura editorial, ressalvas institucionais (&lt; 50%) e conflitos críticos de identidade abertos nos 17 periódicos brasileiros de Ciência da Informação.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => onNavigateScreen('tela-11')}
            className="rounded-[6px] border px-3 py-1.5 text-[12.5px] font-medium whitespace-nowrap transition-colors hover:bg-[var(--sg-bg-hover)] cursor-pointer"
            style={{
              backgroundColor: 'var(--sg-bg-surface)',
              borderColor: 'var(--sg-border-strong)',
              color: 'var(--sg-brand-primary)',
            }}
          >
            Ir ao Estúdio em Lote (Tela 11)
          </button>

          <div
            className="inline-flex items-center rounded-[6px] border overflow-hidden"
            style={{
              backgroundColor: 'var(--sg-bg-surface)',
              borderColor: 'var(--sg-border-strong)',
            }}
          >
            <select
              aria-label="Selecionar periódico para auditoria OJS"
              value={inspectPerId}
              onChange={(e) => setInspectPerId(e.target.value)}
              className="px-2.5 py-1.5 text-[12.5px] sg-tabular bg-transparent outline-none cursor-pointer"
              style={{ color: 'var(--sg-fg-primary)' }}
            >
              {journals.map((j) => (
                <option key={j.per_id} value={j.per_id}>
                  {j.sigla} — {j.titulo.length > 26 ? `${j.titulo.slice(0, 26)}…` : j.titulo}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={!inspectPerId}
              onClick={() => onInspectJournalOjs(inspectPerId)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-[12.5px] font-semibold text-white whitespace-nowrap transition-opacity hover:opacity-95 cursor-pointer disabled:opacity-45"
              style={{ backgroundColor: '#1B365D' }}
              title="Abrir Auditoria ao Vivo OJS / OAI-PMH (Tela 2) para o periódico selecionado"
            >
              <Radar className="w-3.5 h-3.5" />
              <span>Inspecionar Periódico</span>
            </button>
          </div>
        </div>
      </div>

      {/* 4 KPI Cards */}
      <section aria-label="Indicadores principais do corpus" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3.5">
        <div
          className="sg-stratum-bronze rounded-[8px] border p-4"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-default)',
          }}
        >
          <div className="text-[11.5px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)]">
            Artigos Elegíveis
          </div>
          <div className="mt-1.5 flex items-baseline gap-2">
            <span className="sg-tabular text-[26px] font-semibold text-[var(--sg-fg-primary)]">
              {formatPtNumber(totals?.artigos_elegiveis ?? 0)}
            </span>
            <span className="text-[12px] text-[var(--sg-fg-muted)]">
              de {formatPtNumber(totals?.artigos ?? 0)} totais
            </span>
          </div>
          <div className="mt-2 text-[12px] text-[var(--sg-fg-secondary)]">
            Deduplicados via <span className="sg-tabular">SHA-256</span> na camada Bronze
          </div>
        </div>

        <div
          className="sg-stratum-silver rounded-[8px] border p-4"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-default)',
          }}
        >
          <div className="text-[11.5px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)]">
            Autorias Registradas
          </div>
          <div className="mt-1.5 flex items-baseline gap-2">
            <span className="sg-tabular text-[26px] font-semibold text-[var(--sg-fg-primary)]">
              {formatPtNumber(totals?.autorias ?? 0)}
            </span>
            <span className="text-[12px] text-[var(--sg-fg-muted)]">vínculos</span>
          </div>
          <div className="mt-2 text-[12px] text-[var(--sg-fg-secondary)]">
            Média de <span className="sg-tabular font-medium">{avgAuthors}</span> autores por artigo no período
          </div>
        </div>

        <div
          className="sg-stratum-gold rounded-[8px] border p-4"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-default)',
          }}
        >
          <div className="text-[11.5px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)]">
            Periódicos no Corpus
          </div>
          <div className="mt-1.5 flex items-baseline gap-2">
            <span className="sg-tabular text-[26px] font-semibold text-[var(--sg-fg-primary)]">
              {totals?.periodicos_ativos ?? 0} / {totals?.periodicos ?? 17}
            </span>
            <span className="text-[12px] text-[var(--sg-fg-muted)]">títulos A1–A2</span>
          </div>
          <div className="mt-2 flex items-center gap-1.5 text-[12px]" style={{ color: 'var(--sg-status-warn-fg)' }}>
            <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
            <span>
              <strong className="sg-tabular">{countLowCoverage}</strong> títulos com cobertura inst. &lt; 50%
            </span>
          </div>
        </div>

        <div
          className="rounded-[8px] border p-4"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-default)',
            borderLeft: '3px solid var(--sg-status-error-fg)',
          }}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11.5px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)]">
              Regras de Auditoria
            </span>
            <button
              type="button"
              onClick={() => setShowRulesDrawer(!showRulesDrawer)}
              className="inline-flex items-center gap-1 text-[11.5px] font-medium text-[var(--sg-brand-accent-text)] hover:underline cursor-pointer"
            >
              <span>{showRulesDrawer ? 'Ocultar' : 'Ver 14 regras'}</span>
              {showRulesDrawer ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            </button>
          </div>
          <div className="mt-1.5 flex items-baseline gap-2">
            <span className="sg-tabular text-[26px] font-semibold text-[var(--sg-fg-primary)]">
              {totals?.regras_validacao ?? 14}
            </span>
            <span className="sg-tabular text-[12px] text-[var(--sg-fg-muted)]">VAL-001..014</span>
          </div>
          <div className="mt-2 flex items-center gap-1.5 text-[12px]" style={{ color: 'var(--sg-status-error-fg)' }}>
            <AlertCircle className="w-3.5 h-3.5 shrink-0" />
            <span>
              <strong className="sg-tabular">{totalVal008}</strong> conflitos críticos <span className="sg-tabular">VAL-008</span> abertos
            </span>
          </div>
        </div>
      </section>

      {/* Ressalva metodológica de cobertura (< 50%) + Conflitos VAL-008 */}
      {countLowCoverage > 0 && (
        <div
          className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 rounded-[8px] border px-4 py-3"
          style={{
            backgroundColor: 'var(--sg-status-warn-bg)',
            borderColor: 'var(--sg-status-warn-border)',
            color: 'var(--sg-status-warn-fg)',
          }}
        >
          <div className="flex items-start gap-2.5 text-[13px]">
            <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
            <div>
              <strong>Ressalva epistêmica acoplada à endogenia:</strong>{' '}
              {lowCoverageJournals.map((j, idx) => (
                <React.Fragment key={j.per_id}>
                  {idx > 0 ? ', ' : ''}
                  <em>{j.titulo}</em> (
                  <span className="sg-tabular font-semibold">
                    {j.cobertura_institucional_pct !== null ? formatPct(j.cobertura_institucional_pct) : '—'}
                  </span>
                  )
                </React.Fragment>
              ))}{' '}
              com cobertura institucional abaixo de 50% na fonte. Campos sem metadado são preservados como{' '}
              <em>— Ausente na fonte</em> (nunca imputados como zero).
            </div>
          </div>
          <button
            type="button"
            onClick={() => setFilter(filter === 'alerta_50' ? 'todos' : 'alerta_50')}
            className="shrink-0 rounded-[6px] border px-3 py-1.5 text-[12px] font-semibold whitespace-nowrap transition-colors cursor-pointer"
            style={{
              borderColor: 'var(--sg-status-warn-fg)',
              backgroundColor: 'var(--sg-bg-surface)',
              color: 'var(--sg-status-warn-fg)',
            }}
          >
            {filter === 'alerta_50' ? `Mostrar todos (${journals.length})` : `Filtrar < 50% (${countLowCoverage})`}
          </button>
        </div>
      )}

      {/* Painel expansível das 14 regras VAL-001..014 */}
      {showRulesDrawer && (
        <section
          aria-label="Catálogo das 14 regras de validação"
          className="rounded-[8px] border p-4"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-default)',
          }}
        >
          <div className="flex items-center justify-between gap-2 mb-3">
            <h2 className="text-[14px] font-semibold text-[var(--sg-fg-primary)]">
              Matriz de Validação Determinística (<span className="sg-tabular">VAL-001</span> a{' '}
              <span className="sg-tabular">VAL-014</span>)
            </h2>
            <span className="text-[12px] text-[var(--sg-fg-muted)]">
              Executadas em cada ingestão Bronze → Silver → Gold
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2.5">
            {rules.map((rule) => (
              <div
                key={rule.codigo}
                className="rounded-[6px] border p-2.5 flex flex-col justify-between gap-1.5"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor:
                    rule.codigo === 'VAL-008'
                      ? 'var(--sg-status-error-border)'
                      : 'var(--sg-border-default)',
                }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="sg-tabular text-[12px] font-semibold text-[var(--sg-brand-primary)]">
                    {rule.codigo}
                  </span>
                  <SeverityBadge
                    severity={rule.severidade}
                    label={
                      rule.ocorrencias_abertas === 0
                        ? 'Conforme'
                        : `${rule.ocorrencias_abertas} abertos`
                    }
                  />
                </div>
                <div className="text-[12.5px] font-medium text-[var(--sg-fg-primary)]">
                  {rule.nome}
                </div>
                <div className="text-[11.5px] text-[var(--sg-fg-muted)] leading-snug">
                  {rule.descricao}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Tabela de Cobertura por Periódico */}
      <section
        aria-label="Cobertura e alertas por periódico"
        className="rounded-[8px] border overflow-hidden"
        style={{
          backgroundColor: 'var(--sg-bg-surface)',
          borderColor: 'var(--sg-border-default)',
        }}
      >
        {/* Toolbar da tabela */}
        <div
          className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 border-b"
          style={{
            backgroundColor: 'var(--sg-bg-subtle)',
            borderColor: 'var(--sg-border-default)',
          }}
        >
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-[14px] font-semibold text-[var(--sg-fg-primary)] mr-2">
              Cobertura por Periódico ({filteredRows.length}/17)
            </h2>
            <button
              type="button"
              onClick={() => setFilter('todos')}
              className="rounded-[6px] border px-2.5 py-1 text-[12px] font-medium transition-colors cursor-pointer"
              style={{
                backgroundColor:
                  filter === 'todos' ? 'var(--sg-brand-primary)' : 'var(--sg-bg-surface)',
                color: filter === 'todos' ? '#FFFFFF' : 'var(--sg-fg-secondary)',
                borderColor:
                  filter === 'todos' ? 'var(--sg-brand-primary)' : 'var(--sg-border-default)',
              }}
            >
              Todos (17)
            </button>
            <button
              type="button"
              onClick={() => setFilter('alerta_50')}
              className="rounded-[6px] border px-2.5 py-1 text-[12px] font-medium transition-colors cursor-pointer"
              style={{
                backgroundColor:
                  filter === 'alerta_50' ? 'var(--sg-status-warn-bg)' : 'var(--sg-bg-surface)',
                color:
                  filter === 'alerta_50' ? 'var(--sg-status-warn-fg)' : 'var(--sg-fg-secondary)',
                borderColor:
                  filter === 'alerta_50' ? 'var(--sg-status-warn-border)' : 'var(--sg-border-default)',
              }}
            >
              Cobertura &lt; 50% ({countLowCoverage})
            </button>
            <button
              type="button"
              onClick={() => setFilter('val008')}
              className="rounded-[6px] border px-2.5 py-1 text-[12px] font-medium transition-colors cursor-pointer"
              style={{
                backgroundColor:
                  filter === 'val008' ? 'var(--sg-status-error-bg)' : 'var(--sg-bg-surface)',
                color:
                  filter === 'val008' ? 'var(--sg-status-error-fg)' : 'var(--sg-fg-secondary)',
                borderColor:
                  filter === 'val008' ? 'var(--sg-status-error-border)' : 'var(--sg-border-default)',
              }}
            >
              VAL-008 Conflito ORCID ({countWithVal008})
            </button>
          </div>

          <div className="relative w-full sm:w-64">
            <Search className="w-3.5 h-3.5 text-[var(--sg-fg-muted)] absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar periódico, sigla ou ISSN..."
              className="w-full rounded-[6px] border pl-8 pr-3 py-1.5 text-[12.5px]"
              style={{
                backgroundColor: 'var(--sg-bg-surface)',
                borderColor: 'var(--sg-border-strong)',
                color: 'var(--sg-fg-primary)',
              }}
            />
          </div>
        </div>

        {/* Tabela */}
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
                <th className="py-2.5 px-3.5">
                  <button
                    type="button"
                    onClick={() => toggleSort('per_id')}
                    className="inline-flex items-center gap-1 hover:text-[var(--sg-fg-primary)] cursor-pointer"
                  >
                    <span>ID / Periódico</span>
                    <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-3">Qualis</th>
                <th className="py-2.5 px-3 text-right">
                  <button
                    type="button"
                    onClick={() => toggleSort('artigos')}
                    className="inline-flex items-center gap-1 hover:text-[var(--sg-fg-primary)] cursor-pointer"
                  >
                    <span>Artigos</span>
                    <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-3 text-right">
                  <button
                    type="button"
                    onClick={() => toggleSort('autorias')}
                    className="inline-flex items-center gap-1 hover:text-[var(--sg-fg-primary)] cursor-pointer"
                  >
                    <span>Autorias</span>
                    <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-3 text-right">
                  <button
                    type="button"
                    onClick={() => toggleSort('cobertura_institucional_pct')}
                    className="inline-flex items-center gap-1 hover:text-[var(--sg-fg-primary)] cursor-pointer"
                  >
                    <span>Cobertura Inst.</span>
                    <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-3 text-right">DOI</th>
                <th className="py-2.5 px-3 text-right">ORCID</th>
                <th className="py-2.5 px-3">
                  <button
                    type="button"
                    onClick={() => toggleSort('val008_abertos')}
                    className="inline-flex items-center gap-1 hover:text-[var(--sg-fg-primary)] cursor-pointer"
                  >
                    <span>Erros Críticos</span>
                    <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="py-2.5 px-3.5 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--sg-border-default)] text-[13px]">
              {filteredRows.map((row) => {
                const isLowCov = row.cobertura_institucional_pct !== null && row.cobertura_institucional_pct < 50;
                return (
                  <tr
                    key={row.per_id}
                    className="transition-colors hover:bg-[var(--sg-bg-hover)]"
                    style={
                      isLowCov
                        ? { backgroundColor: 'color-mix(in srgb, var(--sg-status-warn-bg) 42%, transparent)' }
                        : undefined
                    }
                  >
                    <td className="py-2.5 px-3.5">
                      <div className="flex items-start gap-2">
                        <span className="sg-tabular text-[11.5px] font-semibold px-1.5 py-0.5 rounded-[4px] bg-[var(--sg-bg-subtle)] text-[var(--sg-brand-primary)] border border-[var(--sg-border-default)] shrink-0 mt-0.5">
                          {row.sigla}
                        </span>
                        <div className="min-w-0">
                          <div className="font-medium text-[var(--sg-fg-primary)] leading-snug">
                            {row.titulo}
                          </div>
                          <div className="text-[11.5px] text-[var(--sg-fg-muted)] flex flex-wrap items-center gap-x-2">
                            <span className="sg-tabular">{row.per_id}</span>
                            <span>·</span>
                            <span>{row.instituicao_editora ?? '—'}</span>
                            <span>·</span>
                            <span className="sg-tabular">ISSN {row.issn ?? '—'}</span>
                          </div>
                          {row.nota_metodologica && (
                            <div className="text-[11.5px] mt-0.5 text-[var(--sg-fg-secondary)]">
                              {row.nota_metodologica}
                            </div>
                          )}
                        </div>
                      </div>
                    </td>
                    <td className="py-2.5 px-3">
                      <span
                        className="sg-tabular inline-flex items-center rounded-[4px] border px-1.5 py-0.5 text-[11.5px] font-semibold"
                        style={{
                          backgroundColor:
                            row.qualis_2021_2024 === 'A1'
                              ? 'var(--sg-bg-selected)'
                              : 'var(--sg-bg-subtle)',
                          color:
                            row.qualis_2021_2024 === 'A1'
                              ? 'var(--sg-brand-primary)'
                              : 'var(--sg-fg-secondary)',
                          borderColor: 'var(--sg-border-default)',
                        }}
                      >
                        {row.qualis_2021_2024}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-right sg-tabular font-medium text-[var(--sg-fg-primary)]">
                      {formatPtNumber(row.artigos)}
                    </td>
                    <td className="py-2.5 px-3 text-right sg-tabular text-[var(--sg-fg-secondary)]">
                      {formatPtNumber(row.autorias)}
                    </td>
                    <td className="py-2.5 px-3 text-right">{renderCoverageCell(row)}</td>
                    <td className="py-2.5 px-3 text-right">
                      {row.cobertura_doi_pct === null ? (
                        <AbsentField compact />
                      ) : (
                        <span className="sg-tabular text-[12.5px] text-[var(--sg-fg-secondary)]">
                          {row.cobertura_doi_pct.toFixed(1).replace('.', ',')}%
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-right sg-tabular text-[12.5px] text-[var(--sg-fg-secondary)]">
                      {row.cobertura_orcid_pct === null ? (
                        <AbsentField compact />
                      ) : (
                        `${row.cobertura_orcid_pct.toFixed(1).replace('.', ',')}%`
                      )}
                    </td>
                    <td className="py-2.5 px-3">
                      {row.val008_abertos > 0 ? (
                        <SeverityBadge
                          severity="erro"
                          label={`VAL-008 · ${row.val008_abertos} Conflito${row.val008_abertos > 1 ? 's' : ''} ORCID`}
                        />
                      ) : (
                        <SeverityBadge severity="info" label="Sem conflitos" />
                      )}
                    </td>
                    <td className="py-2.5 px-3.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => onOpenForensicForJournal(row.sigla)}
                          className="rounded-[6px] border px-2 py-1 text-[11.5px] font-medium text-[var(--sg-brand-accent-text)] hover:bg-[var(--sg-bg-subtle)] transition-colors cursor-pointer"
                          style={{ borderColor: 'var(--sg-border-strong)' }}
                        >
                          Forense
                        </button>
                        {row.url_portal && (
                          <a
                            href={row.url_acervo_ojs ?? row.url_portal}
                            target="_blank"
                            rel="noreferrer"
                            className="p-1.5 rounded-[6px] text-[var(--sg-fg-muted)] hover:text-[var(--sg-brand-primary)] hover:bg-[var(--sg-bg-subtle)]"
                            title={`Abrir acervo OJS de ${row.titulo}`}
                            aria-label={`Abrir acervo OJS de ${row.titulo}`}
                          >
                            <ExternalLink className="w-3.5 h-3.5" />
                          </a>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}

              {filteredRows.length === 0 && (
                <tr>
                  <td colSpan={9} className="py-10 text-center text-[13px] text-[var(--sg-fg-muted)]">
                    Nenhum periódico corresponde aos filtros aplicados.
                  </td>
                </tr>
              )}
            </tbody>
            <tfoot>
              <tr
                className="border-t font-semibold text-[12.5px]"
                style={{
                  backgroundColor: 'var(--sg-bg-subtle)',
                  borderColor: 'var(--sg-border-strong)',
                }}
              >
                <td className="py-2.5 px-3.5 text-[var(--sg-fg-primary)]">
                  Total consolidado (17 periódicos do corpus)
                </td>
                <td className="py-2.5 px-3 sg-tabular text-[var(--sg-fg-muted)]">
                  {qualisA1} A1 · {qualisA2} A2
                </td>
                <td className="py-2.5 px-3 text-right sg-tabular text-[var(--sg-fg-primary)]">
                  {formatPtNumber(totals?.artigos ?? 0)}
                </td>
                <td className="py-2.5 px-3 text-right sg-tabular text-[var(--sg-fg-primary)]">
                  {formatPtNumber(totals?.autorias ?? 0)}
                </td>
                <td className="py-2.5 px-3 text-right sg-tabular text-[var(--sg-fg-primary)]">
                  {totals?.cobertura_institucional_media_pct !== null && totals?.cobertura_institucional_media_pct !== undefined
                    ? `${formatPct(totals.cobertura_institucional_media_pct)} (média)`
                    : '—'}
                </td>
                <td className="py-2.5 px-3 text-right sg-tabular text-[var(--sg-fg-muted)]">
                  {totals?.periodicos_com_doi ?? 0}/{totals?.periodicos ?? 17} com DOI
                </td>
                <td className="py-2.5 px-3 text-right sg-tabular text-[var(--sg-fg-secondary)]">
                  {totals?.cobertura_orcid_media_pct !== null && totals?.cobertura_orcid_media_pct !== undefined
                    ? `${totals.cobertura_orcid_media_pct.toFixed(1).replace('.', ',')}%`
                    : '—'}
                </td>
                <td className="py-2.5 px-3">
                  <SeverityBadge severity="erro" label={`${totalVal008} VAL-008 abertos`} />
                </td>
                <td className="py-2.5 px-3.5" />
              </tr>
            </tfoot>
          </table>
        </div>
      </section>
    </div>
  );
};
