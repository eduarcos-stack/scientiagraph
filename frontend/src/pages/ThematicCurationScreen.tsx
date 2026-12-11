import React, { useCallback, useEffect, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  FolderPlus,
  RefreshCw,
  Scissors,
  Search,
  Tag,
} from 'lucide-react';
import {
  assignTermCategoryApi,
  createThematicCategoryApi,
  fetchThematicOverview,
  splitCompoundKeywordsApi,
} from '../lib/api';
import type {
  ThematicOverviewResponse,
  ThematicTermItem,
} from '../shared/types';
import {
  AbsentField,
  ApiErrorBanner,
  ConfirmDecisionModal,
  LayerTag,
  SeverityBadge,
  SkeletonPanel,
} from '../components/EpistemicPrimitives';

interface ThematicCurationScreenProps {
  reviewerName: string;
  onDecisionRecorded: (message: string) => void;
  onNavigateBatchStudio: () => void;
}

type ThematicSubTab = 'termos' | 'categorias' | 'compostos';

export const ThematicCurationScreen: React.FC<ThematicCurationScreenProps> = ({
  reviewerName,
  onDecisionRecorded,
  onNavigateBatchStudio,
}) => {
  const [subTab, setSubTab] = useState<ThematicSubTab>('termos');
  const [data, setData] = useState<ThematicOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [catFilter, setCatFilter] = useState<string>('ALL');

  // Nova categoria
  const [newCatLabel, setNewCatLabel] = useState('');
  const [newCatDef, setNewCatDef] = useState('');
  const [creatingCat, setCreatingCat] = useState(false);

  // Modal de atribuição de categoria a um termo
  const [assignModal, setAssignModal] = useState<{
    term: ThematicTermItem;
    nextCatId: string | null;
    nextCatLabel: string;
  } | null>(null);

  // Seleção de termos compostos para split controlado
  const [selectedPalIds, setSelectedPalIds] = useState<Record<string, boolean>>({});
  const [splitModalOpen, setSplitModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedSearch(search), 250);
    return () => window.clearTimeout(t);
  }, [search]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchThematicOverview({
        page,
        pageSize: 15,
        search: debouncedSearch,
        catId: catFilter,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao carregar curadoria temática.');
    } finally {
      setLoading(false);
    }
  }, [page, debouncedSearch, catFilter]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleCreateCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newCatLabel.trim().length < 3 || creatingCat) return;
    setCreatingCat(true);
    setError(null);
    try {
      const res = await createThematicCategoryApi({
        rotulo: newCatLabel.trim(),
        definicao: newCatDef.trim(),
        reviewer: reviewerName,
      });
      onDecisionRecorded(`Categoria temática "${res.rotulo}" (${res.cat_id}) criada no vocabulário controlado.`);
      setNewCatLabel('');
      setNewCatDef('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao criar categoria temática.');
    } finally {
      setCreatingCat(false);
    }
  };

  const handleConfirmAssign = async (justificativa: string) => {
    if (!assignModal || submitting) return;
    setSubmitting(true);
    try {
      const res = await assignTermCategoryApi(assignModal.term.termo_aut_id, {
        cat_id: assignModal.nextCatId,
        reviewer: reviewerName,
        justification: justificativa,
      });
      onDecisionRecorded(`${res.dec_id} — ${res.message}`);
      setAssignModal(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao classificar termo.');
    } finally {
      setSubmitting(false);
    }
  };

  const chosenCompoundIds = Object.entries(selectedPalIds)
    .filter(([, checked]) => checked)
    .map(([id]) => id);

  const handleConfirmSplit = async (justificativa: string) => {
    if (chosenCompoundIds.length === 0 || submitting) return;
    setSubmitting(true);
    try {
      const res = await splitCompoundKeywordsApi({
        pal_ids: chosenCompoundIds,
        reviewer: reviewerName,
        justification: justificativa,
      });
      onDecisionRecorded(`${res.dec_id} — ${res.message}`);
      setSelectedPalIds({});
      setSplitModalOpen(false);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha no split controlado.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <LayerTag layer="silver" />
            <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
              VOCABULÁRIO CONTROLADO · TBCI · SPLIT CONTROLADO DE TERMOS COMPOSTOS
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            Curadoria Temática &amp; Vocabulário Controlado
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5">
            Estruture categorias temáticas, classifique termos de autoridade com log <span className="sg-tabular">DEC-xxxx</span> e desdobre palavras-chave compostas preservando o texto bruto na Bronze.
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
          Fundir sinônimos em lote (Tela 11)
        </button>
      </div>

      {/* KPIs */}
      {data && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {[
            { label: 'Termos de autoridade ativos', val: data.total_terms.toLocaleString('pt-BR') },
            { label: 'Termos classificados em categorias', val: `${data.classified_terms.toLocaleString('pt-BR')} (${data.categories.length} cat.)` },
            { label: 'Palavras-chave compostas pendentes', val: data.compound_pending_total.toLocaleString('pt-BR') },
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
        className="inline-flex flex-wrap items-center gap-1 rounded-[8px] border p-1"
        style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
        role="tablist"
      >
        {[
          { id: 'termos' as const, label: 'Termos de Autoridade', Icon: Tag },
          { id: 'categorias' as const, label: `Categorias (${data?.categories.length ?? 0})`, Icon: FolderPlus },
          { id: 'compostos' as const, label: `Termos Compostos (${data?.compound_pending_total ?? 0})`, Icon: Scissors },
        ].map(({ id, label, Icon }) => {
          const active = subTab === id;
          return (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setSubTab(id)}
              className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-1.5 text-[12.5px] font-semibold cursor-pointer"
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

      {error && <ApiErrorBanner message={error} onRetry={() => void loadData()} />}

      {loading && !data ? (
        <SkeletonPanel rows={8} label="Carregando vocabulário controlado e termos..." />
      ) : subTab === 'termos' && data ? (
        <section className="space-y-3">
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
                placeholder="Buscar palavra-chave normalizada..."
                className="w-full rounded-[6px] border pl-8 pr-3 py-1.5 text-[12.5px]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-strong)',
                  color: 'var(--sg-fg-primary)',
                }}
              />
            </div>

            <div className="flex items-center gap-2">
              <select
                value={catFilter}
                onChange={(e) => {
                  setCatFilter(e.target.value);
                  setPage(1);
                }}
                className="rounded-[6px] border px-2.5 py-1.5 text-[12.5px]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-strong)',
                  color: 'var(--sg-fg-primary)',
                }}
              >
                <option value="ALL">Categoria: Todas</option>
                <option value="SEM_CATEGORIA">Sem categoria atribuída</option>
                {data.categories.map((c) => (
                  <option key={c.cat_id} value={c.cat_id}>
                    {c.rotulo} ({c.n_termos})
                  </option>
                ))}
              </select>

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
                    <th className="py-2 px-3">Termo Normalizado</th>
                    <th className="py-2 px-2.5 text-right">Artigos</th>
                    <th className="py-2 px-2.5">Categoria Atual</th>
                    <th className="py-2 px-3">Atribuir Categoria (DEC)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--sg-border-default)]">
                  {data.terms.items.map((t) => (
                    <tr key={t.termo_aut_id} className="hover:bg-[var(--sg-bg-hover)]">
                      <td className="py-2 px-3">
                        <div className="font-medium text-[var(--sg-fg-primary)]">{t.termo_normalizado}</div>
                        <div className="sg-tabular text-[11px] text-[var(--sg-fg-muted)]">
                          {t.termo_aut_id} · {t.status_curadoria}
                        </div>
                      </td>
                      <td className="py-2 px-2.5 text-right sg-tabular font-semibold">
                        {t.n_artigos.toLocaleString('pt-BR')}
                      </td>
                      <td className="py-2 px-2.5">
                        {t.cat_rotulo ? (
                          <SeverityBadge severity="info" label={t.cat_rotulo} />
                        ) : (
                          <AbsentField compact />
                        )}
                      </td>
                      <td className="py-2 px-3">
                        <select
                          aria-label={`Atribuir categoria para ${t.termo_normalizado}`}
                          value={t.cat_id ?? ''}
                          onChange={(e) => {
                            const val = e.target.value || null;
                            const lbl =
                              data.categories.find((c) => c.cat_id === val)?.rotulo ?? 'Remover categoria';
                            setAssignModal({ term: t, nextCatId: val, nextCatLabel: lbl });
                          }}
                          className="rounded-[6px] border px-2 py-1 text-[12px]"
                          style={{
                            backgroundColor: 'var(--sg-bg-canvas)',
                            borderColor: 'var(--sg-border-strong)',
                            color: 'var(--sg-fg-primary)',
                          }}
                        >
                          <option value="">— Sem categoria —</option>
                          {data.categories.map((c) => (
                            <option key={c.cat_id} value={c.cat_id}>
                              {c.rotulo}
                            </option>
                          ))}
                        </select>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="px-4 py-2.5 border-t border-[var(--sg-border-default)] flex items-center justify-between text-[12px] text-[var(--sg-fg-muted)]">
              <span className="sg-tabular">
                Página {data.terms.page} de {data.terms.total_pages} ({data.terms.total.toLocaleString('pt-BR')} termos)
              </span>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={data.terms.page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="inline-flex items-center gap-1 rounded border px-2 py-1 disabled:opacity-40 cursor-pointer"
                  style={{ borderColor: 'var(--sg-border-default)' }}
                >
                  <ChevronLeft className="w-3.5 h-3.5" /> Anterior
                </button>
                <button
                  type="button"
                  disabled={data.terms.page >= data.terms.total_pages}
                  onClick={() => setPage((p) => Math.min(data.terms.total_pages, p + 1))}
                  className="inline-flex items-center gap-1 rounded border px-2 py-1 disabled:opacity-40 cursor-pointer"
                  style={{ borderColor: 'var(--sg-border-default)' }}
                >
                  Próxima <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>
        </section>
      ) : subTab === 'categorias' && data ? (
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <form
            onSubmit={(e) => void handleCreateCategory(e)}
            className="lg:col-span-4 rounded-[8px] border p-4 space-y-3 h-fit"
            style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
          >
            <h2 className="text-[14px] font-semibold text-[var(--sg-fg-primary)]">
              Nova Categoria no Vocabulário Controlado
            </h2>
            <div>
              <label className="block text-[12px] font-medium mb-1">Rótulo da categoria</label>
              <input
                type="text"
                required
                minLength={3}
                value={newCatLabel}
                onChange={(e) => setNewCatLabel(e.target.value)}
                placeholder="Ex.: Organização do Conhecimento"
                className="w-full rounded-[6px] border px-3 py-1.5 text-[13px]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-strong)',
                  color: 'var(--sg-fg-primary)',
                }}
              />
            </div>
            <div>
              <label className="block text-[12px] font-medium mb-1">Definição / Escopo (opcional)</label>
              <textarea
                rows={3}
                value={newCatDef}
                onChange={(e) => setNewCatDef(e.target.value)}
                placeholder="Critério de inclusão de palavras-chave..."
                className="w-full rounded-[6px] border px-3 py-1.5 text-[12.5px]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-strong)',
                  color: 'var(--sg-fg-primary)',
                }}
              />
            </div>
            <button
              type="submit"
              disabled={creatingCat || newCatLabel.trim().length < 3}
              className="w-full inline-flex items-center justify-center gap-1.5 rounded-[6px] px-3 py-2 text-[12.5px] font-semibold text-white cursor-pointer disabled:opacity-45"
              style={{ backgroundColor: 'var(--sg-brand-primary)' }}
            >
              <FolderPlus className="w-3.5 h-3.5" />
              <span>{creatingCat ? 'Criando...' : 'Criar Categoria Auditável'}</span>
            </button>
          </form>

          <div className="lg:col-span-8 space-y-2.5">
            {data.categories.length === 0 ? (
              <div
                className="rounded-[8px] border p-8 text-center text-[13px] text-[var(--sg-fg-muted)]"
                style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
              >
                Nenhuma categoria temática cadastrada ainda. Crie a primeira ao lado.
              </div>
            ) : (
              data.categories.map((cat) => (
                <div
                  key={cat.cat_id}
                  className="rounded-[8px] border p-3.5 flex items-start justify-between gap-3"
                  style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="sg-tabular text-[11px] text-[var(--sg-fg-muted)]">{cat.cat_id}</span>
                      <span className="text-[14px] font-semibold text-[var(--sg-fg-primary)]">{cat.rotulo}</span>
                    </div>
                    <p className="text-[12px] text-[var(--sg-fg-secondary)] mt-0.5">
                      {cat.definicao ?? 'Sem definição complementar.'}
                    </p>
                  </div>
                  <div className="text-right sg-tabular text-[12px] shrink-0">
                    <div className="font-semibold text-[var(--sg-brand-primary)]">{cat.n_termos} termos</div>
                    <div className="text-[var(--sg-fg-muted)]">{cat.n_artigos} artigos</div>
                  </div>
                </div>
              ))
            )}
          </div>
        </section>
      ) : (
        data && (
          <section className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-[12.5px] text-[var(--sg-fg-secondary)]">
                Selecione termos compostos detectados (<code>flag_termo_composto = 1</code>) para desdobramento controlado em tokens sem sobrescrever o termo original na Camada Bronze.
              </div>
              <button
                type="button"
                disabled={chosenCompoundIds.length === 0}
                onClick={() => setSplitModalOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-2 text-[12.5px] font-semibold text-white cursor-pointer disabled:opacity-40"
                style={{ backgroundColor: '#0F766E' }}
              >
                <Scissors className="w-3.5 h-3.5" />
                <span>Desdobrar {chosenCompoundIds.length} selecionado(s)</span>
              </button>
            </div>

            <div
              className="rounded-[8px] border overflow-hidden"
              style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
            >
              <table className="w-full text-left text-[12px] border-collapse">
                <thead>
                  <tr
                    className="border-b text-[11px] uppercase tracking-wider text-[var(--sg-fg-muted)]"
                    style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
                  >
                    <th className="py-2 px-3 w-10">Sel.</th>
                    <th className="py-2 px-2.5">Periódico</th>
                    <th className="py-2 px-2.5">Termo Original (Bronze)</th>
                    <th className="py-2 px-3">Prévia dos Tokens</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--sg-border-default)]">
                  {data.compound_samples.map((c) => (
                    <tr key={c.pal_id} className="hover:bg-[var(--sg-bg-hover)]">
                      <td className="py-2 px-3">
                        <input
                          type="checkbox"
                          checked={!!selectedPalIds[c.pal_id]}
                          onChange={() =>
                            setSelectedPalIds((prev) => ({ ...prev, [c.pal_id]: !prev[c.pal_id] }))
                          }
                          className="accent-[#0F766E] cursor-pointer"
                        />
                      </td>
                      <td className="py-2 px-2.5 sg-tabular font-semibold">{c.journal_sigla}</td>
                      <td className="py-2 px-2.5">{c.termo_original}</td>
                      <td className="py-2 px-3">
                        <div className="flex flex-wrap gap-1">
                          {c.tokens_preview.map((tk) => (
                            <span
                              key={tk}
                              className="rounded px-1.5 py-0.5 text-[11px] bg-[var(--sg-bg-subtle)] border border-[var(--sg-border-default)]"
                            >
                              {tk}
                            </span>
                          ))}
                        </div>
                      </td>
                    </tr>
                  ))}
                  {data.compound_samples.length === 0 && (
                    <tr>
                      <td colSpan={4} className="py-8 text-center text-[var(--sg-fg-muted)]">
                        Nenhum termo composto pendente de desdobramento.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        )
      )}

      {/* Modal atribuição categoria */}
      <ConfirmDecisionModal
        open={assignModal !== null}
        title={assignModal ? `Classificar termo · ${assignModal.term.termo_normalizado}` : ''}
        actionLabel={submitting ? 'Registrando DEC...' : 'Confirmar Classificação'}
        reviewerName={reviewerName}
        impactMetrics={[
          { label: 'Termo', value: assignModal?.term.termo_aut_id ?? '' },
          { label: 'Artigos', value: String(assignModal?.term.n_artigos ?? 0) },
          { label: 'Destino', value: assignModal?.nextCatLabel ?? '' },
        ]}
        diffBefore={assignModal ? [assignModal.term.cat_rotulo ?? 'Sem categoria'] : []}
        diffAfter={assignModal?.nextCatLabel ?? ''}
        defaultJustification={
          assignModal
            ? `Classificação do descritor "${assignModal.term.termo_normalizado}" na categoria "${assignModal.nextCatLabel}".`
            : ''
        }
        onCancel={() => {
          if (!submitting) setAssignModal(null);
        }}
        onConfirm={(j) => void handleConfirmAssign(j)}
      />

      {/* Modal split termos compostos */}
      <ConfirmDecisionModal
        open={splitModalOpen}
        title={`Split controlado de ${chosenCompoundIds.length} palavra(s)-chave composta(s)`}
        actionLabel={submitting ? 'Executando...' : 'Confirmar Split Reversível'}
        reviewerName={reviewerName}
        impactMetrics={[
          { label: 'Termos compostos', value: String(chosenCompoundIds.length) },
          { label: 'Bronze original', value: 'Intacto' },
          { label: 'Reversão', value: '1 clique (Tela 9)' },
        ]}
        diffBefore={chosenCompoundIds.slice(0, 6)}
        diffAfter="Desdobramento em tokens normalizados preservando termo_original"
        defaultJustification="Desdobramento controlado de termos compostos separados por delimitador editorial, com preservação integral da fonte."
        onCancel={() => {
          if (!submitting) setSplitModalOpen(false);
        }}
        onConfirm={(j) => void handleConfirmSplit(j)}
      />
    </div>
  );
};
