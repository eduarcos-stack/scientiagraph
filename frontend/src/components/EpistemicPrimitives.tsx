import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Info,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react';
import type { LayerStratum } from '../shared/types';

/**
 * Símbolo geométrico assimétrico fechado de 7 nós (design-system/assets/logos/01-simbolo/scientiagraph-simbolo-principal.svg)
 * + Wordmark canônico: Scientia (SemiBold Navy) + Graph (Regular Teal)
 */
export const ScientiaGraphLogo: React.FC<{
  collapsed?: boolean;
  dark?: boolean;
}> = ({ collapsed = false }) => {
  const navy = 'var(--sg-brand-primary)';
  const teal = 'var(--sg-brand-accent-text)';
  const bronze = 'var(--sg-layer-bronze-edge)';
  const gold = 'var(--sg-layer-gold-edge)';

  return (
    <div className="flex items-center gap-2.5 select-none">
      <svg
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 120 120"
        className="w-8 h-8 shrink-0"
        fill="none"
        role="img"
        aria-label="ScientiaGraph Símbolo de 7 nós"
      >
        <g strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M 36.0 29.0 Q 65.1 19.5 92.0 34.0" stroke={teal} strokeWidth="3.8" />
          <path d="M 36.0 29.0 Q 51.6 41.2 62.0 58.0" stroke={navy} strokeWidth="3.8" />
          <path d="M 92.0 34.0 Q 80.1 49.9 62.0 58.0" stroke={teal} strokeWidth="3.8" />
          <path d="M 36.0 29.0 Q 17.1 46.7 23.0 72.0" stroke={navy} strokeWidth="3.8" />
          <path d="M 36.0 29.0 Q 33.5 53.7 42.0 77.0" stroke={teal} strokeWidth="3.8" />
          <path d="M 23.0 72.0 Q 31.7 77.4 42.0 77.0" stroke={navy} strokeWidth="3.8" />
          <path d="M 42.0 77.0 Q 54.8 70.4 62.0 58.0" stroke={navy} strokeWidth="3.8" />
          <path d="M 42.0 77.0 Q 43.7 88.9 50.0 99.0" stroke={bronze} strokeWidth="3.8" />
          <path d="M 62.0 58.0 Q 77.9 69.0 87.0 86.0" stroke={bronze} strokeWidth="3.8" />
          <path d="M 92.0 34.0 Q 101.4 61.1 87.0 86.0" stroke={gold} strokeWidth="3.8" />
          <path d="M 92.0 34.0 Q 82.8 74.1 50.0 99.0" stroke={teal} strokeWidth="3.8" />
          <path d="M 50.0 99.0 Q 71.3 100.5 87.0 86.0" stroke={bronze} strokeWidth="3.8" />
        </g>
        <g>
          <circle cx="62.0" cy="58.0" r="11.2" fill={navy} />
          <circle cx="36.0" cy="29.0" r="8.6" fill={teal} />
          <circle cx="92.0" cy="34.0" r="8.6" fill={teal} />
          <circle cx="23.0" cy="72.0" r="5.2" fill={navy} />
          <circle cx="42.0" cy="77.0" r="5.4" fill={navy} />
          <circle cx="50.0" cy="99.0" r="6.2" fill={bronze} />
          <circle cx="87.0" cy="86.0" r="7.2" fill={gold} />
        </g>
      </svg>
      {!collapsed && (
        <div className="leading-tight">
          <div className="text-[17px] tracking-tight">
            <span className="font-semibold text-[var(--sg-brand-primary)]">Scientia</span>
            <span className="font-normal text-[var(--sg-brand-accent-text)]">Graph</span>
          </div>
          <div className="text-[10.5px] font-medium tracking-wide text-[var(--sg-fg-muted)]">
            PPGCI · UFES
          </div>
        </div>
      )}
    </div>
  );
};

/**
 * Semiótica Epistêmica: Ausente na fonte
 * NUNCA renderiza 0, 0% ou erro vermelho.
 */
