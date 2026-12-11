import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  FlaskConical,
  Play,
  RefreshCw,
  Scale,
  SlidersHorizontal,
} from 'lucide-react';
import {
  fetchGoldConfig,
  fetchGoldSensitivity,
  runGoldBuildApi,
  runNullModelApi,
} from '../lib/api';
import type {
  GoldConfigResponse,
  GoldRunResponse,
  NullModelResponse,
  SensitivityAnalysisResponse,
} from '../shared/types';
import {
  ApiErrorBanner,
  ConfirmDecisionModal,
  LayerTag,
  SeverityBadge,
  SkeletonPanel,
} from '../components/EpistemicPrimitives';

interface PeriodizationNullScreenProps {
  reviewerName: string;
  onGoldUpdated: (message: string) => void;
  onNavigateNetworks: () => void;
}

const SCENARIO_LABELS: Record<string, string> = {
  corpus_atual_completo: 'Corpus Completo (17 periódicos · todos autores)',
  corpus_atual_apenas_orcid: 'Corpus Completo (apenas ORCID confirmado)',
  subconjunto_estrito_6_enunciado: 'Subconjunto Estrito Qualis (6 títulos · todos)',
  subconjunto_estrito_6_apenas_orcid: 'Subconjunto Estrito Qualis (6 títulos · ORCID)',
};

