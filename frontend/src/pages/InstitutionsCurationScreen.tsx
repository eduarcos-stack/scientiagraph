import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Globe,
  RefreshCw,
  Search,
} from 'lucide-react';
import {
  applyInstitutionRorApi,
  fetchInstitutionsOverview,
  lookupInstitutionRorApi,
} from '../lib/api';
import type {
  InstitutionRowItem,
  InstitutionsOverviewResponse,
  RorCandidate,
  RorLookupResponse,
} from '../shared/types';
import {
  AbsentField,
  AiSuggestionBox,
  ApiErrorBanner,
  ConfirmDecisionModal,
  LayerTag,
  SeverityBadge,
  SkeletonPanel,
} from '../components/EpistemicPrimitives';

interface InstitutionsCurationScreenProps {
  reviewerName: string;
  onDecisionRecorded: (message: string) => void;
  onNavigateBatchStudio: () => void;
}

type InstSubTab = 'autoridades' | 'endogenia';

export const InstitutionsCurationScreen: React.FC<InstitutionsCurationScreenProps> = ({
  reviewerName,
  onDecisionRecorded,
  onNavigateBatchStudio,
}) => {
  const [subTab, setSubTab] = useState<InstSubTab>('autoridades');
  const [data, setData] = useState<InstitutionsOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [onlyWithoutRor, setOnlyWithoutRor] = useState(false);

  // Consulta ROR API v2 (read-only) por instituição
  const [rorLookup, setRorLookup] = useState<RorLookupResponse | null>(null);
  const [rorTargetInst, setRorTargetInst] = useState<InstitutionRowItem | null>(null);
  const [rorLoadingId, setRorLoadingId] = useState<string | null>(null);

  // Modal de confirmação de aplicação do vínculo ROR
  const [applyTarget, setApplyTarget] = useState<{
    inst: InstitutionRowItem;
    cand: RorCandidate;
  } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedSearch(search), 250);
    return () => window.clearTimeout(t);
  }, [search]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchInstitutionsOverview({
        page,
        pageSize: 15,
        search: debouncedSearch,
        onlyWithoutRor,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao carregar instituições.');
    } finally {
      setLoading(false);
    }
  }, [page, debouncedSearch, onlyWithoutRor]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleRorLookup = async (inst: InstitutionRowItem) => {
    setRorLoadingId(inst.ins_id);
    setRorTargetInst(inst);
    try {
      const res = await lookupInstitutionRorApi(inst.ins_id);
      setRorLookup(res);
    } catch (err) {
      setRorLookup({
        ins_id: inst.ins_id,
        query: inst.nome_canonico,
        provedor: 'ror_v2',
        cache_hit: false,
        url: 'https://api.ror.org/v2/organizations',
        melhor_sugestao: null,
        candidatos: [],
        erro: err instanceof Error ? err.message : 'Erro ao consultar ROR API v2.',
        read_only: true,
      });
    } finally {
      setRorLoadingId(null);
    }
  };

  const handleConfirmRorApply = async (justificativa: string) => {
    if (!applyTarget || submitting) return;
    setSubmitting(true);
    try {
      const res = await applyInstitutionRorApi(applyTarget.inst.ins_id, {
        ror_id: applyTarget.cand.ror_id,
        nome_canonico: applyTarget.cand.nome_oficial,
        sigla: applyTarget.cand.sigla,
        pais: applyTarget.cand.pais,
        reviewer: reviewerName,
        justification: justificativa,
      });
      onDecisionRecorded(`${res.dec_id} — ${res.message}`);
      setApplyTarget(null);
      setRorLookup(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao aplicar vínculo ROR.');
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
              AUTORIDADES INSTITUCIONAIS · ROR API v2 · ENDOGENIA EDITORIAL
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            Curadoria de Instituições, Vínculo ROR &amp; Endogenia
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5">
            Enriqueça instituições com identificadores ROR sob adjudicação humana e monitore endogenia editorial com ressalva obrigatória quando cobertura institucional &lt; 50%.
          </p>
        </div>

        <button
          type="button"
          onClick={onNavigateBatchStudio}
          className="rounded-[6px] border px-3 py-1.5 text-[12.5px] font-medium cursor-pointer hover:bg-[var(--sg-bg-hover)]"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-strong)',
            color: 'var(--sg-brand-primary)',
          }}
        >
          Fundir clusters em lote (Tela 11)
        </button>
      </div>

      {/* KPIs */}
      {data && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {[
            { label: 'Instituições ativas (Silver)', val: data.total_active.toLocaleString('pt-BR') },
            { label: 'Com identificador ROR', val: data.with_ror.toLocaleString('pt-BR') },
            { label: 'Sem ROR (elegíveis para consulta)', val: data.without_ror.toLocaleString('pt-BR') },
          ].map((k) => (
            <div
              key={k.label}
              className="sg-stratum-silver rounded-[8px] border p-3.5"
              style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
            >
              <div className="text-[11.5px] text-[var(--sg-fg-muted)]">{k.label}</div>
              <div className="sg-tabular text-[22px] font-semibold text-[var(--sg-fg-primary)] mt-0.5">{k.val}</div>
            </div>
          ))}
        </div>
      )}

      {/* Sub-abas */}
      <div
        className="inline-flex items-center gap-1 rounded-[8px] border p-1"
        style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
        role="tablist"
      >
        <button
          type="button"
          role="tab"
          aria-selected={subTab === 'autoridades'}
          onClick={() => setSubTab('autoridades')}
          className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-1.5 text-[12.5px] font-semibold cursor-pointer"
          style={{
            backgroundColor: subTab === 'autoridades' ? 'var(--sg-bg-surface)' : 'transparent',
            color: subTab === 'autoridades' ? 'var(--sg-brand-primary)' : 'var(--sg-fg-secondary)',
          }}
        >
          <Building2 className="w-3.5 h-3.5" />
          <span>Tabela de Autoridades &amp; ROR</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={subTab === 'endogenia'}
          onClick={() => setSubTab('endogenia')}
          className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-1.5 text-[12.5px] font-semibold cursor-pointer"
          style={{
            backgroundColor: subTab === 'endogenia' ? 'var(--sg-bg-surface)' : 'transparent',
            color: subTab === 'endogenia' ? 'var(--sg-brand-primary)' : 'var(--sg-fg-secondary)',
          }}
        >
          <AlertTriangle className="w-3.5 h-3.5" />
          <span>Endogenia &amp; Cobertura Institucional (17 periódicos)</span>
        </button>
      </div>

      {error && <ApiErrorBanner message={error} onRetry={() => void loadData()} />}

      {loading && !data ? (
        <SkeletonPanel rows={8} label="Carregando autoridades institucionais e endogenia..." />
      ) : subTab === 'autoridades' && data ? (
        <section className="space-y-4">
          {/* Painel de sugestão ROR (somente leitura) quando acionado */}
          {rorLookup && rorTargetInst && (
            <AiSuggestionBox
              sourceLabel="ROR API v2 — Sugestão Consultiva (Read-Only)"
              modelName={rorLookup.cache_hit ? 'cache-sha256' : 'ror-v2-live'}
            >
              <div className="space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="text-[13px] font-semibold">
                    Consulta ROR para: {rorTargetInst.nome_canonico} ({rorTargetInst.ins_id})
                  </div>
                  <button
                    type="button"
                    onClick={() => setRorLookup(null)}
                    className="text-[11.5px] underline cursor-pointer"
                  >
                    Fechar painel
                  </button>
                </div>

                {rorLookup.erro ? (
                  <div className="text-[12.5px]">Erro na consulta ROR: {rorLookup.erro}</div>
                ) : rorLookup.candidatos.length === 0 ? (
                  <div className="text-[12.5px]">Nenhum candidato ROR retornado para esta grafia.</div>
                ) : (
                  <div className="space-y-2">
                    {rorLookup.candidatos.map((cand) => (
                      <div
                        key={cand.ror_id}
                        className="rounded-[6px] border border-dashed p-2.5 flex flex-wrap items-center justify-between gap-2"
                        style={{ borderColor: 'var(--sg-status-ai-border)' }}
                      >
                        <div>
                          <div className="font-semibold text-[13px]">
                            {cand.nome_oficial} {cand.sigla ? `(${cand.sigla})` : ''}
                          </div>
                          <div className="sg-tabular text-[11.5px] opacity-85">
                            {cand.ror_id} · {cand.pais ?? '—'} · score {cand.score.toFixed(2)}
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <a
                            href={cand.ror_id.startsWith('http') ? cand.ror_id : `https://ror.org/${cand.ror_id}`}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-[11.5px] underline"
                          >
                            <span>Abrir ROR</span>
                            <ExternalLink className="w-3 h-3" />
                          </a>
                          <button
                            type="button"
                            onClick={() => setApplyTarget({ inst: rorTargetInst, cand })}
                            className="inline-flex items-center gap-1 rounded-[6px] px-2.5 py-1 text-[12px] font-semibold text-white cursor-pointer"
                            style={{ backgroundColor: '#0F766E' }}
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>Aplicar com DEC</span>
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </AiSuggestionBox>
          )}

          {/* Filtros */}
          <div
            className="rounded-[8px] border p-3.5 flex flex-wrap items-center justify-between gap-3"
            style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
          >
            <div className="relative flex-1 min-w-[240px]">
              <Search className="w-3.5 h-3.5 text-[var(--sg-fg-muted)] absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="search"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Buscar instituição por nome, sigla ou INS-ID..."
                className="w-full rounded-[6px] border pl-8 pr-3 py-1.5 text-[12.5px]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-strong)',
                  color: 'var(--sg-fg-primary)',
                }}
              />
            </div>

            <div className="flex items-center gap-3">
              <label className="inline-flex items-center gap-1.5 text-[12.5px] text-[var(--sg-fg-secondary)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={onlyWithoutRor}
                  onChange={(e) => {
                    setOnlyWithoutRor(e.target.checked);
                    setPage(1);
                  }}
                  className="accent-[#0F766E]"
                />
                <span>Apenas sem ROR</span>
              </label>

              <button
                type="button"
                onClick={() => void loadData()}
                className="inline-flex items-center gap-1 rounded-[6px] border px-2.5 py-1.5 text-[12px] cursor-pointer"
                style={{ borderColor: 'var(--sg-border-default)' }}
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
                <span>Atualizar</span>
              </button>
            </div>
          </div>

          {/* Tabela paginada */}
          <div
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
                    <th className="py-2 px-3">Instituição Canônica</th>
                    <th className="py-2 px-2.5">Sigla / País</th>
                    <th className="py-2 px-2.5 text-right">Ocorrências</th>
                    <th className="py-2 px-2.5">ROR ID</th>
                    <th className="py-2 px-3 text-right">Ação</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--sg-border-default)]">
                  {data.items.map((inst) => (
                    <tr key={inst.ins_id} className="hover:bg-[var(--sg-bg-hover)]">
                      <td className="py-2.5 px-3">
                        <div className="font-medium text-[var(--sg-fg-primary)]">{inst.nome_canonico}</div>
                        <div className="sg-tabular text-[11px] text-[var(--sg-fg-muted)]">
                          {inst.ins_id} · {inst.n_artigos} artigos · {inst.status_curadoria}
                        </div>
                      </td>
                      <td className="py-2.5 px-2.5">
                        {inst.sigla || inst.pais ? (
                          <span className="sg-tabular text-[12px]">
                            {inst.sigla ?? '—'} · {inst.pais ?? '—'}
                          </span>
                        ) : (
                          <AbsentField compact />
                        )}
                      </td>
                      <td className="py-2.5 px-2.5 text-right sg-tabular font-semibold">
                        {inst.n_ocorrencias.toLocaleString('pt-BR')}
                      </td>
                      <td className="py-2.5 px-2.5 sg-tabular text-[11.5px]">
                        {inst.ror_id ? (
                          <a
                            href={inst.ror_id.startsWith('http') ? inst.ror_id : `https://ror.org/${inst.ror_id}`}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-[var(--sg-brand-accent-text)] hover:underline"
                          >
                            <span>{inst.ror_id.replace('https://ror.org/', '')}</span>
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        ) : (
                          <AbsentField compact />
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <button
                          type="button"
                          disabled={rorLoadingId === inst.ins_id}
                          onClick={() => void handleRorLookup(inst)}
                          className="inline-flex items-center gap-1 rounded-[6px] border border-dashed px-2.5 py-1 text-[11.5px] font-semibold cursor-pointer"
                          style={{
                            borderColor: 'var(--sg-status-ai-border)',
                            color: 'var(--sg-status-ai-fg)',
                            backgroundColor: 'var(--sg-status-ai-bg)',
                          }}
                        >
                          <Globe className="w-3 h-3" />
                          <span>{rorLoadingId === inst.ins_id ? 'Buscando...' : 'Consultar ROR'}</span>
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="px-4 py-2.5 border-t border-[var(--sg-border-default)] flex items-center justify-between text-[12px] text-[var(--sg-fg-muted)]">
              <span className="sg-tabular">
                Página {data.page} de {data.total_pages} ({data.total_filtered.toLocaleString('pt-BR')} instituições)
              </span>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={data.page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="inline-flex items-center gap-1 rounded border px-2 py-1 disabled:opacity-40 cursor-pointer"
                  style={{ borderColor: 'var(--sg-border-default)' }}
                >
                  <ChevronLeft className="w-3.5 h-3.5" /> Anterior
                </button>
                <button
                  type="button"
                  disabled={data.page >= data.total_pages}
                  onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                  className="inline-flex items-center gap-1 rounded border px-2 py-1 disabled:opacity-40 cursor-pointer"
                  style={{ borderColor: 'var(--sg-border-default)' }}
                >
                  Próxima <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        </section>
      ) : (
        data && (
          <section className="space-y-3">
            <div
              className="rounded-[8px] border p-3.5 text-[12.5px]"
              style={{
                backgroundColor: 'var(--sg-status-warn-bg)',
                borderColor: 'var(--sg-status-warn-border)',
                color: 'var(--sg-status-warn-fg)',
              }}
            >
              <strong>Regra Epistêmica (VAL-007 / Princípio 8):</strong> A taxa de endogenia usa estritamente as autorias com afiliação <em>observada</em> no denominador. Periódicos com cobertura institucional &lt; 50% exibem ressalva obrigatória e não permitem afirmações conclusivas sobre endogenia.
            </div>

            <div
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
                      <th className="py-2 px-3">Periódico</th>
                      <th className="py-2 px-2.5">Instituição Editora</th>
                      <th className="py-2 px-2.5 text-right">Cobertura Inst.</th>
                      <th className="py-2 px-2.5 text-right">Autorias Endógenas</th>
                      <th className="py-2 px-3 text-right">Taxa Endogenia (s/ obs.)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--sg-border-default)]">
                    {data.endogeny.map((row) => (
                      <tr key={row.per_id} className="hover:bg-[var(--sg-bg-hover)]">
                        <td className="py-2 px-3">
                          <span className="sg-tabular font-semibold text-[var(--sg-brand-primary)] mr-1.5">
                            {row.sigla}
                          </span>
                          <span className="text-[var(--sg-fg-secondary)]">{row.titulo}</span>
                        </td>
                        <td className="py-2 px-2.5 text-[12px]">
                          {row.instituicao_editora ?? <AbsentField compact />}
                        </td>
                        <td className="py-2 px-2.5 text-right">
                          {row.cobertura_institucional_pct === null ? (
                            <AbsentField compact />
                          ) : row.ressalva_lt_50 ? (
                            <SeverityBadge
                              severity="alerta"
                              label={`${row.cobertura_institucional_pct.toFixed(1).replace('.', ',')}% (<50%)`}
                              className="sg-tabular"
                            />
                          ) : (
                            <span className="sg-tabular font-medium">
                              {row.cobertura_institucional_pct.toFixed(1).replace('.', ',')}%
                            </span>
                          )}
                        </td>
                        <td className="py-2 px-2.5 text-right sg-tabular">
                          {row.autorias_endogenas} / {row.autorias_com_afil}
                        </td>
                        <td className="py-2 px-3 text-right sg-tabular font-semibold">
                          {row.taxa_endogenia_pct === null ? (
                            <AbsentField compact />
                          ) : (
                            `${row.taxa_endogenia_pct.toFixed(1).replace('.', ',')}%`
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        )
      )}

      {/* Modal de aplicação de ROR */}
      <ConfirmDecisionModal
        open={applyTarget !== null}
        title={applyTarget ? `Vincular ROR · ${applyTarget.inst.nome_canonico}` : ''}
        actionLabel={submitting ? 'Registrando DEC...' : 'Confirmar Vínculo ROR'}
        reviewerName={reviewerName}
        impactMetrics={[
          { label: 'Instituição', value: applyTarget?.inst.ins_id ?? '' },
          { label: 'ROR ID', value: applyTarget?.cand.ror_id.replace('https://ror.org/', '') ?? '' },
          { label: 'Ocorrências', value: String(applyTarget?.inst.n_ocorrencias ?? 0) },
        ]}
        diffBefore={applyTarget ? [applyTarget.inst.nome_canonico] : []}
        diffAfter={
          applyTarget
            ? `${applyTarget.cand.nome_oficial} (${applyTarget.cand.ror_id})`
            : ''
        }
        defaultJustification={
          applyTarget
            ? `Vínculo institucional validado contra ROR API v2 (${applyTarget.cand.ror_id}, score ${applyTarget.cand.score.toFixed(2)}).`
            : ''
        }
        onCancel={() => {
          if (!submitting) setApplyTarget(null);
        }}
        onConfirm={(j) => void handleConfirmRorApply(j)}
      />
    </div>
  );
};
