import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Database,
  ExternalLink,
  FileArchive,
  Globe,
  History,
  Radar,
  RefreshCw,
  Search,
  ShieldCheck,
} from 'lucide-react';
import { fetchBronzeOverview, runLiveOjsAuditApi } from '../lib/api';
import type { BronzeOverviewResponse, OjsAuditResponse } from '../shared/types';
import {
  AbsentField,
  ApiErrorBanner,
  LayerTag,
  SeverityBadge,
  SkeletonPanel,
} from '../components/EpistemicPrimitives';

interface BronzeOjsScreenProps {
  initialPerId?: string;
  onOpenForensicForJournal: (sigla: string) => void;
}

type BronzeSubTab = 'ojs' | 'inventario' | 'execucoes' | 'divergencias';

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

export const BronzeOjsScreen: React.FC<BronzeOjsScreenProps> = ({
  initialPerId,
  onOpenForensicForJournal,
}) => {
  const [subTab, setSubTab] = useState<BronzeSubTab>('ojs');
  const [data, setData] = useState<BronzeOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Auditoria ao vivo OJS / OAI-PMH (padrão 10 páginas conforme decisão metodológica)
  const [selectedPerId, setSelectedPerId] = useState<string>(initialPerId || '');
  const [maxPages, setMaxPages] = useState<number>(10);
  const [checkOai, setCheckOai] = useState<boolean>(false);
  const [auditRunning, setAuditRunning] = useState<boolean>(false);
  const [auditResult, setAuditResult] = useState<OjsAuditResponse | null>(null);
  const [auditError, setAuditError] = useState<string | null>(null);

  // Busca no inventário SHA-256
  const [fileSearch, setFileSearch] = useState('');

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchBronzeOverview();
      setData(res);
      if (res.portals.length > 0 && !selectedPerId) {
        setSelectedPerId(res.portals[0].per_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao carregar Camada Bronze.');
    } finally {
      setLoading(false);
    }
  }, [selectedPerId]);

  useEffect(() => {
    if (initialPerId) {
      setSelectedPerId(initialPerId);
      setSubTab('ojs');
      setAuditResult(null);
    }
  }, [initialPerId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleRunOjsAudit = async () => {
    if (!selectedPerId || auditRunning) return;
    setAuditRunning(true);
    setAuditError(null);
    try {
      const res = await runLiveOjsAuditApi({
        per_id: selectedPerId,
        max_pages: maxPages,
        min_year: 2015,
        max_year: 2025,
        check_oai: checkOai,
      });
      setAuditResult(res);
    } catch (err) {
      setAuditError(err instanceof Error ? err.message : 'Falha na auditoria ao vivo OJS.');
    } finally {
      setAuditRunning(false);
    }
  };

  const filteredFiles = useMemo(() => {
    const q = fileSearch.trim().toLowerCase();
    const list = data?.files ?? [];
    if (!q) return list;
    return list.filter(
      (f) =>
        f.nome_arquivo.toLowerCase().includes(q) ||
        f.sha256.toLowerCase().includes(q) ||
        (f.periodico_inferido?.toLowerCase().includes(q) ?? false) ||
        f.papel_detectado.toLowerCase().includes(q)
    );
  }, [data, fileSearch]);

  const selectedPortal = useMemo(
    () => (data?.portals ?? []).find((p) => p.per_id === selectedPerId) ?? null,
    [data, selectedPerId]
  );

  if (loading && !data) {
    return <SkeletonPanel rows={8} label="Carregando inventário SHA-256 e portais OJS..." />;
  }

  if (error && !data) {
    return <ApiErrorBanner message={error} onRetry={() => void loadData()} />;
  }

  return (
    <div className="space-y-5">
      {/* Cabeçalho */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <LayerTag layer="bronze" />
            <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
              INVENTÁRIO IMUTÁVEL SHA-256 · AUDITORIA OJS / OAI-PMH · DIV-M1..M7
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            Corpus Bronze &amp; Auditoria de Acervos OJS / OAI-PMH
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5">
            Inspecione arquivos ingeridos com assinatura SHA-256, histórico do pipeline, divergências metodológicas e confronte fascículos ao vivo nos portais OJS.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadData()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12.5px] font-medium cursor-pointer hover:bg-[var(--sg-bg-hover)] disabled:opacity-50"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-default)',
            color: 'var(--sg-fg-secondary)',
          }}
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>Atualizar</span>
        </button>
      </div>

      {/* KPIs Bronze */}
      {data && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {[
            { label: 'Arquivos Bronze', val: data.total_files.toLocaleString('pt-BR'), sub: 'Planilhas, CSVs e ZIPs' },
            { label: 'Hashes SHA-256 únicos', val: data.unique_sha256.toLocaleString('pt-BR'), sub: `${data.duplicate_files} duplicatas detectadas` },
            { label: 'Linhas brutas imutáveis', val: data.total_raw_rows.toLocaleString('pt-BR'), sub: 'bronze_registro_bruto' },
            { label: 'Portais OJS cadastrados', val: `${data.portals.filter((p) => p.url_acervo_ojs).length} / ${data.portals.length}`, sub: 'Prontos para auditoria ao vivo' },
          ].map((k) => (
            <div
              key={k.label}
              className="sg-stratum-bronze rounded-[8px] border p-3.5"
              style={{
                backgroundColor: 'var(--sg-bg-surface)',
                borderColor: 'var(--sg-border-default)',
              }}
            >
              <div className="text-[11.5px] font-medium text-[var(--sg-fg-muted)]">{k.label}</div>
              <div className="sg-tabular text-[22px] font-semibold text-[var(--sg-fg-primary)] mt-0.5">
                {k.val}
              </div>
              <div className="text-[11.5px] text-[var(--sg-fg-secondary)]">{k.sub}</div>
            </div>
          ))}
        </div>
      )}

      {/* Sub-abas */}
      <div
        className="inline-flex flex-wrap items-center gap-1 rounded-[8px] border p-1"
        style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
        role="tablist"
      >
        {[
          { id: 'ojs' as const, label: 'Auditoria ao Vivo OJS / OAI-PMH', Icon: Radar },
          { id: 'inventario' as const, label: `Inventário SHA-256 (${data?.total_files ?? 0})`, Icon: FileArchive },
          { id: 'execucoes' as const, label: `Execuções (${data?.runs.length ?? 0})`, Icon: History },
          { id: 'divergencias' as const, label: `Divergências (${data?.divergences.length ?? 0})`, Icon: AlertTriangle },
        ].map(({ id, label, Icon }) => {
          const active = subTab === id;
          return (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setSubTab(id)}
              className="inline-flex items-center gap-1.5 rounded-[6px] px-3 py-1.5 text-[12.5px] font-semibold cursor-pointer"
              style={{
                backgroundColor: active ? 'var(--sg-bg-surface)' : 'transparent',
                color: active ? 'var(--sg-brand-primary)' : 'var(--sg-fg-secondary)',
              }}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{label}</span>
            </button>
          );
        })}
      </div>

      {/* ABA 1: AUDITORIA OJS AO VIVO */}
      {subTab === 'ojs' && data && (
        <section className="space-y-4">
          <div
            className="rounded-[8px] border p-4 space-y-4"
            style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
          >
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 items-end">
              <div className="lg:col-span-5">
                <label className="block text-[12px] font-semibold text-[var(--sg-fg-primary)] mb-1">
                  Periódico para confronto no portal oficial (/issue/archive)
                </label>
                <select
                  value={selectedPerId}
                  onChange={(e) => {
                    setSelectedPerId(e.target.value);
                    setAuditResult(null);
                  }}
                  className="w-full rounded-[6px] border px-3 py-2 text-[13px]"
                  style={{
                    backgroundColor: 'var(--sg-bg-canvas)',
                    borderColor: 'var(--sg-border-strong)',
                    color: 'var(--sg-fg-primary)',
                  }}
                >
                  {data.portals.map((p) => (
                    <option key={p.per_id} value={p.per_id}>
                      {p.sigla} — {p.titulo} ({p.artigos_banco} art. · {p.fasciculos_banco} fasc.)
                    </option>
                  ))}
                </select>
              </div>

              <div className="lg:col-span-3">
                <label className="block text-[12px] font-semibold text-[var(--sg-fg-primary)] mb-1">
                  Páginas de /issue/archive a varrer (1–10)
                </label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={maxPages}
                  onChange={(e) => setMaxPages(Math.max(1, Math.min(10, Number(e.target.value) || 10)))}
                  className="w-full sg-tabular rounded-[6px] border px-3 py-2 text-[13px]"
                  style={{
                    backgroundColor: 'var(--sg-bg-canvas)',
                    borderColor: 'var(--sg-border-strong)',
                    color: 'var(--sg-fg-primary)',
                  }}
                />
              </div>

              <div className="lg:col-span-4 flex flex-wrap items-center gap-2 justify-end">
                <label className="inline-flex items-center gap-1.5 text-[12px] text-[var(--sg-fg-secondary)] cursor-pointer mr-2">
                  <input
                    type="checkbox"
                    checked={checkOai}
                    onChange={(e) => setCheckOai(e.target.checked)}
                    className="accent-[#0F766E]"
                  />
                  <span>Sondar OAI-PMH</span>
                </label>

                <button
                  type="button"
                  disabled={auditRunning || !selectedPortal?.url_acervo_ojs}
                  onClick={() => void handleRunOjsAudit()}
                  className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-2 text-[12.5px] font-semibold text-white cursor-pointer disabled:opacity-45"
                  style={{ backgroundColor: 'var(--sg-brand-primary)' }}
                >
                  <Radar className={`w-3.5 h-3.5 ${auditRunning ? 'animate-spin' : ''}`} />
                  <span>{auditRunning ? 'Varrendo portal OJS...' : 'Confrontar Acervo ao Vivo'}</span>
                </button>
              </div>
            </div>

            {selectedPortal && (
              <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-[var(--sg-border-default)] text-[12px]">
                {selectedPortal.url_acervo_ojs ? (
                  <a
                    href={selectedPortal.url_acervo_ojs}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-[var(--sg-brand-accent-text)] hover:underline"
                  >
                    <Globe className="w-3.5 h-3.5" />
                    <span>Abrir /issue/archive ({selectedPortal.sigla})</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                ) : (
                  <AbsentField />
                )}
                {selectedPortal.url_oai_identify && (
                  <a
                    href={selectedPortal.url_oai_identify}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-[var(--sg-fg-secondary)] hover:underline"
                  >
                    <span>OAI-PMH Identify</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                )}
                <button
                  type="button"
                  onClick={() => onOpenForensicForJournal(selectedPortal.sigla)}
                  className="ml-auto text-[12px] font-semibold text-[var(--sg-brand-primary)] hover:underline cursor-pointer"
                >
                  Inspecionar artigos de {selectedPortal.sigla} na Tela 3 →
                </button>
              </div>
            )}
          </div>

          {auditError && <ApiErrorBanner message={auditError} onRetry={() => void handleRunOjsAudit()} />}

          {auditResult && (
            <div
              className="rounded-[8px] border p-4 space-y-4"
              style={{
                backgroundColor: 'var(--sg-bg-surface)',
                borderColor: 'var(--sg-status-ai-border)',
                borderStyle: 'dashed',
              }}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--sg-status-ai-fg)]">
                    Auditoria Externa Somente Leitura (read_only: true) · {auditResult.sigla}
                  </div>
                  <div className="text-[14px] font-semibold text-[var(--sg-fg-primary)]">
                    {auditResult.pages_fetched} página(s) varrida(s) · {auditResult.portal_issues_total} fascículos detectados no portal
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <SeverityBadge
                    severity="info"
                    label={`Em ambos: ${auditResult.comparison.counts.presente_em_ambos}`}
                  />
                  <SeverityBadge
                    severity={auditResult.comparison.counts.somente_no_portal > 0 ? 'alerta' : 'info'}
                    label={`Somente no portal: ${auditResult.comparison.counts.somente_no_portal}`}
                  />
                  <SeverityBadge
                    severity="info"
                    label={`Somente no banco: ${auditResult.comparison.counts.somente_no_banco}`}
                  />
                </div>
              </div>

              {auditResult.errors.length > 0 && (
                <div
                  className="rounded-[6px] border p-2.5 text-[12px]"
                  style={{
                    backgroundColor: 'var(--sg-status-warn-bg)',
                    borderColor: 'var(--sg-status-warn-border)',
                    color: 'var(--sg-status-warn-fg)',
                  }}
                >
                  Avisos de coleta: {auditResult.errors.join(' | ')}
                </div>
              )}

              <div className="overflow-x-auto rounded-[6px] border border-[var(--sg-border-default)]">
                <table className="w-full text-left text-[12px] border-collapse">
                  <thead>
                    <tr
                      className="border-b text-[11px] uppercase tracking-wider text-[var(--sg-fg-muted)]"
                      style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
                    >
                      <th className="py-2 px-3">Status</th>
                      <th className="py-2 px-2.5">Ano</th>
                      <th className="py-2 px-2.5">Rótulo no Portal OJS</th>
                      <th className="py-2 px-2.5">Rótulo no Banco</th>
                      <th className="py-2 px-2.5 text-right">Artigos</th>
                      <th className="py-2 px-3">Link</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--sg-border-default)]">
                    {auditResult.comparison.rows.slice(0, 60).map((r, i) => (
                      <tr key={`${r.url_edicao ?? r.rotulo_banco ?? i}`}>
                        <td className="py-2 px-3">
                          <SeverityBadge
                            severity={r.status_confronto === 'somente_no_portal' ? 'alerta' : 'info'}
                            label={r.status_confronto.replace(/_/g, ' ')}
                          />
                        </td>
                        <td className="py-2 px-2.5 sg-tabular">{r.ano ?? <AbsentField compact />}</td>
                        <td className="py-2 px-2.5">{r.rotulo_portal ?? <AbsentField compact />}</td>
                        <td className="py-2 px-2.5">{r.rotulo_banco ?? <AbsentField compact />}</td>
                        <td className="py-2 px-2.5 text-right sg-tabular">{r.n_artigos_banco}</td>
                        <td className="py-2 px-3">
                          {r.url_edicao ? (
                            <a
                              href={r.url_edicao}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-[var(--sg-brand-accent-text)] hover:underline"
                            >
                              <span>Edição</span>
                              <ExternalLink className="w-3 h-3" />
                            </a>
                          ) : (
                            <AbsentField compact />
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Tabela rápida dos 17 portais */}
          <div
            className="rounded-[8px] border overflow-hidden"
            style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
          >
            <div className="px-4 py-2.5 border-b border-[var(--sg-border-default)] text-[13px] font-semibold">
              Diretório Canônico dos 17 Portais OJS / OAI-PMH
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[12.5px] border-collapse">
                <thead>
                  <tr
                    className="border-b text-[11px] uppercase tracking-wider text-[var(--sg-fg-muted)]"
                    style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
                  >
                    <th className="py-2 px-3">Sigla</th>
                    <th className="py-2 px-2.5">Periódico</th>
                    <th className="py-2 px-2.5 text-right">Fascículos</th>
                    <th className="py-2 px-2.5 text-right">Artigos</th>
                    <th className="py-2 px-3">Acervo OJS</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--sg-border-default)]">
                  {data.portals.map((p) => (
                    <tr key={p.per_id} className="hover:bg-[var(--sg-bg-hover)]">
                      <td className="py-2 px-3 sg-tabular font-semibold text-[var(--sg-brand-primary)]">{p.sigla}</td>
                      <td className="py-2 px-2.5">{p.titulo}</td>
                      <td className="py-2 px-2.5 text-right sg-tabular">{p.fasciculos_banco}</td>
                      <td className="py-2 px-2.5 text-right sg-tabular">{p.artigos_banco.toLocaleString('pt-BR')}</td>
                      <td className="py-2 px-3">
                        {p.url_acervo_ojs ? (
                          <a
                            href={p.url_acervo_ojs}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-[12px] text-[var(--sg-brand-accent-text)] hover:underline"
                          >
                            <span>/issue/archive</span>
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        ) : (
                          <AbsentField compact />
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </section>
      )}

      {/* ABA 2: INVENTÁRIO SHA-256 */}
      {subTab === 'inventario' && data && (
        <section
          className="rounded-[8px] border overflow-hidden"
          style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
        >
          <div className="p-3.5 border-b border-[var(--sg-border-default)] flex flex-wrap items-center justify-between gap-2">
            <div className="relative w-80">
              <Search className="w-3.5 h-3.5 text-[var(--sg-fg-muted)] absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="search"
                value={fileSearch}
                onChange={(e) => setFileSearch(e.target.value)}
                placeholder="Filtrar por arquivo, SHA-256 ou periódico..."
                className="w-full rounded-[6px] border pl-8 pr-2.5 py-1.5 text-[12.5px]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-strong)',
                  color: 'var(--sg-fg-primary)',
                }}
              />
            </div>
            <span className="sg-tabular text-[12px] text-[var(--sg-fg-muted)]">
              {filteredFiles.length} arquivo(s) exibido(s)
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12px] border-collapse">
              <thead>
                <tr
                  className="border-b text-[11px] uppercase tracking-wider text-[var(--sg-fg-muted)]"
                  style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
                >
                  <th className="py-2 px-3">Arquivo</th>
                  <th className="py-2 px-2.5">Periódico</th>
                  <th className="py-2 px-2.5">Papel</th>
                  <th className="py-2 px-2.5 text-right">Tamanho</th>
                  <th className="py-2 px-3">SHA-256</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--sg-border-default)]">
                {filteredFiles.map((f) => (
                  <tr key={f.arquivo_id} className="hover:bg-[var(--sg-bg-hover)]">
                    <td className="py-2 px-3">
                      <div className="font-medium text-[var(--sg-fg-primary)]">{f.nome_arquivo}</div>
                      {f.eh_duplicata_conteudo && (
                        <span className="text-[11px] text-[var(--sg-status-warn-fg)]">Duplicata de conteúdo (idempotente)</span>
                      )}
                    </td>
                    <td className="py-2 px-2.5 sg-tabular">
                      {f.periodico_inferido ? f.periodico_inferido.toUpperCase() : <AbsentField compact />}
                    </td>
                    <td className="py-2 px-2.5 sg-tabular text-[var(--sg-fg-secondary)]">{f.papel_detectado}</td>
                    <td className="py-2 px-2.5 text-right sg-tabular">{formatBytes(f.tamanho_bytes)}</td>
                    <td className="py-2 px-3 sg-tabular text-[11px] text-[var(--sg-fg-muted)]" title={f.sha256}>
                      {f.sha256.slice(0, 16)}…
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* ABA 3: EXECUÇÕES DO PIPELINE */}
      {subTab === 'execucoes' && data && (
        <section
          className="rounded-[8px] border overflow-hidden"
          style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12.5px] border-collapse">
              <thead>
                <tr
                  className="border-b text-[11px] uppercase tracking-wider text-[var(--sg-fg-muted)]"
                  style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
                >
                  <th className="py-2 px-3">Run ID</th>
                  <th className="py-2 px-2.5">Estágio</th>
                  <th className="py-2 px-2.5">Status</th>
                  <th className="py-2 px-2.5">Hash Config</th>
                  <th className="py-2 px-2.5">Início (UTC)</th>
                  <th className="py-2 px-3">Notas</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--sg-border-default)]">
                {data.runs.map((r) => (
                  <tr key={r.run_id}>
                    <td className="py-2 px-3 sg-tabular font-semibold">{r.run_id}</td>
                    <td className="py-2 px-2.5 sg-tabular">{r.stage}</td>
                    <td className="py-2 px-2.5">
                      <SeverityBadge
                        severity={r.status === 'failed' ? 'erro' : r.status === 'completed' ? 'info' : 'alerta'}
                        label={r.status}
                      />
                    </td>
                    <td className="py-2 px-2.5 sg-tabular">{r.config_hash}</td>
                    <td className="py-2 px-2.5 sg-tabular text-[var(--sg-fg-muted)]">{r.started_at.slice(0, 19)}Z</td>
                    <td className="py-2 px-3 text-[var(--sg-fg-secondary)]">{r.notes ?? <AbsentField compact />}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* ABA 4: DIVERGÊNCIAS METODOLÓGICAS */}
      {subTab === 'divergencias' && data && (
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-3">
          {data.divergences.map((d) => (
            <article
              key={d.div_id}
              className="rounded-[8px] border p-4 space-y-2"
              style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="sg-tabular text-[12.5px] font-semibold text-[var(--sg-brand-primary)]">
                  {d.codigo}
                </span>
                <SeverityBadge
                  severity={d.status === 'aberta' ? 'alerta' : 'info'}
                  label={d.status.replace(/_/g, ' ')}
                />
              </div>
              <h3 className="text-[14px] font-semibold text-[var(--sg-fg-primary)]">{d.titulo}</h3>
              <p className="text-[12.5px] text-[var(--sg-fg-secondary)] leading-relaxed">{d.descricao}</p>
              {d.decisao_pesquisador && (
                <div
                  className="rounded-[6px] border p-2.5 text-[12px] flex items-start gap-2"
                  style={{
                    backgroundColor: 'var(--sg-status-ok-bg)',
                    borderColor: 'var(--sg-status-ok-border)',
                    color: 'var(--sg-status-ok-fg)',
                  }}
                >
                  <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
                  <div>
                    <strong>Decisão ({d.decidido_por ?? 'equipe'}):</strong> {d.decisao_pesquisador}
                  </div>
                </div>
              )}
            </article>
          ))}
        </section>
      )}
    </div>
  );
};