export const PeriodizationNullScreen: React.FC<PeriodizationNullScreenProps> = ({
  reviewerName,
  onGoldUpdated,
  onNavigateNetworks,
}) => {
  const [config, setConfig] = useState<GoldConfigResponse | null>(null);
  const [selectedScheme, setSelectedScheme] = useState<string>('bienal_2016_2025');
  const [onlyOrcid, setOnlyOrcid] = useState<boolean>(false);
  const [onlyStrict6, setOnlyStrict6] = useState<boolean>(false);

  const [sensitivity, setSensitivity] = useState<SensitivityAnalysisResponse | null>(null);
  const [sensLoading, setSensLoading] = useState<boolean>(false);

  const [nPermutations, setNPermutations] = useState<number>(200);
  const [nullSeed, setNullSeed] = useState<number>(42);
  const [nullResult, setNullResult] = useState<NullModelResponse | null>(null);
  const [nullRunning, setNullRunning] = useState<boolean>(false);

  const [lastRun, setLastRun] = useState<GoldRunResponse | null>(null);
  const [confirmRunOpen, setConfirmRunOpen] = useState<boolean>(false);
  const [runningGold, setRunningGold] = useState<boolean>(false);

  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadConfig = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const cfg = await fetchGoldConfig();
      setConfig(cfg);
      setSelectedScheme(cfg.default_scheme || 'bienal_2016_2025');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao carregar esquemas de periodização.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadConfig();
  }, [loadConfig]);

  const loadSensitivity = useCallback(async (schemeId: string) => {
    setSensLoading(true);
    try {
      const res = await fetchGoldSensitivity(schemeId);
      setSensitivity(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha na análise de sensibilidade.');
    } finally {
      setSensLoading(false);
    }
  }, []);

  useEffect(() => {
    if (selectedScheme) {
      void loadSensitivity(selectedScheme);
    }
  }, [selectedScheme, loadSensitivity]);

  const handleConfirmGoldRun = async (_justificativa: string) => {
    setRunningGold(true);
    setError(null);
    try {
      const res = await runGoldBuildApi({
        esquema_id: selectedScheme,
        only_orcid_confirmed: onlyOrcid,
        only_strict_6: onlyStrict6,
      });
      setLastRun(res);
      setConfirmRunOpen(false);
      onGoldUpdated(
        `Camada Gold recalculada (${res.esquema_id}, ${res.run_id}): ${res.total_movements} movimentações, ${res.jaccard_active_journals} periódicos Jaccard.`
      );
      await loadSensitivity(selectedScheme);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao executar Camada Gold.');
    } finally {
      setRunningGold(false);
    }
  };

  const handleRunNullModel = async () => {
    setNullRunning(true);
    setError(null);
    try {
      const res = await runNullModelApi({
        esquema_id: selectedScheme,
        n_permutations: nPermutations,
        seed: nullSeed,
        only_orcid_confirmed: onlyOrcid,
      });
      setNullResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao simular modelo nulo.');
    } finally {
      setNullRunning(false);
    }
  };

  const activeSchemeObj = config?.schemes.find((s) => s.esquema_id === selectedScheme) ?? null;

  if (loading && !config) {
    return <SkeletonPanel rows={8} label="Carregando esquemas de periodização e parâmetros Gold..." />;
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <LayerTag layer="gold" />
            <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
              PERIODIZAÇÃO CONFIGURÁVEL · SENSIBILIDADE DIV-M7 · MODELO NULO PCG64
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            Periodização, Recortes de Sensibilidade &amp; Modelo Nulo
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5">
            Compare cenários 17 vs 6 periódicos e ORCID-only, recalcule a Camada Gold sob confirmação explícita e teste a significância dos fluxos contra permutações com marginais fixadas.
          </p>
        </div>

        <button
          type="button"
          onClick={onNavigateNetworks}
          className="rounded-[6px] border px-3 py-1.5 text-[12.5px] font-semibold cursor-pointer hover:bg-[var(--sg-bg-hover)]"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-strong)',
            color: 'var(--sg-brand-primary)',
          }}
        >
          Ver Redes &amp; Jaccard (Tela 8) →
        </button>
      </div>

      {error && <ApiErrorBanner message={error} onRetry={() => void loadConfig()} />}

      {/* Seletor de Esquema + Execução Gold */}
      {config && (
        <section
          className="sg-stratum-gold rounded-[8px] border p-4 space-y-4"
          style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <SlidersHorizontal className="w-4 h-4 text-[var(--sg-brand-primary)]" />
              <h2 className="text-[14.5px] font-semibold">Esquemas Temporais Disponíveis</h2>
              <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
                HASH: {config.config_hash}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <label className="inline-flex items-center gap-1.5 text-[12px] cursor-pointer">
                <input
                  type="checkbox"
                  checked={onlyStrict6}
                  onChange={(e) => setOnlyStrict6(e.target.checked)}
                  className="accent-[#0F766E]"
                />
                <span>Apenas 6 estritos Qualis</span>
              </label>
              <label className="inline-flex items-center gap-1.5 text-[12px] cursor-pointer">
                <input
                  type="checkbox"
                  checked={onlyOrcid}
                  onChange={(e) => setOnlyOrcid(e.target.checked)}
                  className="accent-[#0F766E]"
                />
                <span>Apenas ORCID confirmado</span>
              </label>
              <button
                type="button"
                disabled={runningGold}
                onClick={() => setConfirmRunOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-2 text-[12.5px] font-semibold text-white cursor-pointer disabled:opacity-45"
                style={{ backgroundColor: 'var(--sg-brand-primary)' }}
              >
                <Play className="w-3.5 h-3.5" />
                <span>Recalcular Camada Gold</span>
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {config.schemes.map((sc) => {
              const selected = sc.esquema_id === selectedScheme;
              return (
                <button
                  key={sc.esquema_id}
                  type="button"
                  onClick={() => setSelectedScheme(sc.esquema_id)}
                  className="text-left rounded-[8px] border p-3.5 transition-colors cursor-pointer"
                  style={{
                    backgroundColor: selected ? 'var(--sg-bg-selected)' : 'var(--sg-bg-canvas)',
                    borderColor: selected ? 'var(--sg-brand-primary)' : 'var(--sg-border-default)',
                  }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="sg-tabular text-[12px] font-semibold text-[var(--sg-brand-primary)]">
                      {sc.esquema_id}
                    </span>
                    {sc.eh_padrao && <SeverityBadge severity="info" label="Padrão" />}
                  </div>
                  <div className="text-[13.5px] font-semibold text-[var(--sg-fg-primary)] mt-1">{sc.nome}</div>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {sc.periods.map((p) => (
                      <span
                        key={p.code}
                        className="sg-tabular text-[10.5px] px-1.5 py-0.5 rounded border border-[var(--sg-border-default)] bg-[var(--sg-bg-surface)]"
                      >
                        {p.code}: {p.start_year}–{p.end_year}
                      </span>
                    ))}
                  </div>
                </button>
              );
            })}
          </div>

          {lastRun && (
            <div
              className="rounded-[6px] border p-3 text-[12.5px]"
              style={{
                backgroundColor: 'var(--sg-status-ok-bg)',
                borderColor: 'var(--sg-status-ok-border)',
                color: 'var(--sg-status-ok-fg)',
              }}
            >
              Última execução Gold (<strong>{lastRun.run_id}</strong>): {lastRun.presence_rows} presenças ·{' '}
              <strong>{lastRun.total_movements}</strong> movimentações direcionadas · {lastRun.jaccard_active_journals} periódicos ativos no Jaccard.
            </div>
          )}
        </section>
      )}

      {/* Matriz de Análise de Sensibilidade */}
      <section
        className="rounded-[8px] border overflow-hidden"
        style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
      >
        <div className="px-4 py-3 border-b border-[var(--sg-border-default)] flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Scale className="w-4 h-4 text-[var(--sg-brand-accent-text)]" />
            <h2 className="text-[14px] font-semibold">
              Análise de Sensibilidade (DIV-M7) — <span className="sg-tabular">{selectedScheme}</span>
            </h2>
          </div>
          <button
            type="button"
            onClick={() => void loadSensitivity(selectedScheme)}
            disabled={sensLoading}
            className="inline-flex items-center gap-1 text-[12px] text-[var(--sg-fg-secondary)] hover:underline cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${sensLoading ? 'animate-spin' : ''}`} />
            <span>Recalcular</span>
          </button>
        </div>

        {sensLoading && !sensitivity ? (
          <div className="p-4">
            <SkeletonPanel rows={4} label="Calculando os 4 cenários de sensibilidade..." />
          </div>
        ) : (
          sensitivity && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[12.5px] border-collapse">
                <thead>
                  <tr
                    className="border-b text-[11px] uppercase tracking-wider text-[var(--sg-fg-muted)]"
                    style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
                  >
                    <th className="py-2 px-3">Cenário</th>
                    <th className="py-2 px-2.5 text-right">Periódicos</th>
                    <th className="py-2 px-2.5 text-right">Artigos</th>
                    <th className="py-2 px-2.5 text-right">Autores</th>
                    <th className="py-2 px-2.5 text-right">Movimentações</th>
                    <th className="py-2 px-3 text-right">Jaccard Médio</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--sg-border-default)]">
                  {Object.entries(sensitivity.cenarios).map(([key, sc]) => (
                    <tr key={key} className="hover:bg-[var(--sg-bg-hover)]">
                      <td className="py-2.5 px-3 font-medium">{SCENARIO_LABELS[key] ?? key}</td>
                      <td className="py-2.5 px-2.5 text-right sg-tabular">{sc.periodicos_ativos}</td>
                      <td className="py-2.5 px-2.5 text-right sg-tabular">{sc.artigos_distintos.toLocaleString('pt-BR')}</td>
                      <td className="py-2.5 px-2.5 text-right sg-tabular">{sc.autores_distintos.toLocaleString('pt-BR')}</td>
                      <td className="py-2.5 px-2.5 text-right sg-tabular font-semibold text-[var(--sg-brand-primary)]">
                        {sc.total_movimentacoes.toLocaleString('pt-BR')}
                      </td>
                      <td className="py-2.5 px-3 text-right sg-tabular">{sc.jaccard_medio_pares_ativos.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}
      </section>

      {/* Simulador de Modelo Nulo por Permutação */}
      <section
        className="rounded-[8px] border p-4 space-y-4"
        style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <FlaskConical className="w-4 h-4 text-[var(--sg-brand-accent-text)]" />
            <div>
              <h2 className="text-[14px] font-semibold">Modelo Nulo por Permutação (Marginais Fixadas · Phipson &amp; Smyth)</h2>
              <p className="text-[12px] text-[var(--sg-fg-secondary)]">
                Testa se a circulação interperiódicos observada difere do acaso condicionada ao volume editorial e à produtividade autoral.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label className="text-[12px] text-[var(--sg-fg-secondary)]">
              Permutações:
              <input
                type="number"
                min={20}
                max={1000}
                step={20}
                value={nPermutations}
                onChange={(e) => setNPermutations(Math.max(20, Math.min(1000, Number(e.target.value) || 200)))}
                className="ml-1.5 w-20 sg-tabular rounded border px-2 py-1 text-[12.5px]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-strong)',
                  color: 'var(--sg-fg-primary)',
                }}
              />
            </label>
            <label className="text-[12px] text-[var(--sg-fg-secondary)]">
              Seed:
              <input
                type="number"
                value={nullSeed}
                onChange={(e) => setNullSeed(Number(e.target.value) || 42)}
                className="ml-1.5 w-16 sg-tabular rounded border px-2 py-1 text-[12.5px]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-strong)',
                  color: 'var(--sg-fg-primary)',
                }}
              />
            </label>
            <button
              type="button"
              disabled={nullRunning}
              onClick={() => void handleRunNullModel()}
              className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-1.5 text-[12.5px] font-semibold text-white cursor-pointer disabled:opacity-45"
              style={{ backgroundColor: '#0F766E' }}
            >
              <Activity className={`w-3.5 h-3.5 ${nullRunning ? 'animate-spin' : ''}`} />
              <span>{nullRunning ? 'Simulando...' : 'Executar Modelo Nulo'}</span>
            </button>
          </div>
        </div>

        {nullResult && (
          <div className="space-y-4">
            {/* Resultados por transição */}
            <div className="overflow-x-auto rounded-[6px] border border-[var(--sg-border-default)]">
              <table className="w-full text-left text-[12px] border-collapse">
                <thead>
                  <tr
                    className="border-b text-[11px] uppercase tracking-wider text-[var(--sg-fg-muted)]"
                    style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
                  >
                    <th className="py-2 px-3">Transição</th>
                    <th className="py-2 px-2.5 text-right">Observado</th>
                    <th className="py-2 px-2.5 text-right">Média Nula</th>
                    <th className="py-2 px-2.5 text-right">DP Nulo</th>
                    <th className="py-2 px-2.5 text-right">Razão O/E</th>
                    <th className="py-2 px-2.5 text-right">z-score</th>
                    <th className="py-2 px-3 text-right">p-empírico (bilat.)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--sg-border-default)]">
                  {nullResult.por_transicao.map((tr) => (
                    <tr key={tr.transicao}>
                      <td className="py-1.5 px-3 sg-tabular font-semibold">{tr.transicao.replace('_', ' → ')}</td>
                      <td className="py-1.5 px-2.5 text-right sg-tabular">{tr.observado.toLocaleString('pt-BR')}</td>
                      <td className="py-1.5 px-2.5 text-right sg-tabular">{tr.media_nula.toFixed(2)}</td>
                      <td className="py-1.5 px-2.5 text-right sg-tabular">{tr.dp_nulo.toFixed(2)}</td>
                      <td className="py-1.5 px-2.5 text-right sg-tabular font-semibold text-[var(--sg-brand-primary)]">
                        {tr.razao_obs_nulo !== null ? tr.razao_obs_nulo.toFixed(3) : '—'}
                      </td>
                      <td className="py-1.5 px-2.5 text-right sg-tabular">
                        {tr.z_score !== null ? tr.z_score.toFixed(2) : '—'}
                      </td>
                      <td className="py-1.5 px-3 text-right sg-tabular">{tr.p_valor_empirico_bilateral.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Top 15 fluxos direcionados */}
            {nullResult.top_15_fluxos_direcionados.length > 0 && (
              <div className="overflow-x-auto rounded-[6px] border border-[var(--sg-border-default)]">
                <table className="w-full text-left text-[12px] border-collapse">
                  <thead>
                    <tr
                      className="border-b text-[11px] uppercase tracking-wider text-[var(--sg-fg-muted)]"
                      style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
                    >
                      <th className="py-2 px-3">Top 15 Fluxos Direcionados (Agregado)</th>
                      <th className="py-2 px-2.5 text-right">Obs.</th>
                      <th className="py-2 px-2.5 text-right">Média Nula</th>
                      <th className="py-2 px-2.5 text-right">O/E</th>
                      <th className="py-2 px-2.5 text-right">z-score</th>
                      <th className="py-2 px-3 text-right">p-excesso</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--sg-border-default)]">
                    {nullResult.top_15_fluxos_direcionados.map((f) => (
                      <tr key={`${f.origem}-${f.destino}`}>
                        <td className="py-1.5 px-3 sg-tabular font-semibold">
                          {f.origem.toUpperCase()} → {f.destino.toUpperCase()}
                        </td>
                        <td className="py-1.5 px-2.5 text-right sg-tabular">{f.observado_agregado}</td>
                        <td className="py-1.5 px-2.5 text-right sg-tabular">{f.media_nula.toFixed(2)}</td>
                        <td className="py-1.5 px-2.5 text-right sg-tabular font-semibold text-[var(--sg-brand-accent-text)]">
                          {f.razao_obs_nulo !== null ? f.razao_obs_nulo.toFixed(2) : '—'}
                        </td>
                        <td className="py-1.5 px-2.5 text-right sg-tabular">
                          {f.z_score !== null ? f.z_score.toFixed(2) : '—'}
                        </td>
                        <td className="py-1.5 px-3 text-right sg-tabular">{f.p_valor_excesso_unilateral.toFixed(4)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {nullResult.premissas_estatisticas.length > 0 && (
              <ul className="text-[11.5px] text-[var(--sg-fg-muted)] list-disc pl-5 space-y-1">
                {nullResult.premissas_estatisticas.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>

      <ConfirmDecisionModal
        open={confirmRunOpen}
        title={`Recalcular Camada Gold · ${activeSchemeObj?.nome ?? selectedScheme}`}
        actionLabel={runningGold ? 'Recalculando Gold...' : 'Confirmar Recálculo Gold'}
        reviewerName={reviewerName}
        impactMetrics={[
          { label: 'Esquema', value: selectedScheme },
          { label: 'Recorte', value: onlyStrict6 ? '6 estritos' : '17 periódicos' },
          { label: 'ORCID-only', value: onlyOrcid ? 'Sim' : 'Não' },
        ]}
        diffBefore={[`Tabelas Gold anteriores de ${selectedScheme}`]}
        diffAfter={`Reconstruir gold_presenca, gold_movimentacao e gold_jaccard para ${selectedScheme}`}
        defaultJustification={`Recálculo controlado da Camada Gold sob o esquema ${selectedScheme} após curadoria Silver.`}
        onCancel={() => {
          if (!runningGold) setConfirmRunOpen(false);
        }}
        onConfirm={(j) => void handleConfirmGoldRun(j)}
      />
    </div>
  );
};
