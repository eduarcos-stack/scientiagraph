import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Building2,
  ChevronDown,
  ChevronRight,
  Database,
  Download,
  FileSearch,
  History,
  KeyRound,
  Layers,
  LayoutDashboard,
  LogOut,
  Moon,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  SlidersHorizontal,
  Sun,
  Tag,
  UserCheck,
  Users,
  Wand2,
} from 'lucide-react';
import {
  decideClusterApi,
  fetchDecisions,
  fetchHealth,
  loginApi,
  revertDecisionApi,
  setApiAuthContext,
} from './lib/api';
import type {
  AuditDecisionRecord,
  BatchCurationCluster,
  HealthResponse,
  JournalCoverageRow,
} from './shared/types';
import { ApiErrorBanner, ScientiaGraphLogo, SkeletonPanel } from './components/EpistemicPrimitives';
import { QualityDashboardScreen } from './pages/QualityDashboardScreen';
import { BronzeOjsScreen } from './pages/BronzeOjsScreen';
import { ForensicExplorerScreen } from './pages/ForensicExplorerScreen';
import { AuthorsCurationScreen } from './pages/AuthorsCurationScreen';
import { InstitutionsCurationScreen } from './pages/InstitutionsCurationScreen';
import { ThematicCurationScreen } from './pages/ThematicCurationScreen';
import { PeriodizationNullScreen } from './pages/PeriodizationNullScreen';
import { BatchStudioScreen } from './pages/BatchStudioScreen';
import { NetworksGoldScreen } from './pages/NetworksGoldScreen';
import { ExportsScreen } from './pages/ExportsScreen';
import { PhasePlaceholderScreen } from './pages/PhasePlaceholders';

interface NavScreenItem {
  id: string;
  numero: string;
  shortLabel: string;
  fullTitle: string;
  phaseTitle: string;
  isAnchor: boolean;
  Icon: React.ComponentType<{ className?: string }>;
}

interface NavPhaseGroup {
  id: string;
  titulo: string;
  shortCode: string;
  items: NavScreenItem[];
}

const NAV_PHASES: NavPhaseGroup[] = [
  {
    id: 'fase-1',
    titulo: 'Fase 1 — Corpus & Auditoria',
    shortCode: 'F1',
    items: [
      {
        id: 'tela-1',
        numero: 'Tela 1',
        shortLabel: 'Dashboard',
        fullTitle: 'Dashboard de Qualidade do Corpus',
        phaseTitle: 'Fase 1 — Corpus & Auditoria',
        isAnchor: true,
        Icon: LayoutDashboard,
      },
      {
        id: 'tela-2',
        numero: 'Tela 2',
        shortLabel: 'Corpus Bronze & OJS',
        fullTitle: 'Corpus Bronze & Auditoria OJS',
        phaseTitle: 'Fase 1 — Corpus & Auditoria',
        isAnchor: false,
        Icon: Database,
      },
      {
        id: 'tela-3',
        numero: 'Tela 3',
        shortLabel: 'Explorador Forense',
        fullTitle: 'Explorador Forense',
        phaseTitle: 'Fase 1 — Corpus & Auditoria',
        isAnchor: true,
        Icon: FileSearch,
      },
    ],
  },
  {
    id: 'fase-2',
    titulo: 'Fase 2 — Curadoria Reversível',
    shortCode: 'F2',
    items: [
      {
        id: 'tela-4',
        numero: 'Tela 4',
        shortLabel: 'Autores',
        fullTitle: 'Curadoria de Autores',
        phaseTitle: 'Fase 2 — Curadoria Reversível',
        isAnchor: false,
        Icon: Users,
      },
      {
        id: 'tela-5',
        numero: 'Tela 5',
        shortLabel: 'Instituições',
        fullTitle: 'Curadoria de Instituições',
        phaseTitle: 'Fase 2 — Curadoria Reversível',
        isAnchor: false,
        Icon: Building2,
      },
      {
        id: 'tela-6',
        numero: 'Tela 6',
        shortLabel: 'Temática',
        fullTitle: 'Curadoria Temática',
        phaseTitle: 'Fase 2 — Curadoria Reversível',
        isAnchor: false,
        Icon: Tag,
      },
      {
        id: 'tela-11',
        numero: 'Tela 11',
        shortLabel: 'Estúdio em Lote',
        fullTitle: 'Estúdio em Lote & APIs',
        phaseTitle: 'Fase 2 — Curadoria Reversível',
        isAnchor: true,
        Icon: Wand2,
      },
    ],
  },
  {
    id: 'fase-3',
    titulo: 'Fase 3 — Redes & Análise Gold',
    shortCode: 'F3',
    items: [
      {
        id: 'tela-7',
        numero: 'Tela 7',
        shortLabel: 'Periodização & Nulo',
        fullTitle: 'Periodização & Modelo Nulo',
        phaseTitle: 'Fase 3 — Redes & Análise Gold',
        isAnchor: false,
        Icon: SlidersHorizontal,
      },
      {
        id: 'tela-8',
        numero: 'Tela 8',
        shortLabel: 'Redes & Jaccard',
        fullTitle: 'Redes, Jaccard & Abdutivo',
        phaseTitle: 'Fase 3 — Redes & Análise Gold',
        isAnchor: true,
        Icon: Network,
      },
    ],
  },
  {
    id: 'fase-4',
    titulo: 'Fase 4 — Governança & Exportação',
    shortCode: 'F4',
    items: [
      {
        id: 'tela-9',
        numero: 'Tela 9',
        shortLabel: 'Histórico & Reversão',
        fullTitle: 'Histórico & Reversão',
        phaseTitle: 'Fase 4 — Governança & Exportação',
        isAnchor: false,
        Icon: History,
      },
      {
        id: 'tela-10',
        numero: 'Tela 10',
        shortLabel: 'Exportação',
        fullTitle: 'Exportação Científica',
        phaseTitle: 'Fase 4 — Governança & Exportação',
        isAnchor: false,
        Icon: Download,
      },
    ],
  },
];