export const AbsentField: React.FC<{
  compact?: boolean;
  className?: string;
}> = ({ compact = false, className = '' }) => (
  <span
    className={`sg-missing-in-source inline-flex items-center rounded-[4px] px-2 py-0.5 text-[12px] leading-tight whitespace-nowrap ${className}`}
    title="Campo inexistente na fonte editorial original (preservado como ausência epistêmica — nunca tratado como 0 ou erro)"
  >
    {compact ? '— Ausente' : '— Ausente na fonte'}
  </span>
);

/**
 * Semiótica Epistêmica: Validado por humano
 * Badge esmeralda com ícone check e tooltip Revisor · UTC · DEC-xxxx
 */
export const HumanValidatedBadge: React.FC<{
  revisor: string;
  utc: string;
  decId: string;
  compact?: boolean;
}> = ({ revisor, utc, decId, compact = false }) => {
  const tooltipText = `${revisor} · ${utc} · ${decId}`;
  return (
    <span
      className="group relative inline-flex items-center gap-1.5 rounded-[6px] border px-2 py-0.5 text-[11.5px] font-medium whitespace-nowrap cursor-help"
      style={{
        backgroundColor: 'var(--sg-status-ok-bg)',
        color: 'var(--sg-status-ok-fg)',
        borderColor: 'var(--sg-status-ok-border)',
      }}
      title={tooltipText}
      tabIndex={0}
      aria-label={`Validado por humano: ${tooltipText}`}
    >
      <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
      <span>{compact ? 'Validado' : 'Validado por humano'}</span>
      <span
        role="tooltip"
        className="pointer-events-none invisible opacity-0 group-hover:visible group-hover:opacity-100 group-focus-visible:visible group-focus-visible:opacity-100 transition-opacity duration-150 absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 z-40 rounded-[6px] px-2.5 py-1 text-[11px] sg-tabular whitespace-nowrap border"
        style={{
          backgroundColor: 'var(--sg-bg-surface)',
          color: 'var(--sg-fg-primary)',
          borderColor: 'var(--sg-border-strong)',
          boxShadow: 'var(--sg-shadow-popover)',
        }}
      >
        {tooltipText}
      </span>
    </span>
  );
};

/**
 * Semiótica Epistêmica: Sugestão IA / API externa (Somente leitura, borda tracejada índigo)
 */
export const AiSuggestionBox: React.FC<{
  sourceLabel?: string;
  modelName?: string;
  children: React.ReactNode;
  className?: string;
}> = ({
  sourceLabel = 'Sugestão IA',
  modelName = 'qwen2.5:3b',
  children,
  className = '',
}) => (
  <div className={`sg-ai-suggestion rounded-[8px] p-3.5 ${className}`}>
    <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
      <span className="inline-flex items-center gap-1.5 text-[11.5px] font-semibold tracking-tight">
        <Sparkles className="w-3.5 h-3.5 shrink-0" />
        <span>
          {sourceLabel} · Somente leitura · <span className="sg-tabular">{modelName}</span>
        </span>
      </span>
      <span className="text-[10.5px] uppercase tracking-wider font-semibold opacity-80">
        Não adjudicado
      </span>
    </div>
    <div className="text-[12.5px] leading-relaxed">{children}</div>
  </div>
);

/**
 * Badge de Severidade Operacional (sempre ícone + rótulo, nunca cor isolada)
 */
