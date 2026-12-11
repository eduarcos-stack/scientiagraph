import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Building2,
  Calendar,
  CheckCircle2,
  ExternalLink,
  GitMerge,
  RefreshCw,
  Search,
  ShieldAlert,
  UserCheck,
  Users,
  XCircle,
} from 'lucide-react';
import {
  decideAuthorCandidateApi,
  fetchAuthorCandidates,
  fetchVal008Conflicts,
  lookupOrcidReadonlyApi,
  resolveVal008Api,
} from '../lib/api';
import type {
  AuthorCandidateItem,
  OrcidLookupResponse,
  Val008ConflictItem,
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

interface AuthorsCurationScreenProps {
  reviewerName: string;
  onDecisionRecorded: (message: string) => void;
  onNavigateToHistory: () => void;
}

type AuthorSubTab = 'val008' | 'candidates';

interface AuthorProfileEvidence {
  aut_id?: string;
  nome?: string;
  orcid?: string | null;
  n_ocorrencias?: number;
  periodicos?: string[];
  anos?: number[];
  afiliacoes?: string[];
}

const RULE_LABELS: Record<string, string> = {
  multi_evidencia_nome_coautor_afiliacao: 'Nome + Coautor + Afiliação',
  multi_evidencia_nome_coautor: 'Nome + Coautor em comum',
  multi_evidencia_nome_afiliacao: 'Nome + Afiliação em comum',
  coincidencia_nominal_sem_evidencia_auxiliar: 'Apenas coincidência nominal',
  orcid_igual_nome_divergente: 'ORCID igual com nome divergente',
};

function parseAuthorProfile(raw: unknown, fallbackId: string): AuthorProfileEvidence {
  if (raw && typeof raw === 'object' && !Array.isArray(raw)) {
    const o = raw as Record<string, unknown>;
    return {
      aut_id: typeof o.aut_id === 'string' ? o.aut_id : fallbackId,
      nome: typeof o.nome === 'string' ? o.nome : fallbackId,
      orcid: typeof o.orcid === 'string' && o.orcid.trim() ? o.orcid : null,
      n_ocorrencias: typeof o.n_ocorrencias === 'number' ? o.n_ocorrencias : undefined,
      periodicos: Array.isArray(o.periodicos) ? o.periodicos.map(String) : [],
      anos: Array.isArray(o.anos) ? o.anos.map(Number).filter((n) => !Number.isNaN(n)) : [],
      afiliacoes: Array.isArray(o.afiliacoes) ? o.afiliacoes.map(String).filter(Boolean) : [],
    };
  }
  if (typeof raw === 'string' && raw.trim()) {
    return { aut_id: fallbackId, nome: raw.trim(), periodicos: [], anos: [], afiliacoes: [] };
  }
  return { aut_id: fallbackId, nome: fallbackId, periodicos: [], anos: [], afiliacoes: [] };
}

const AuthorProfileCard: React.FC<{ label: string; profile: AuthorProfileEvidence }> = ({
  label,
  profile,
}) => (
  <div
    className="rounded-[6px] border p-3 space-y-2"
    style={{ backgroundColor: 'var(--sg-bg-canvas)', borderColor: 'var(--sg-border-default)' }}
  >
    <div className="flex items-start justify-between gap-2">
      <div>
        <div className="text-[10.5px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)]">
          {label}
        </div>
        <div className="text-[13.5px] font-semibold text-[var(--sg-fg-primary)] mt-0.5">
          {profile.nome || profile.aut_id}
        </div>
        <div className="sg-tabular text-[11px] text-[var(--sg-fg-muted)]">{profile.aut_id}</div>
      </div>
      {profile.n_ocorrencias !== undefined && (
        <span className="sg-tabular rounded-[4px] border px-2 py-0.5 text-[11px] font-semibold bg-[var(--sg-bg-surface)] border-[var(--sg-border-default)] text-[var(--sg-brand-primary)]">
          {profile.n_ocorrencias} ocorrência(s)
        </span>
      )}
    </div>

    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[12px] pt-1 border-t border-[var(--sg-border-default)]">
      <div>
        <span className="text-[11px] font-medium text-[var(--sg-fg-muted)] block">ORCID</span>
        {profile.orcid ? (
          <a
            href={`https://orcid.org/${profile.orcid}`}
            target="_blank"
            rel="noreferrer"
            className="sg-tabular text-[11.5px] font-medium text-[var(--sg-brand-accent-text)] hover:underline inline-flex items-center gap-1"
          >
            <span>{profile.orcid}</span>
            <ExternalLink className="w-3 h-3" />
          </a>
        ) : (
          <AbsentField compact />
        )}
      </div>

      <div>
        <span className="text-[11px] font-medium text-[var(--sg-fg-muted)] block">Anos &amp; Periódicos</span>
        <div className="flex flex-wrap items-center gap-1 text-[11.5px] sg-tabular text-[var(--sg-fg-secondary)]">
          {profile.anos && profile.anos.length > 0 ? (
            <span className="inline-flex items-center gap-1">
              <Calendar className="w-3 h-3 text-[var(--sg-fg-muted)]" />
              {profile.anos.join(', ')}
            </span>
          ) : (
            <AbsentField compact />
          )}
          {profile.periodicos && profile.periodicos.length > 0 && (
            <span className="text-[var(--sg-fg-muted)]">· {profile.periodicos.join(', ')}</span>
          )}
        </div>
      </div>
    </div>

    <div className="pt-1 border-t border-[var(--sg-border-default)]">
      <div className="text-[11px] font-medium text-[var(--sg-fg-muted)] flex items-center gap-1 mb-1">
        <Building2 className="w-3 h-3" />
        <span>Afiliações observadas</span>
      </div>
      {profile.afiliacoes && profile.afiliacoes.length > 0 ? (
        <ul className="space-y-0.5 text-[12px] text-[var(--sg-fg-secondary)]">
          {profile.afiliacoes.map((af, idx) => (
            <li key={`${af}-${idx}`} className="leading-snug">
              • {af}
            </li>
          ))}
        </ul>
      ) : (
        <AbsentField compact />
      )}
    </div>
  </div>
);

export const AuthorsCurationScreen: React.FC<AuthorsCurationScreenProps> = ({
  reviewerName,
  onDecisionRecorded,
  onNavigateToHistory,
}) => {
  const [subTab, setSubTab] = useState<AuthorSubTab>('val008');
  const [conflicts, setConflicts] = useState<Val008ConflictItem[]>([]);
  const [candidates, setCandidates] = useState<AuthorCandidateItem[]>([]);
  const [candStatus, setCandStatus] = useState<'pendente' | 'aprovado' | 'rejeitado'>('pendente');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Estado de consulta ORCID (read-only) por achado
  const [orcidResults, setOrcidResults] = useState<Record<string, OrcidLookupResponse>>({});
  const [orcidLoadingId, setOrcidLoadingId] = useState<string | null>(null);

  // Seleção de ocorrência titular por conflito VAL-008
  const [selectedKeepOco, setSelectedKeepOco] = useState<Record<string, string>>({});
  const [val008Modal, setVal008Modal] = useState<Val008ConflictItem | null>(null);

  // Modal de decisão de candidato de desambiguação
  const [candModal, setCandModal] = useState<{
    cand: AuthorCandidateItem;
    decision: 'aprovado' | 'rejeitado' | 'adiado';
  } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [v8, cands] = await Promise.all([
        fetchVal008Conflicts(),
        fetchAuthorCandidates({ status: candStatus, limit: 60 }),
      ]);
      setConflicts(v8);
      setCandidates(cands);
      setSelectedKeepOco((prev) => {
        const next = { ...prev };
        for (const c of v8) {
          if (!next[c.achado_id] && c.ocorrencias.length > 0) {
            next[c.achado_id] = c.ocorrencias[0].oco_id;
          }
        }
        return next;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao carregar fila de autores.');
    } finally {
      setLoading(false);
    }
  }, [candStatus]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleOrcidLookup = async (achadoId: string, orcid: string) => {
    setOrcidLoadingId(achadoId);
    try {
      const res = await lookupOrcidReadonlyApi(orcid);
      setOrcidResults((prev) => ({ ...prev, [achadoId]: res }));
    } catch (err) {
      setOrcidResults((prev) => ({
        ...prev,
        [achadoId]: {
          orcid,
          url_publica: `https://orcid.org/${orcid}`,
          cache_hit: false,
          erro: err instanceof Error ? err.message : 'Erro ao consultar ORCID.',
          read_only: true,
        },
      }));
    } finally {
      setOrcidLoadingId(null);
    }
  };

  const handleConfirmVal008 = async (justificativa: string) => {
    if (!val008Modal || submitting) return;
    const keepId = selectedKeepOco[val008Modal.achado_id];
    const clearIds = val008Modal.ocorrencias
      .filter((o) => o.oco_id !== keepId && o.orcid_normalizado === val008Modal.orcid_conflitante)
      .map((o) => o.oco_id);
    if (!keepId || clearIds.length === 0) return;

    setSubmitting(true);
    try {
      const orcidInfo = orcidResults[val008Modal.achado_id];
      const res = await resolveVal008Api({
        art_id: val008Modal.art_id,
        keep_oco_id: keepId,
        clear_oco_ids: clearIds,
        reviewer: reviewerName,
        justification: justificativa,
        evidencia_fonte: orcidInfo?.url_publica ?? (val008Modal.orcid_conflitante ? `https://orcid.org/${val008Modal.orcid_conflitante}` : null),
      });
      onDecisionRecorded(`${res.dec_id} — ${res.message}`);
      setVal008Modal(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao resolver VAL-008.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmCandidate = async (justificativa: string) => {
    if (!candModal || submitting) return;
    setSubmitting(true);
    try {
      const res = await decideAuthorCandidateApi({
        cand_id: candModal.cand.cand_id,
        decision: candModal.decision,
        reviewer: reviewerName,
        justification: justificativa,
      });
      onDecisionRecorded(`${res.dec_id} — ${res.message}`);
      setCandModal(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao registrar decisão autoral.');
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
              DESAMBIGUAÇÃO REVERSÍVEL · FILA VAL-008 · ORCID API v3
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            Curadoria de Autores &amp; Resolução de Conflitos VAL-008
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5">
            Conflitos de identidade (VAL-008) e candidatos de fusão autoral jamais são fundidos automaticamente — exigem adjudicação humana com justificativa e log <span className="sg-tabular">DEC-xxxx</span>.
          </p>
        </div>

        <div className="flex items-center gap-2">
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
          <button
            type="button"
            onClick={onNavigateToHistory}
            className="rounded-[6px] border px-3 py-1.5 text-[12.5px] font-medium cursor-pointer hover:bg-[var(--sg-bg-hover)]"
            style={{
              backgroundColor: 'var(--sg-bg-surface)',
              borderColor: 'var(--sg-border-strong)',
              color: 'var(--sg-brand-primary)',
            }}
          >
            Histórico (Tela 9)
          </button>
        </div>
      </div>

      {/* Sub-abas */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          className="inline-flex items-center gap-1 rounded-[8px] border p-1"
          style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
          role="tablist"
        >
          <button
            type="button"
            role="tab"
            aria-selected={subTab === 'val008'}
            onClick={() => setSubTab('val008')}
            className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-1.5 text-[12.5px] font-semibold cursor-pointer"
            style={{
              backgroundColor: subTab === 'val008' ? 'var(--sg-bg-surface)' : 'transparent',
              color: subTab === 'val008' ? 'var(--sg-status-error-fg)' : 'var(--sg-fg-secondary)',
            }}
          >
            <ShieldAlert className="w-3.5 h-3.5" />
            <span>Conflitos Críticos VAL-008 ({conflicts.length})</span>
          </button>

          <button
            type="button"
            role="tab"
            aria-selected={subTab === 'candidates'}
            onClick={() => setSubTab('candidates')}
            className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-1.5 text-[12.5px] font-semibold cursor-pointer"
            style={{
              backgroundColor: subTab === 'candidates' ? 'var(--sg-bg-surface)' : 'transparent',
              color: subTab === 'candidates' ? 'var(--sg-brand-primary)' : 'var(--sg-fg-secondary)',
            }}
          >
            <Users className="w-3.5 h-3.5" />
            <span>Candidatos de Desambiguação ({candidates.length})</span>
          </button>
        </div>

        {subTab === 'candidates' && (
          <select
            value={candStatus}
            onChange={(e) => setCandStatus(e.target.value as 'pendente' | 'aprovado' | 'rejeitado')}
            className="rounded-[6px] border px-2.5 py-1.5 text-[12.5px]"
            style={{
              backgroundColor: 'var(--sg-bg-surface)',
              borderColor: 'var(--sg-border-strong)',
              color: 'var(--sg-fg-primary)',
            }}
          >
            <option value="pendente">Status: Pendentes</option>
            <option value="aprovado">Status: Aprovados</option>
            <option value="rejeitado">Status: Rejeitados</option>
          </select>
        )}
      </div>

      {error && <ApiErrorBanner message={error} onRetry={() => void loadData()} />}

      {loading ? (
        <SkeletonPanel rows={6} label="Carregando conflitos VAL-008 e candidatos de autores..." />
      ) : subTab === 'val008' ? (
        <section className="space-y-3">
          {conflicts.length === 0 ? (
            <div
              className="rounded-[8px] border p-8 text-center text-[13px] text-[var(--sg-status-ok-fg)]"
              style={{ backgroundColor: 'var(--sg-status-ok-bg)', borderColor: 'var(--sg-status-ok-border)' }}
            >
              Nenhum conflito VAL-008 aberto no corpus atual.
            </div>
          ) : (
            conflicts.map((conf) => {
              const keepId = selectedKeepOco[conf.achado_id] ?? '';
              const orcidRes = orcidResults[conf.achado_id];
              const conflictingOcos = conf.ocorrencias.filter(
                (o) => !conf.orcid_conflitante || o.orcid_normalizado === conf.orcid_conflitante
              );

              return (
                <article
                  key={conf.achado_id}
                  className="sg-stratum-silver rounded-[8px] border p-4 space-y-3"
                  style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-status-error-border)' }}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <SeverityBadge severity="erro" label="VAL-008" />
                        <span className="sg-tabular text-[12px] font-semibold text-[var(--sg-brand-primary)]">
                          {conf.journal_sigla} · {conf.ano ?? 's.d.'} · {conf.art_id}
                        </span>
                        {conf.orcid_conflitante && (
                          <span className="sg-tabular text-[12px] px-2 py-0.5 rounded bg-[var(--sg-bg-subtle)] border border-[var(--sg-border-default)]">
                            ORCID: {conf.orcid_conflitante}
                          </span>
                        )}
                      </div>
                      <h3 className="text-[14.5px] font-semibold text-[var(--sg-fg-primary)] mt-1">
                        {conf.titulo}
                      </h3>
                      <p className="text-[12px] text-[var(--sg-fg-secondary)]">{conf.mensagem}</p>
                    </div>

                    <div className="flex items-center gap-2">
                      {conf.orcid_conflitante && (
                        <button
                          type="button"
                          disabled={orcidLoadingId === conf.achado_id}
                          onClick={() => void handleOrcidLookup(conf.achado_id, conf.orcid_conflitante!)}
                          className="inline-flex items-center gap-1.5 rounded-[6px] border border-dashed px-3 py-1.5 text-[12px] font-semibold cursor-pointer"
                          style={{
                            borderColor: 'var(--sg-status-ai-border)',
                            color: 'var(--sg-status-ai-fg)',
                            backgroundColor: 'var(--sg-status-ai-bg)',
                          }}
                        >
                          <Search className="w-3.5 h-3.5" />
                          <span>
                            {orcidLoadingId === conf.achado_id ? 'Consultando ORCID...' : 'Consultar ORCID Oficial'}
                          </span>
                        </button>
                      )}
                      {conf.url_ojs && (
                        <a
                          href={conf.url_ojs}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-[6px] border px-2.5 py-1.5 text-[12px] text-[var(--sg-brand-accent-text)] hover:underline"
                          style={{ borderColor: 'var(--sg-border-default)' }}
                        >
                          <span>Artigo</span>
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </div>
                  </div>

                  {orcidRes && (
                    <AiSuggestionBox sourceLabel="ORCID Public API v3 (Read-Only)" modelName={orcidRes.cache_hit ? 'cache-sha256' : 'orcid-v3-live'}>
                      {orcidRes.erro ? (
                        <div className="text-[12px]">Não foi possível consultar ORCID: {orcidRes.erro}</div>
                      ) : (
                        <div className="text-[12.5px] space-y-1">
                          <div>
                            <strong>Titular oficial no ORCID:</strong>{' '}
                            <span className="font-semibold">{orcidRes.nome_oficial || '—'}</span>
                            {orcidRes.credit_name ? ` (Credit name: ${orcidRes.credit_name})` : ''}
                          </div>
                          <a
                            href={orcidRes.url_publica}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 sg-tabular text-[11.5px] underline"
                          >
                            <span>{orcidRes.url_publica}</span>
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        </div>
                      )}
                    </AiSuggestionBox>
                  )}

                  <div className="rounded-[6px] border border-[var(--sg-border-default)] overflow-hidden">
                    <table className="w-full text-left text-[12.5px] border-collapse">
                      <thead>
                        <tr
                          className="border-b text-[11px] uppercase tracking-wider text-[var(--sg-fg-muted)]"
                          style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
                        >
                          <th className="py-2 px-3 w-24">Titular</th>
                          <th className="py-2 px-2.5">Autor (Bronze)</th>
                          <th className="py-2 px-2.5">ORCID Normalizado</th>
                          <th className="py-2 px-3">Afiliação observada</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--sg-border-default)]">
                        {conf.ocorrencias.map((o) => {
                          const isConflicting = !conf.orcid_conflitante || o.orcid_normalizado === conf.orcid_conflitante;
                          return (
                            <tr key={o.oco_id} className={isConflicting ? 'bg-[var(--sg-bg-canvas)]' : 'opacity-65'}>
                              <td className="py-2 px-3">
                                {isConflicting ? (
                                  <input
                                    type="radio"
                                    name={`keep-${conf.achado_id}`}
                                    checked={keepId === o.oco_id}
                                    onChange={() =>
                                      setSelectedKeepOco((prev) => ({ ...prev, [conf.achado_id]: o.oco_id }))
                                    }
                                    className="accent-[#0F766E] cursor-pointer"
                                  />
                                ) : (
                                  <span className="text-[11px] text-[var(--sg-fg-muted)]">—</span>
                                )}
                              </td>
                              <td className="py-2 px-2.5 font-medium">
                                <span className="sg-tabular text-[11px] text-[var(--sg-fg-muted)] mr-1.5">
                                  #{o.ordem}
                                </span>
                                {o.nome_original}
                              </td>
                              <td className="py-2 px-2.5 sg-tabular">
                                {o.orcid_normalizado ?? <AbsentField compact />}
                              </td>
                              <td className="py-2 px-3 text-[var(--sg-fg-secondary)]">
                                {o.afiliacao_original ?? <AbsentField compact />}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>

                  <div className="flex justify-end">
                    <button
                      type="button"
                      disabled={!keepId || conflictingOcos.length < 2}
                      onClick={() => setVal008Modal(conf)}
                      className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-2 text-[12.5px] font-semibold text-white cursor-pointer disabled:opacity-40"
                      style={{ backgroundColor: '#0F766E' }}
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>Confirmar Titular e Limpar ORCID nas Demais</span>
                    </button>
                  </div>
                </article>
              );
            })
          )}
        </section>
      ) : (
        <section className="space-y-3">
          {candidates.length === 0 ? (
            <div
              className="rounded-[8px] border p-8 text-center text-[13px] text-[var(--sg-fg-muted)]"
              style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
            >
              Nenhum candidato de desambiguação com status &quot;{candStatus}&quot;.
            </div>
          ) : (
            candidates.map((cand) => {
              const ev = (cand.evidencias ?? {}) as Record<string, any>;
              const profA = parseAuthorProfile(ev.autor_a ?? ev.nome_a, cand.entidade_a_id);
              const profB = parseAuthorProfile(ev.autor_b ?? ev.nome_b, cand.entidade_b_id);
              const det = (ev.evidencias && typeof ev.evidencias === 'object' ? ev.evidencias : {}) as Record<string, any>;
              const coauths: string[] = Array.isArray(det.coautores_em_comum) ? det.coautores_em_comum.map(String) : [];
              const sharedAffils: string[] = Array.isArray(det.tokens_afiliacao_em_comum)
                ? det.tokens_afiliacao_em_comum.map(String)
                : [];
              const simNome = typeof det.similaridade_nome === 'number' ? det.similaridade_nome : null;
              const spanAnos =
                typeof det.amplitude_cronologica_anos === 'number' ? det.amplitude_cronologica_anos : null;
              const alertaMsg =
                typeof ev.alerta_metodologico === 'string' && ev.alerta_metodologico
                  ? ev.alerta_metodologico
                  : typeof ev.alerta === 'string' && ev.alerta
                  ? ev.alerta
                  : null;
              const ruleLabel = RULE_LABELS[cand.regra_disparo] ?? cand.regra_disparo.replace(/_/g, ' ');
              const scoreLabel =
                cand.score_deterministico <= 1
                  ? `${Math.round(cand.score_deterministico * 100)} / 100`
                  : `${cand.score_deterministico.toFixed(0)} / 100`;

              return (
                <article
                  key={cand.cand_id}
                  className="sg-stratum-silver rounded-[8px] border p-4 space-y-3"
                  style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="sg-tabular text-[11.5px] font-semibold text-[var(--sg-fg-muted)]">
                        {cand.cand_id}
                      </span>
                      <span className="text-[14.5px] font-semibold text-[var(--sg-fg-primary)]">
                        {profA.nome} ↔ {profB.nome}
                      </span>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className="rounded-[4px] border px-2 py-0.5 text-[11.5px] font-medium"
                        style={{
                          backgroundColor: 'var(--sg-bg-subtle)',
                          borderColor: 'var(--sg-border-default)',
                          color: 'var(--sg-brand-primary)',
                        }}
                      >
                        {ruleLabel}
                      </span>
                      <span className="sg-tabular rounded-[4px] border px-2 py-0.5 text-[11.5px] font-semibold bg-[var(--sg-bg-canvas)] border-[var(--sg-border-strong)]">
                        Escore {scoreLabel}
                      </span>
                      <SeverityBadge severity={cand.status === 'pendente' ? 'alerta' : 'info'} label={cand.status} />
                    </div>
                  </div>

                  {/* Comparação lado a lado Autor A × Autor B */}
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
                    <AuthorProfileCard label="Autor A (Candidato)" profile={profA} />
                    <AuthorProfileCard label="Autor B (Candidato)" profile={profB} />
                  </div>

                  {/* Faixa de evidências determinísticas em português claro */}
                  <div
                    className="rounded-[6px] border px-3 py-2.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[12px]"
                    style={{ backgroundColor: 'var(--sg-bg-subtle)', borderColor: 'var(--sg-border-default)' }}
                  >
                    <span className="inline-flex items-center gap-1 font-semibold text-[var(--sg-fg-primary)]">
                      <UserCheck className="w-3.5 h-3.5 text-[var(--sg-brand-accent-text)]" />
                      <span>Evidências determinísticas:</span>
                    </span>
                    {simNome !== null && (
                      <span>
                        Similaridade nominal: <strong className="sg-tabular">{simNome.toFixed(1).replace('.', ',')}%</strong>
                      </span>
                    )}
                    {spanAnos !== null && (
                      <span>
                        Amplitude temporal: <strong className="sg-tabular">{spanAnos} ano(s)</strong>
                      </span>
                    )}
                    <span>
                      Coautores em comum:{' '}
                      <strong>{coauths.length > 0 ? coauths.join(', ') : 'Nenhum'}</strong>
                    </span>
                    <span>
                      Afiliações em comum:{' '}
                      <strong>{sharedAffils.length > 0 ? sharedAffils.join(', ') : 'Nenhuma'}</strong>
                    </span>
                  </div>

                  {alertaMsg && (
                    <div
                      className="rounded-[6px] border px-3 py-2 text-[12px] flex items-start gap-2"
                      style={{
                        backgroundColor: 'var(--sg-status-warn-bg)',
                        borderColor: 'var(--sg-status-warn-border)',
                        color: 'var(--sg-status-warn-fg)',
                      }}
                    >
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{alertaMsg}</span>
                    </div>
                  )}

                  {cand.sugestao_ia && (
                    <AiSuggestionBox sourceLabel="Sugestão IA (Read-Only)" modelName="ollama-cache">
                      <div className="text-[12.5px] space-y-1">
                        {typeof (cand.sugestao_ia as any).recomendacao === 'string' && (
                          <div>
                            <strong>Recomendação consultiva:</strong> {(cand.sugestao_ia as any).recomendacao}
                          </div>
                        )}
                        {typeof (cand.sugestao_ia as any).justificativa === 'string' && (
                          <p className="leading-relaxed">{(cand.sugestao_ia as any).justificativa}</p>
                        )}
                        {!((cand.sugestao_ia as any).recomendacao || (cand.sugestao_ia as any).justificativa) && (
                          <div className="space-y-0.5">
                            {Object.entries(cand.sugestao_ia).map(([k, v]) => (
                              <div key={k}>
                                <strong className="capitalize">{k.replace(/_/g, ' ')}:</strong>{' '}
                                <span>{typeof v === 'object' ? JSON.stringify(v) : String(v)}</span>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    </AiSuggestionBox>
                  )}

                  {cand.status === 'pendente' && (
                    <div className="flex flex-wrap justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setCandModal({ cand, decision: 'rejeitado' })}
                        className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12.5px] font-semibold cursor-pointer"
                        style={{
                          borderColor: 'var(--sg-status-error-border)',
                          color: 'var(--sg-status-error-fg)',
                        }}
                      >
                        <XCircle className="w-3.5 h-3.5" />
                        <span>Rejeitar Fusão</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setCandModal({ cand, decision: 'aprovado' })}
                        className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-1.5 text-[12.5px] font-semibold text-white cursor-pointer"
                        style={{ backgroundColor: '#0F766E' }}
                      >
                        <GitMerge className="w-3.5 h-3.5" />
                        <span>Aprovar Fusão Reversível</span>
                      </button>
                    </div>
                  )}
                </article>
              );
            })
          )}
        </section>
      )}

      {/* Modal VAL-008 */}
      <ConfirmDecisionModal
        open={val008Modal !== null}
        title={val008Modal ? `Resolver conflito VAL-008 · ${val008Modal.art_id}` : ''}
        actionLabel={submitting ? 'Registrando...' : 'Confirmar Resolução VAL-008'}
        reviewerName={reviewerName}
        impactMetrics={[
          { label: 'Artigo', value: val008Modal?.art_id ?? '' },
          { label: 'ORCID', value: val008Modal?.orcid_conflitante ?? '—' },
          { label: 'Bronze', value: 'Preservado' },
        ]}
        diffBefore={
          val008Modal
            ? val008Modal.ocorrencias
                .filter((o) => o.oco_id !== selectedKeepOco[val008Modal.achado_id] && o.orcid_normalizado === val008Modal.orcid_conflitante)
                .map((o) => `Limpar orcid_normalizado de ${o.nome_original}`)
            : []
        }
        diffAfter={
          val008Modal
            ? `Manter ORCID apenas em ${
                val008Modal.ocorrencias.find((o) => o.oco_id === selectedKeepOco[val008Modal.achado_id])?.nome_original ?? ''
              }`
            : ''
        }
        defaultJustification={
          val008Modal
            ? `Titularidade do ORCID ${val008Modal.orcid_conflitante ?? ''} confirmada por verificação documental; orcid_original preservado intacto na Bronze.`
            : ''
        }
        onCancel={() => {
          if (!submitting) setVal008Modal(null);
        }}
        onConfirm={(j) => void handleConfirmVal008(j)}
      />

      {/* Modal Candidato Autoral */}
      <ConfirmDecisionModal
        open={candModal !== null}
        title={
          candModal
            ? `${candModal.decision === 'aprovado' ? 'Aprovar' : 'Rejeitar'} candidato ${candModal.cand.cand_id}`
            : ''
        }
        actionLabel={submitting ? 'Registrando...' : 'Confirmar Decisão DEC'}
        reviewerName={reviewerName}
        impactMetrics={[
          { label: 'Candidato', value: candModal?.cand.cand_id ?? '' },
          { label: 'Score', value: candModal ? candModal.cand.score_deterministico.toFixed(2) : '' },
          { label: 'Ação', value: candModal?.decision ?? '' },
        ]}
        diffBefore={candModal ? [candModal.cand.entidade_a_id, candModal.cand.entidade_b_id] : []}
        diffAfter={candModal ? `${candModal.decision} (${candModal.cand.entidade_a_id})` : ''}
        defaultJustification={
          candModal
            ? `Adjudicação humana de desambiguação autoral (${candModal.cand.regra_disparo}, escore ${candModal.cand.score_deterministico.toFixed(2)}).`
            : ''
        }
        onCancel={() => {
          if (!submitting) setCandModal(null);
        }}
        onConfirm={(j) => void handleConfirmCandidate(j)}
      />
    </div>
  );
};