const ALL_NAV_ITEMS = NAV_PHASES.flatMap((p) => p.items);
const REVIEWER_STORAGE_KEY = 'sg_active_reviewer';
const TOKEN_STORAGE_KEY = 'sg_session_token';

export default function App() {
  const [activeScreenId, setActiveScreenId] = useState<string>('tela-1');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [darkMode, setDarkMode] = useState(false);

  // Saúde da API + Autenticação Modo B
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState<string | null>(null);

  const [reviewerName, setReviewerName] = useState<string>(() => {
    try {
      return localStorage.getItem(REVIEWER_STORAGE_KEY) || 'Eduardo';
    } catch {
      return 'Eduardo';
    }
  });
  const [sessionToken, setSessionToken] = useState<string | null>(() => {
    try {
      return sessionStorage.getItem(TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  });
  const [loginReviewerInput, setLoginReviewerInput] = useState(reviewerName);
  const [loginPasswordInput, setLoginPasswordInput] = useState('');
  const [loginError, setLoginError] = useState<string | null>(null);
  const [loginLoading, setLoginLoading] = useState(false);

  // Contexto analítico (TopBar -> Tela 8)
  const [contextMenuOpen, setContextMenuOpen] = useState(false);
  const [schemeLabel, setSchemeLabel] = useState<'P1–P5' | 'T1–T4' | 'Q1–Q2'>('P1–P5');
  const [subsetLabel, setSubsetLabel] = useState<'17 periódicos' | '6 estritos'>('17 periódicos');
  const [authorshipLabel, setAuthorshipLabel] = useState<'Todos' | '1º Autor'>('Todos');

  // Filtros e contadores compartilhados entre telas
  const [forensicJournalFilter, setForensicJournalFilter] = useState<string>('ALL');
  const [ojsAuditPerId, setOjsAuditPerId] = useState<string>('');
  const [journalsSummary, setJournalsSummary] = useState<JournalCoverageRow[]>([]);
  const [totalVal008Count, setTotalVal008Count] = useState<number>(0);
  const [pendingClustersCount, setPendingClustersCount] = useState<number>(0);
  const [decisions, setDecisions] = useState<AuditDecisionRecord[]>([]);
  const [clusterReloadNonce, setClusterReloadNonce] = useState<number>(0);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  // Sincroniza tema editorial light/dark
  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      root.setAttribute('data-theme', 'dark');
    } else {
      root.classList.remove('dark');
      root.setAttribute('data-theme', 'light');
    }
  }, [darkMode]);

  // Sincroniza headers do cliente API
  useEffect(() => {
    setApiAuthContext(sessionToken, reviewerName);
  }, [sessionToken, reviewerName]);

  const loadHealth = useCallback(async () => {
    setHealthLoading(true);
    setHealthError(null);
    try {
      const h = await fetchHealth();
      setHealth(h);
    } catch (err) {
      setHealthError(
        err instanceof Error
          ? err.message
          : 'Não foi possível conectar à API FastAPI em /api/v1/health.'
      );
    } finally {
      setHealthLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadHealth();
  }, [loadHealth]);

  const isAuthenticated = Boolean(health && (!health.auth_required || sessionToken));

  const loadDecisions = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const list = await fetchDecisions(150);
      setDecisions(list);
    } catch {
      // erro silencioso no carregamento secundário; Tela 9 exibirá lista vazia até nova tentativa
    }
  }, [isAuthenticated]);

  useEffect(() => {
    void loadDecisions();
  }, [loadDecisions]);

  const activeNavItem = useMemo(
    () => ALL_NAV_ITEMS.find((i) => i.id === activeScreenId) ?? ALL_NAV_ITEMS[0],
    [activeScreenId]
  );

  const showToast = (msg: string) => {
    setToastMessage(msg);
    window.setTimeout(() => {
      setToastMessage((prev) => (prev === msg ? null : prev));
    }, 5000);
  };

  const handleLoginSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError(null);
    const cleanReviewer = loginReviewerInput.trim();
    if (cleanReviewer.length < 2) {
      setLoginError('Informe o nome do revisor (mínimo 2 caracteres).');
      return;
    }
    setLoginLoading(true);
    try {
      const res = await loginApi(cleanReviewer, loginPasswordInput);
      setSessionToken(res.token);
      setReviewerName(res.reviewer);
      setApiAuthContext(res.token, res.reviewer);
      try {
        sessionStorage.setItem(TOKEN_STORAGE_KEY, res.token);
        localStorage.setItem(REVIEWER_STORAGE_KEY, res.reviewer);
      } catch {
        // storage bloqueado em modo privado
      }
      setLoginPasswordInput('');
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : 'Credenciais inválidas.');
    } finally {
      setLoginLoading(false);
    }
  };

  const handleLogout = () => {
    setSessionToken(null);
    setApiAuthContext(null, reviewerName);
    try {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch {
      // noop
    }
  };

  const handleSummaryLoaded = useCallback(
    (val008Total: number, journals: JournalCoverageRow[]) => {
      setTotalVal008Count(val008Total);
      setJournalsSummary(journals);
    },
    []
  );

  const handleOpenForensicForJournal = (sigla: string) => {
    setForensicJournalFilter(sigla);
    setActiveScreenId('tela-3');
  };

  const handleInspectJournalOjs = (perId: string) => {
    setOjsAuditPerId(perId);
    setActiveScreenId('tela-2');
  };

  const handleApproveCluster = async (
    cluster: BatchCurationCluster,
    selectedVariantIds: string[],
    _selectedVariantLabels: string[],
    justificativa: string,
    _impactSummary: string
  ) => {
    const res = await decideClusterApi(cluster.cluster_id, {
      tipo: cluster.tipo,
      canonical_id: cluster.canonico_id,
      selected_variant_ids: selectedVariantIds,
      canonical_label: cluster.canonico_proposto,
      reviewer: reviewerName,
      justification: justificativa,
    });
    showToast(`${res.dec_id} registrada com sucesso — ${res.message}`);
    await loadDecisions();
    return { dec_id: res.dec_id, utc: res.utc };
  };

  const handleRevertDecision = async (decId: string, justificativa: string) => {
    try {
      const res = await revertDecisionApi(decId, reviewerName, justificativa);
      showToast(`${decId} revertida integralmente (${res.dec_id}); Camada Silver restaurada.`);
      setClusterReloadNonce((n) => n + 1);
      await loadDecisions();
    } catch (err) {
      showToast(err instanceof Error ? `Falha ao reverter: ${err.message}` : 'Falha ao reverter decisão.');
    }
  };

  // Tela inicial de diagnóstico de conexão
  if (healthLoading) {
    return (
      <div
        className="min-h-screen flex items-center justify-center p-6"
        style={{ backgroundColor: 'var(--sg-bg-canvas)', color: 'var(--sg-fg-primary)' }}
      >
        <div className="max-w-md w-full space-y-4">
          <div className="flex justify-center">
            <ScientiaGraphLogo dark={darkMode} />
          </div>
          <SkeletonPanel rows={3} label="Conectando à API ScientiaGraph (/api/v1/health)..." />
        </div>
      </div>
    );
  }

  if (healthError || !health) {
    return (
      <div
        className="min-h-screen flex items-center justify-center p-6"
        style={{ backgroundColor: 'var(--sg-bg-canvas)', color: 'var(--sg-fg-primary)' }}
      >
        <div className="max-w-lg w-full space-y-4">
          <div className="flex justify-center">
            <ScientiaGraphLogo dark={darkMode} />
          </div>
          <ApiErrorBanner
            message={healthError ?? 'Backend FastAPI indisponível em /api/v1/health.'}
            onRetry={() => void loadHealth()}
          />
          <p className="text-[12px] text-center text-[var(--sg-fg-muted)]">
            Inicie a API local com <span className="sg-tabular">uvicorn scientiagraph.api.main:app --reload --port 8000</span>.
          </p>
        </div>
      </div>
    );
  }

  // Gate obrigatório de login no Modo B (quando SCIENTIAGRAPH_APP_PASSWORD está configurado)
  if (health.auth_required && !sessionToken) {
    return (
      <div
        className="min-h-screen flex items-center justify-center p-6"
        style={{ backgroundColor: 'var(--sg-bg-canvas)', color: 'var(--sg-fg-primary)' }}
      >
        <div
          className="max-w-md w-full rounded-[8px] border p-6 space-y-5"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-strong)',
            boxShadow: 'var(--sg-shadow-popover)',
          }}
        >
          <div className="space-y-2">
            <ScientiaGraphLogo dark={darkMode} />
            <p className="text-[12.5px] text-[var(--sg-fg-secondary)]">
              Acesso protegido (Modo B · {health.backend === 'postgres' ? 'Supabase PostgreSQL' : 'SQLite'}). Informe seu nome de revisor para rastreabilidade das decisões <span className="sg-tabular">DEC-xxxx</span> e a senha do grupo.
            </p>
          </div>

          <form onSubmit={(e) => void handleLoginSubmit(e)} className="space-y-3.5">
            <div>
              <label
                htmlFor="sg-login-reviewer"
                className="block text-[12px] font-semibold text-[var(--sg-fg-primary)] mb-1"
              >
                Nome do Revisor (registrado no log de auditoria)
              </label>
              <input
                id="sg-login-reviewer"
                type="text"
                required
                value={loginReviewerInput}
                onChange={(e) => setLoginReviewerInput(e.target.value)}
                placeholder="Ex.: Eduardo"
                className="w-full rounded-[6px] border px-3 py-2 text-[13px]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-strong)',
                  color: 'var(--sg-fg-primary)',
                }}
              />
            </div>

            <div>
              <label
                htmlFor="sg-login-password"
                className="block text-[12px] font-semibold text-[var(--sg-fg-primary)] mb-1"
              >
                Senha do Grupo
              </label>
              <input
                id="sg-login-password"
                type="password"
                required
                value={loginPasswordInput}
                onChange={(e) => setLoginPasswordInput(e.target.value)}
                placeholder="••••••••••••"
                className="w-full rounded-[6px] border px-3 py-2 text-[13px]"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-strong)',
                  color: 'var(--sg-fg-primary)',
                }}
              />
            </div>

            {loginError && (
              <div
                role="alert"
                className="rounded-[6px] border px-3 py-2 text-[12px] font-medium"
                style={{
                  backgroundColor: 'var(--sg-status-error-bg)',
                  borderColor: 'var(--sg-status-error-border)',
                  color: 'var(--sg-status-error-fg)',
                }}
              >
                {loginError}
              </div>
            )}

            <button
              type="submit"
              disabled={loginLoading}
              className="w-full inline-flex items-center justify-center gap-2 rounded-[6px] px-4 py-2 text-[13px] font-semibold text-white cursor-pointer disabled:opacity-50"
              style={{ backgroundColor: 'var(--sg-brand-primary)' }}
            >
              <KeyRound className="w-4 h-4" />
              <span>{loginLoading ? 'Autenticando...' : 'Entrar no ScientiaGraph'}</span>
            </button>
          </form>
        </div>
      </div>
    );
  }

  const backendBadgeLabel =
    health.backend === 'postgres' ? 'Modo B · Supabase' : 'Modo A · SQLite Local';

  return (
    <div
      className="min-h-screen flex"
      style={{
        backgroundColor: 'var(--sg-bg-canvas)',
        color: 'var(--sg-fg-primary)',
      }}
    >
      {/* Sidebar esquerda colapsável */}
      <aside
        aria-label="Navegação das 4 Fases Científicas"
        className="fixed inset-y-0 left-0 z-30 flex flex-col border-r transition-[width] duration-200"
        style={{
          width: sidebarCollapsed ? '64px' : '240px',
          backgroundColor: 'var(--sg-bg-surface)',
          borderColor: 'var(--sg-border-default)',
        }}
      >
        <div
          className="h-[52px] px-3 flex items-center justify-between border-b shrink-0"
          style={{ borderColor: 'var(--sg-border-default)' }}
        >
          <button
            type="button"
            onClick={() => setActiveScreenId('tela-1')}
            className="text-left cursor-pointer focus-visible:rounded-[6px]"
            aria-label="Ir para o Dashboard ScientiaGraph"
          >
            <ScientiaGraphLogo collapsed={sidebarCollapsed} dark={darkMode} />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-4">
          {NAV_PHASES.map((phase) => (
            <div key={phase.id}>
              {!sidebarCollapsed ? (
                <div className="px-2.5 mb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)]">
                  {phase.titulo}
                </div>
              ) : (
                <div
                  className="text-center mb-1.5 sg-tabular text-[10px] font-semibold text-[var(--sg-fg-muted)]"
                  title={phase.titulo}
                >
                  {phase.shortCode}
                </div>
              )}

              <ul className="space-y-0.5">
                {phase.items.map((item) => {
                  const active = activeScreenId === item.id;
                  const Icon = item.Icon;

                  const badgeValue =
                    item.id === 'tela-1'
                      ? totalVal008Count
                      : item.id === 'tela-11'
                      ? pendingClustersCount
                      : item.id === 'tela-9'
                      ? decisions.filter((d) => d.status === 'ativa').length
                      : null;

                  return (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => setActiveScreenId(item.id)}
                        title={
                          sidebarCollapsed
                            ? `${item.numero}: ${item.fullTitle}`
                            : undefined
                        }
                        className={`w-full flex items-center gap-2.5 rounded-[6px] px-2.5 py-2 text-[13px] transition-colors cursor-pointer ${
                          sidebarCollapsed ? 'justify-center' : 'justify-between'
                        }`}
                        style={{
                          backgroundColor: active
                            ? 'var(--sg-bg-selected)'
                            : 'transparent',
                          color: active
                            ? 'var(--sg-brand-primary)'
                            : 'var(--sg-fg-secondary)',
                          fontWeight: active ? 600 : 500,
                          borderLeft: active
                            ? '3px solid var(--sg-brand-accent-graphic)'
                            : '3px solid transparent',
                        }}
                      >
                        <span className="flex items-center gap-2.5 min-w-0">
                          <Icon className="w-4 h-4 shrink-0" />
                          {!sidebarCollapsed && (
                            <span className="truncate">
                              <span className="sg-tabular text-[11px] opacity-70 mr-1">
                                {item.numero.replace('Tela ', 'T')}
                              </span>
                              {item.shortLabel}
                            </span>
                          )}
                        </span>

                        {!sidebarCollapsed && badgeValue !== null && badgeValue > 0 && (
                          <span
                            className="sg-tabular text-[10.5px] font-semibold px-1.5 py-0.5 rounded-[4px] shrink-0"
                            style={{
                              backgroundColor:
                                item.id === 'tela-1'
                                  ? 'var(--sg-status-error-bg)'
                                  : 'var(--sg-bg-subtle)',
                              color:
                                item.id === 'tela-1'
                                  ? 'var(--sg-status-error-fg)'
                                  : 'var(--sg-fg-secondary)',
                            }}
                          >
                            {badgeValue}
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>

        <div
          className="p-2 border-t shrink-0"
          style={{ borderColor: 'var(--sg-border-default)' }}
        >
          <button
            type="button"
            onClick={() => setSidebarCollapsed((c) => !c)}
            className="w-full flex items-center justify-center gap-2 rounded-[6px] py-1.5 px-2 text-[12px] font-medium text-[var(--sg-fg-muted)] hover:bg-[var(--sg-bg-hover)] hover:text-[var(--sg-fg-primary)] transition-colors cursor-pointer"
            aria-label={sidebarCollapsed ? 'Expandir barra lateral' : 'Recolher barra lateral'}
          >
            {sidebarCollapsed ? (
              <PanelLeftOpen className="w-4 h-4" />
            ) : (
              <>
                <PanelLeftClose className="w-4 h-4" />
                <span>Recolher menu</span>
              </>
            )}
          </button>
        </div>
      </aside>

      {/* Coluna principal */}
      <div
        className="flex-1 flex flex-col min-w-0 transition-[margin-left] duration-200"
        style={{ marginLeft: sidebarCollapsed ? '64px' : '240px' }}
      >
        <header
          className="sticky top-0 z-20 h-[52px] px-5 border-b flex items-center justify-between gap-3 shrink-0"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-default)',
          }}
        >
          {/* Esquerda: Breadcrumb */}
          <div className="flex items-center gap-1.5 min-w-0 text-[13px]">
            <span className="text-[var(--sg-fg-muted)] truncate hidden md:inline">
              {activeNavItem.phaseTitle}
            </span>
            <ChevronRight className="w-3.5 h-3.5 text-[var(--sg-fg-muted)] shrink-0 hidden md:inline" />
            <span className="font-semibold text-[var(--sg-fg-primary)] truncate">
              {activeNavItem.numero} · {activeNavItem.fullTitle}
            </span>
          </div>

          {/* Centro: Pílula de Contexto Analítico Ativo */}
          <div className="relative hidden lg:block">
            <button
              type="button"
              onClick={() => setContextMenuOpen((o) => !o)}
              aria-expanded={contextMenuOpen}
              className="inline-flex items-center gap-2 rounded-full border px-3.5 py-1 text-[12px] font-medium whitespace-nowrap transition-colors hover:bg-[var(--sg-bg-hover)] cursor-pointer"
              style={{
                backgroundColor: 'var(--sg-bg-subtle)',
                borderColor: 'var(--sg-border-strong)',
                color: 'var(--sg-fg-primary)',
              }}
            >
              <Layers className="w-3.5 h-3.5 text-[var(--sg-brand-accent-text)] shrink-0" />
              <span>
                Esquema: <strong className="sg-tabular">{schemeLabel}</strong> · Recorte:{' '}
                <strong>{subsetLabel}</strong> · Autoria: <strong>{authorshipLabel}</strong>
              </span>
              <ChevronDown className="w-3.5 h-3.5 text-[var(--sg-fg-muted)]" />
            </button>

            {contextMenuOpen && (
              <div
                className="absolute left-1/2 -translate-x-1/2 mt-2 w-80 rounded-[8px] border p-3.5 z-40 space-y-3"
                style={{
                  backgroundColor: 'var(--sg-bg-surface)',
                  borderColor: 'var(--sg-border-strong)',
                  boxShadow: 'var(--sg-shadow-popover)',
                }}
              >
                <div className="text-[11.5px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)]">
                  Contexto Analítico Ativo (propagado à Tela 8)
                </div>

                <div className="space-y-1">
                  <div className="text-[12px] font-medium text-[var(--sg-fg-secondary)]">
                    Esquema de periodização
                  </div>
                  <div className="grid grid-cols-3 gap-1.5">
                    {(['P1–P5', 'T1–T4', 'Q1–Q2'] as const).map((opt) => (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => setSchemeLabel(opt)}
                        className="sg-tabular rounded-[6px] border py-1 text-[12px] font-semibold cursor-pointer"
                        style={{
                          backgroundColor:
                            schemeLabel === opt ? 'var(--sg-brand-primary)' : 'var(--sg-bg-canvas)',
                          color: schemeLabel === opt ? '#FFFFFF' : 'var(--sg-fg-secondary)',
                          borderColor:
                            schemeLabel === opt
                              ? 'var(--sg-brand-primary)'
                              : 'var(--sg-border-default)',
                        }}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="space-y-1">
                  <div className="text-[12px] font-medium text-[var(--sg-fg-secondary)]">
                    Recorte do corpus (DIV-M7)
                  </div>
                  <div className="grid grid-cols-2 gap-1.5">
                    {(['17 periódicos', '6 estritos'] as const).map((opt) => (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => setSubsetLabel(opt)}
                        className="rounded-[6px] border py-1 text-[12px] font-medium cursor-pointer"
                        style={{
                          backgroundColor:
                            subsetLabel === opt ? 'var(--sg-brand-primary)' : 'var(--sg-bg-canvas)',
                          color: subsetLabel === opt ? '#FFFFFF' : 'var(--sg-fg-secondary)',
                          borderColor:
                            subsetLabel === opt
                              ? 'var(--sg-brand-primary)'
                              : 'var(--sg-border-default)',
                        }}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="space-y-1">
                  <div className="text-[12px] font-medium text-[var(--sg-fg-secondary)]">
                    Escopo de autoria
                  </div>
                  <div className="grid grid-cols-2 gap-1.5">
                    {(['Todos', '1º Autor'] as const).map((opt) => (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => setAuthorshipLabel(opt)}
                        className="rounded-[6px] border py-1 text-[12px] font-medium cursor-pointer"
                        style={{
                          backgroundColor:
                            authorshipLabel === opt
                              ? 'var(--sg-brand-primary)'
                              : 'var(--sg-bg-canvas)',
                          color: authorshipLabel === opt ? '#FFFFFF' : 'var(--sg-fg-secondary)',
                          borderColor:
                            authorshipLabel === opt
                              ? 'var(--sg-brand-primary)'
                              : 'var(--sg-border-default)',
                        }}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="pt-1 flex justify-end">
                  <button
                    type="button"
                    onClick={() => setContextMenuOpen(false)}
                    className="text-[12px] font-semibold text-[var(--sg-brand-accent-text)] hover:underline cursor-pointer"
                  >
                    Aplicar contexto
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Direita: Backend dinâmico, tema, revisor */}
          <div className="flex items-center gap-2 shrink-0">
            <span
              className="hidden sm:inline-flex items-center gap-1.5 rounded-[6px] border px-2.5 py-1 text-[11.5px] font-medium whitespace-nowrap"
              style={{
                backgroundColor: 'var(--sg-bg-subtle)',
                borderColor: 'var(--sg-border-default)',
                color: 'var(--sg-brand-accent-text)',
              }}
            >
              <Database className="w-3.5 h-3.5" />
              <span>{backendBadgeLabel}</span>
            </span>

            <button
              type="button"
              onClick={() => setDarkMode((d) => !d)}
              className="inline-flex items-center justify-center w-8 h-8 rounded-[6px] border text-[var(--sg-fg-secondary)] hover:bg-[var(--sg-bg-hover)] hover:text-[var(--sg-fg-primary)] transition-colors cursor-pointer"
              style={{
                backgroundColor: 'var(--sg-bg-canvas)',
                borderColor: 'var(--sg-border-default)',
              }}
              aria-label={darkMode ? 'Ativar Light Mode Editorial' : 'Ativar Dark Mode Suave'}
              title={darkMode ? 'Alternar para Light Mode Editorial' : 'Alternar para Dark Mode Suave'}
            >
              {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            <span
              className="inline-flex items-center gap-1.5 rounded-[6px] border px-2.5 py-1 text-[12px] font-medium whitespace-nowrap"
              style={{
                backgroundColor: 'var(--sg-bg-canvas)',
                borderColor: 'var(--sg-border-strong)',
                color: 'var(--sg-fg-primary)',
              }}
            >
              <UserCheck className="w-3.5 h-3.5 text-[var(--sg-brand-primary)]" />
              <span>
                Revisor ativo: <strong>{reviewerName}</strong>
              </span>
            </span>

            {health.auth_required && sessionToken && (
              <button
                type="button"
                onClick={handleLogout}
                title="Encerrar sessão Modo B"
                aria-label="Encerrar sessão"
                className="inline-flex items-center justify-center w-8 h-8 rounded-[6px] border text-[var(--sg-fg-secondary)] hover:bg-[var(--sg-bg-hover)] cursor-pointer"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-default)',
                }}
              >
                <LogOut className="w-4 h-4" />
              </button>
            )}
          </div>
        </header>

        {/* Toast discreto */}
        {toastMessage && (
          <div
            role="status"
            className="mx-6 mt-4 rounded-[6px] border px-4 py-2.5 text-[13px] font-medium flex items-center justify-between gap-3"
            style={{
              backgroundColor: 'var(--sg-status-ok-bg)',
              borderColor: 'var(--sg-status-ok-border)',
              color: 'var(--sg-status-ok-fg)',
            }}
          >
            <span>{toastMessage}</span>
            <button
              type="button"
              onClick={() => setToastMessage(null)}
              className="text-[12px] underline cursor-pointer"
            >
              Fechar
            </button>
          </div>
        )}

        {/* Viewport principal */}
        <main className="flex-1 px-6 py-5 max-w-[1680px] w-full mx-auto">
          {activeScreenId === 'tela-1' && (
            <QualityDashboardScreen
              onOpenForensicForJournal={handleOpenForensicForJournal}
              onInspectJournalOjs={handleInspectJournalOjs}
              onNavigateScreen={setActiveScreenId}
              onSummaryLoaded={handleSummaryLoaded}
            />
          )}

          {activeScreenId === 'tela-2' && (
            <BronzeOjsScreen
              initialPerId={ojsAuditPerId}
              onOpenForensicForJournal={handleOpenForensicForJournal}
            />
          )}

          {activeScreenId === 'tela-3' && (
            <ForensicExplorerScreen
              initialJournalFilter={forensicJournalFilter}
              journals={journalsSummary}
            />
          )}

          {activeScreenId === 'tela-4' && (
            <AuthorsCurationScreen
              reviewerName={reviewerName}
              onDecisionRecorded={(msg) => {
                showToast(msg);
                void loadDecisions();
              }}
              onNavigateToHistory={() => setActiveScreenId('tela-9')}
            />
          )}

          {activeScreenId === 'tela-5' && (
            <InstitutionsCurationScreen
              reviewerName={reviewerName}
              onDecisionRecorded={(msg) => {
                showToast(msg);
                void loadDecisions();
              }}
              onNavigateBatchStudio={() => setActiveScreenId('tela-11')}
            />
          )}

          {activeScreenId === 'tela-6' && (
            <ThematicCurationScreen
              reviewerName={reviewerName}
              onDecisionRecorded={(msg) => {
                showToast(msg);
                void loadDecisions();
              }}
              onNavigateBatchStudio={() => setActiveScreenId('tela-11')}
            />
          )}

          {activeScreenId === 'tela-7' && (
            <PeriodizationNullScreen
              reviewerName={reviewerName}
              onGoldUpdated={(msg) => showToast(msg)}
              onNavigateNetworks={() => setActiveScreenId('tela-8')}
            />
          )}

          {activeScreenId === 'tela-8' && (
            <NetworksGoldScreen
              activeSchemeLabel={schemeLabel}
              activeSubsetLabel={subsetLabel}
              darkMode={darkMode}
            />
          )}

          {activeScreenId === 'tela-9' && (
            <PhasePlaceholderScreen
              screenId="tela-9"
              decisions={decisions}
              reviewerName={reviewerName}
              onRevertDecision={(decId, just) => {
                void handleRevertDecision(decId, just);
              }}
              onNavigateScreen={setActiveScreenId}
            />
          )}

          {activeScreenId === 'tela-10' && (
            <ExportsScreen onNavigateNetworks={() => setActiveScreenId('tela-8')} />
          )}

          {activeScreenId === 'tela-11' && (
            <BatchStudioScreen
              reviewerName={reviewerName}
              reloadNonce={clusterReloadNonce}
              onApproveCluster={handleApproveCluster}
              onPendingCountChange={setPendingClustersCount}
              onNavigateToHistory={() => setActiveScreenId('tela-9')}
            />
          )}
        </main>
      </div>
    </div>
  );
}