export const SeverityBadge: React.FC<{
  severity: 'erro' | 'alerta' | 'info';
  label: string;
  className?: string;
}> = ({ severity, label, className = '' }) => {
  const styles = {
    erro: {
      bg: 'var(--sg-status-error-bg)',
      fg: 'var(--sg-status-error-fg)',
      border: 'var(--sg-status-error-border)',
      Icon: AlertCircle,
    },
    alerta: {
      bg: 'var(--sg-status-warn-bg)',
      fg: 'var(--sg-status-warn-fg)',
      border: 'var(--sg-status-warn-border)',
      Icon: AlertTriangle,
    },
    info: {
      bg: 'var(--sg-status-info-bg)',
      fg: 'var(--sg-status-info-fg)',
      border: 'var(--sg-status-info-border)',
      Icon: Info,
    },
  }[severity];

  const Icon = styles.Icon;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-[6px] border px-2 py-0.5 text-[11.5px] font-medium whitespace-nowrap ${className}`}
      style={{
        backgroundColor: styles.bg,
        color: styles.fg,
        borderColor: styles.border,
      }}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" />
      <span>{label}</span>
    </span>
  );
};

/**
 * Etiqueta de Camada Medallion (Bronze / Silver / Gold)
 */
export const LayerTag: React.FC<{ layer: LayerStratum }> = ({ layer }) => {
  const map = {
    bronze: {
      label: 'Bronze · Observado',
      bg: 'var(--sg-layer-bronze-bg)',
      fg: 'var(--sg-layer-bronze-fg)',
      edge: 'var(--sg-layer-bronze-edge)',
    },
    silver: {
      label: 'Silver · Normalizado',
      bg: 'var(--sg-layer-silver-bg)',
      fg: 'var(--sg-layer-silver-fg)',
      edge: 'var(--sg-layer-silver-edge)',
    },
    gold: {
      label: 'Gold · Analítico',
      bg: 'var(--sg-layer-gold-bg)',
      fg: 'var(--sg-layer-gold-fg)',
      edge: 'var(--sg-layer-gold-edge)',
    },
  }[layer];

  return (
    <span
      className="inline-flex items-center rounded-[4px] px-2 py-0.5 text-[11px] font-semibold tracking-tight whitespace-nowrap"
      style={{
        backgroundColor: map.bg,
        color: map.fg,
        borderLeft: `3px solid ${map.edge}`,
      }}
    >
      {map.label}
    </span>
  );
};

export interface ConfirmDecisionModalProps {
  open: boolean;
  title: string;
  actionLabel: string;
  reviewerName: string;
  impactMetrics: { label: string; value: string }[];
  diffBefore: string[];
  diffAfter: string;
  defaultJustification?: string;
  mode?: 'approve' | 'revert';
  onCancel: () => void;
  onConfirm: (justificativa: string) => void;
}

/**
 * Modal de Fricção Proporcional ao Risco Científico (Canônico — Telas 4, 7, 9, 11)
 */
export const ConfirmDecisionModal: React.FC<ConfirmDecisionModalProps> = ({
  open,
  title,
  actionLabel,
  reviewerName,
  impactMetrics,
  diffBefore,
  diffAfter,
  defaultJustification = '',
  mode = 'approve',
  onCancel,
  onConfirm,
}) => {
  const [justificativa, setJustificativa] = useState(defaultJustification);
  const [touched, setTouched] = useState(false);

  useEffect(() => {
    if (open) {
      setJustificativa(defaultJustification);
      setTouched(false);
    }
  }, [open, defaultJustification]);

  useEffect(() => {
    if (!open) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCancel();
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [open, onCancel]);

  if (!open) return null;

  const isValid = justificativa.trim().length >= 12;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setTouched(true);
    if (!isValid) return;
    onConfirm(justificativa.trim());
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/55 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-decision-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onCancel();
      }}
    >
      <div
        className="w-full max-w-2xl rounded-[8px] border overflow-hidden"
        style={{
          backgroundColor: 'var(--sg-bg-surface)',
          borderColor: 'var(--sg-border-strong)',
          boxShadow: 'var(--sg-shadow-popover)',
        }}
      >
        {/* Header */}
        <div
          className="flex items-start justify-between gap-4 px-5 py-4 border-b"
          style={{
            backgroundColor: 'var(--sg-bg-subtle)',
            borderColor: 'var(--sg-border-default)',
          }}
        >
          <div>
            <div className="flex items-center gap-2 mb-1">
              <LayerTag layer="silver" />
              <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
                GOVERNANÇA · DECISÃO AUDITÁVEL
              </span>
            </div>
            <h2
              id="confirm-decision-title"
              className="text-[16px] font-semibold text-[var(--sg-fg-primary)]"
            >
              {title}
            </h2>
          </div>
          <button
            type="button"
            onClick={onCancel}
            className="p-1.5 rounded-[6px] text-[var(--sg-fg-muted)] hover:bg-[var(--sg-bg-hover)] hover:text-[var(--sg-fg-primary)] transition-colors"
            aria-label="Fechar modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {/* Resumo quantitativo do impacto */}
          <div className="grid grid-cols-3 gap-3">
            {impactMetrics.map((m) => (
              <div
                key={m.label}
                className="rounded-[6px] border px-3 py-2.5"
                style={{
                  backgroundColor: 'var(--sg-bg-canvas)',
                  borderColor: 'var(--sg-border-default)',
                }}
              >
                <div className="text-[11px] font-medium uppercase tracking-wider text-[var(--sg-fg-muted)]">
                  {m.label}
                </div>
                <div className="sg-tabular text-[18px] font-semibold text-[var(--sg-fg-primary)] mt-0.5">
                  {m.value}
                </div>
              </div>
            ))}
          </div>

          {/* Diff antes / depois */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div
              className="sg-stratum-bronze rounded-[6px] border p-3"
              style={{
                backgroundColor: 'var(--sg-bg-canvas)',
                borderColor: 'var(--sg-border-default)',
              }}
            >
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--sg-layer-bronze-fg)] mb-2">
                Antes · Variantes selecionadas ({diffBefore.length})
              </div>
              <ul className="space-y-1 max-h-32 overflow-y-auto text-[12.5px] text-[var(--sg-fg-secondary)]">
                {diffBefore.map((item) => (
                  <li key={item} className="flex items-start gap-1.5">
                    <span className="sg-tabular text-[var(--sg-status-error-fg)] font-semibold">−</span>
                    <span className="break-words">{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div
              className="sg-stratum-silver rounded-[6px] border p-3"
              style={{
                backgroundColor: 'var(--sg-bg-canvas)',
                borderColor: 'var(--sg-border-default)',
              }}
            >
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--sg-brand-primary)] mb-2">
                Depois · Forma canônica Silver
              </div>
              <div className="flex items-start gap-1.5 text-[13px] font-semibold text-[var(--sg-fg-primary)]">
                <span className="sg-tabular text-[var(--sg-status-ok-fg)]">+</span>
                <span>{diffAfter}</span>
              </div>
              <p className="text-[11.5px] text-[var(--sg-fg-muted)] mt-2">
                Os valores brutos originais permanecem intactos e imutáveis na camada Bronze.
              </p>
            </div>
          </div>

          {/* Revisor ativo pré-preenchido */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <label className="block text-[12px] font-medium text-[var(--sg-fg-secondary)] mb-1">
                Revisor ativo (pré-preenchido)
              </label>
              <input
                type="text"
                readOnly
                value={reviewerName}
                className="w-full rounded-[6px] border px-3 py-2 text-[13px] font-medium"
                style={{
                  backgroundColor: 'var(--sg-bg-subtle)',
                  borderColor: 'var(--sg-border-default)',
                  color: 'var(--sg-fg-primary)',
                }}
              />
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[var(--sg-fg-secondary)] mb-1">
                Timestamp previsto (UTC)
              </label>
              <input
                type="text"
                readOnly
                value={new Date().toISOString().slice(0, 19) + 'Z'}
                className="w-full rounded-[6px] border px-3 py-2 text-[12.5px] sg-tabular"
                style={{
                  backgroundColor: 'var(--sg-bg-subtle)',
                  borderColor: 'var(--sg-border-default)',
                  color: 'var(--sg-fg-muted)',
                }}
              />
            </div>
          </div>

          {/* Campo obrigatório: Justificativa metodológica */}
          <div>
            <label
              htmlFor="justificativa-metodologica"
              className="block text-[12.5px] font-semibold text-[var(--sg-fg-primary)] mb-1"
            >
              Justificativa metodológica <span style={{ color: 'var(--sg-status-error-fg)' }}>*</span>
            </label>
            <textarea
              id="justificativa-metodologica"
              rows={3}
              required
              value={justificativa}
              onChange={(e) => setJustificativa(e.target.value)}
              onBlur={() => setTouched(true)}
              placeholder="Ex.: Variantes de sigla e unidade departamental da UFES confirmadas via ROR 05sxfhd08 e protocolo do Bloco II §3.4."
              className="w-full rounded-[6px] border px-3 py-2 text-[13px] leading-relaxed"
              style={{
                backgroundColor: 'var(--sg-bg-surface)',
                borderColor:
                  touched && !isValid
                    ? 'var(--sg-status-error-border)'
                    : 'var(--sg-border-strong)',
                color: 'var(--sg-fg-primary)',
              }}
            />
            {touched && !isValid && (
              <p className="mt-1 text-[12px]" style={{ color: 'var(--sg-status-error-fg)' }}>
                Informe uma justificativa metodológica com pelo menos 12 caracteres para registrar a decisão.
              </p>
            )}
          </div>

          {/* Aviso de reversibilidade */}
          <div
            className="flex items-center gap-2.5 rounded-[6px] border px-3 py-2.5 text-[12.5px]"
            style={{
              backgroundColor: 'var(--sg-status-ok-bg)',
              borderColor: 'var(--sg-status-ok-border)',
              color: 'var(--sg-status-ok-fg)',
            }}
          >
            <ShieldCheck className="w-4 h-4 shrink-0" />
            <span>
              <strong>Ação auditável e reversível em 1 clique na Tela 9</strong> (Histórico &amp; Reversão).
            </span>
          </div>

          {/* Footer actions */}
          <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-[var(--sg-border-default)]">
            <button
              type="button"
              onClick={onCancel}
              className="rounded-[6px] border px-4 py-2 text-[13px] font-medium whitespace-nowrap transition-colors hover:bg-[var(--sg-bg-hover)]"
              style={{
                borderColor: 'var(--sg-border-strong)',
                color: 'var(--sg-fg-secondary)',
              }}
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={!isValid}
              className="rounded-[6px] px-4 py-2 text-[13px] font-semibold whitespace-nowrap transition-opacity disabled:opacity-45 cursor-pointer disabled:cursor-not-allowed"
              style={{
                backgroundColor:
                  mode === 'revert'
                    ? 'var(--sg-status-error-fg)'
                    : 'var(--sg-brand-accent-text)',
                color: 'var(--sg-bg-surface)',
              }}
            >
              {actionLabel}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

/** Skeleton loader editorial para consultas WAN/Supabase */
export const SkeletonPanel: React.FC<{ rows?: number; label?: string }> = ({
  rows = 5,
  label = 'Carregando dados auditados do banco...',
}) => (
  <div
    role="status"
    aria-label={label}
    className="rounded-[8px] border p-4 space-y-3"
    style={{
      backgroundColor: 'var(--sg-bg-surface)',
      borderColor: 'var(--sg-border-default)',
    }}
  >
    <div className="flex items-center justify-between">
      <div className="h-4 w-56 rounded bg-[var(--sg-bg-subtle)] animate-pulse" />
      <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">{label}</span>
    </div>
    <div className="space-y-2.5 pt-1">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="h-9 w-full rounded-[6px] bg-[var(--sg-bg-subtle)] animate-pulse"
          style={{ opacity: Math.max(0.35, 1 - i * 0.12) }}
        />
      ))}
    </div>
  </div>
);

/** Banner sanitizado de erro de API com botão de nova tentativa */
export const ApiErrorBanner: React.FC<{ message: string; onRetry?: () => void }> = ({
  message,
  onRetry,
}) => (
  <div
    role="alert"
    className="rounded-[8px] border px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-[13px]"
    style={{
      backgroundColor: 'var(--sg-status-error-bg)',
      borderColor: 'var(--sg-status-error-border)',
      color: 'var(--sg-status-error-fg)',
    }}
  >
    <div className="flex items-center gap-2">
      <AlertCircle className="w-4 h-4 shrink-0" />
      <span>{message}</span>
    </div>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="rounded-[6px] border px-3 py-1 text-[12px] font-semibold cursor-pointer"
        style={{
          borderColor: 'var(--sg-status-error-fg)',
          backgroundColor: 'var(--sg-bg-surface)',
          color: 'var(--sg-status-error-fg)',
        }}
      >
        Tentar novamente
      </button>
    )}
  </div>
);
