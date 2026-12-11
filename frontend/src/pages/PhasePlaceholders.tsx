import React, { useState } from 'react';
import {
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react';
import type { AuditDecisionRecord, LayerStratum } from '../shared/types';
import {
  ConfirmDecisionModal,
  HumanValidatedBadge,
  LayerTag,
  SeverityBadge,
} from '../components/EpistemicPrimitives';

export interface PlaceholderContractSpec {
  id: string;
  numero: string;
  titulo: string;
  fase: string;
  camada: LayerStratum;
  resumo: string;
  componentes_canonicos: string[];
  entradas: string[];
  saidas: string[];
  regras_governanca: string[];
  tela_ancora_relacionada: { id: string; label: string };
}

export const PLACEHOLDER_CONTRACTS: Record<string, PlaceholderContractSpec> = {
  'tela-2': {
    id: 'tela-2',
    numero: 'Tela 2',
    titulo: 'Corpus Bronze & Auditoria OJS / OAI-PMH',
    fase: 'Fase 1 — Corpus & Auditoria',
    camada: 'bronze',
    resumo:
      'Ingestão idempotente de planilhas XLSX/CSV/ZIP dos 17 periódicos, verificação de hash SHA-256 e auditoria ao vivo contra portais OJS (/issue/archive) e endpoints OAI-PMH.',
    componentes_canonicos: ['IngestionDropzone', 'OjsLiveAuditorTable', 'ProvenanceDrawer'],
    entradas: [
      'Planilhas XLSX/CSV e pacotes ZIP do corpus BRAPCI/OAI (2015–2025)',
      'Registro canônico de 17 periódicos (ISSN, URL OJS, endpoint OAI-PMH)',
      'Mapeamento declarativo de colunas (config/column_mappings.yaml)',
    ],
    saidas: [
      'Registros imutáveis na camada Bronze com assinatura SHA-256 por linha',
      'Relatório de discrepâncias entre fascículos OJS e volume coletado (DIV-M3, DIV-M4, DIV-M5)',
      'Log de cobertura temporal ano a ano (2015–2025)',
    ],
    regras_governanca: [
      'VAL-001, VAL-002 e VAL-003 executadas na ingestão sem sobrescrever valores originais.',
      'Reexecução sobre o mesmo arquivo é estritamente idempotente (zero duplicatas).',
      'Ausências no portal OJS permanecem registradas como "— Ausente na fonte".',
    ],
    tela_ancora_relacionada: { id: 'tela-3', label: 'Explorar registros na Tela 3 (Forense)' },
  },
  'tela-4': {
    id: 'tela-4',
    numero: 'Tela 4',
    titulo: 'Curadoria de Autores & Resolução VAL-008',
    fase: 'Fase 2 — Curadoria Reversível',
    camada: 'silver',
    resumo:
      'Desambiguação nominal de 17.320 autorias, fila prioritária dos 12 conflitos críticos VAL-008 (mesmo ORCID associado a nomes divergentes) e fusão reversível de autores canônicos (AUT-xxxx).',
    componentes_canonicos: ['AuthorConflictQueue', 'ProvenanceDrawer', 'ConfirmDecisionModal'],
    entradas: [
      'Autorias normalizadas Silver e identificadores ORCID validados (ISO-7064)',
      'Alertas VAL-008 abertos (12 conflitos bloqueantes)',
      'Consultas consultivas somente leitura à API pública ORCID e OpenAlex',
    ],
    saidas: [
      'Entidades canônicas AUT-xxxx com vínculo auditável de todas as variantes',
      'Decisões DEC-xxxx com justificativa metodológica obrigatória',
      'Atualização da tabela de presença autor × periódico para a camada Gold',
    ],
    regras_governanca: [
      'Conflitos VAL-008 jamais são fundidos automaticamente — exigem adjudicação humana.',
      'Toda fusão ou cisão de autor abre ConfirmDecisionModal com diff antes/depois.',
      'Reversão integral garantida em 1 clique na Tela 9.',
    ],
    tela_ancora_relacionada: { id: 'tela-11', label: 'Abrir Estúdio em Lote (Tela 11)' },
  },
  'tela-5': {
    id: 'tela-5',
    numero: 'Tela 5',
    titulo: 'Curadoria de Instituições & Endogenia',
    fase: 'Fase 2 — Curadoria Reversível',
    camada: 'silver',
    resumo:
      'Normalização individual de afiliações institucionais, vínculo ao catálogo ROR (Research Organization Registry) e monitoramento de endogenia editorial com ressalvas acopladas para cobertura < 50%.',
    componentes_canonicos: ['InstitutionAuthorityTable', 'AiSuggestionBox (ROR)', 'ConfirmDecisionModal'],
    entradas: [
      'Strings brutas de afiliação preservadas na camada Bronze',
      'Consultas somente leitura à API ROR (ex.: UFES ror.org/05sxfhd08)',
      'Sinalizadores VAL-007 de cobertura institucional < 50% (EMQ, RACB, RBBD)',
    ],
    saidas: [
      'Tabela de autoridades institucionais com UF, região e identificador ROR',
      'Indicadores de endogenia institucional por periódico com selo de ressalva quando aplicável',
    ],
    regras_governanca: [
      'Afiliações ausentes (ex.: Em Questão — 27,39%) nunca entram no denominador como zero.',
      'Vínculos ROR externos são exibidos em borda tracejada índigo até aprovação humana.',
    ],
    tela_ancora_relacionada: { id: 'tela-11', label: 'Fundir clusters institucionais na Tela 11' },
  },
  'tela-6': {
    id: 'tela-6',
    numero: 'Tela 6',
    titulo: 'Curadoria Temática & Vocabulário Controlado',
    fase: 'Fase 2 — Curadoria Reversível',
    camada: 'silver',
    resumo:
      'Harmonização multilíngue (PT/EN/ES) de palavras-chave dos 7.207 artigos, alinhamento ao Tesauro Brasileiro de Ciência da Informação (TBCI) e assistência consultiva via Ollama (qwen2.5:3b).',
    componentes_canonicos: ['KeywordAuthorityMatrix', 'AiSuggestionBox (Ollama)', 'ConfirmDecisionModal'],
    entradas: [
      'Palavras-chave observadas na fonte e equivalentes de tradução',
      'Conceitos consultivos do TBCI e OpenAlex (somente leitura)',
    ],
    saidas: [
      'Dicionário de termos canônicos para coocorrência temática Gold',
      'Mapeamento reversível preservando termos brutos originais na camada Bronze',
    ],
    regras_governanca: [
      'Sugestões do modelo qwen2.5:3b são estritamente consultivas e visualmente isoladas.',
      'Artigos sem palavras-chave na fonte permanecem marcados como "— Ausente na fonte".',
    ],
    tela_ancora_relacionada: { id: 'tela-11', label: 'Revisar clusters de palavras-chave na Tela 11' },
  },
  'tela-7': {
    id: 'tela-7',
    numero: 'Tela 7',
    titulo: 'Periodização, Recortes & Modelo Nulo',
    fase: 'Fase 3 — Redes & Análise Gold',
    camada: 'gold',
    resumo:
      'Configuração dos esquemas de periodização (T1–T4, Bienal P1–P5, Quadriênios Qualis Q1–Q2), recorte de sensibilidade (17 periódicos vs 6 estritos) e simulação de 1.000 permutações do Modelo Nulo para razão Observado/Esperado.',
    componentes_canonicos: ['AnalyticalContextConfigurator', 'NullModelDistributionChart', 'ConfirmDecisionModal'],
    entradas: [
      'Base Silver validada (7.207 artigos, 17.320 autorias)',
      'Parâmetros de divergência metodológica configuráveis (DIV-M1, DIV-M2, DIV-M7)',
    ],
    saidas: [
      'Tabelas de presença e transições Gold com assinatura HASH (ex.: 8f3a9c1b)',
      'Estatísticas z-score, p-valor empírico e razão O/E para cada par direcionado',
    ],
    regras_governanca: [
      'Recálculo completo da camada Gold requer confirmação explícita e gera novo HASH de reprodutibilidade.',
      'A Pílula de Contexto Analítico Ativo na TopBar reflete em tempo real o esquema vigente.',
    ],
    tela_ancora_relacionada: { id: 'tela-8', label: 'Visualizar redes e Jaccard na Tela 8' },
  },
  'tela-9': {
    id: 'tela-9',
    numero: 'Tela 9',
    titulo: 'Histórico de Decisões & Reversão em 1 Clique',
    fase: 'Fase 4 — Governança & Exportação',
    camada: 'silver',
    resumo:
      'Trilha cronológica imutável de todas as decisões de curadoria (DEC-xxxx) com revisor, timestamp UTC, justificativa metodológica, diff antes/depois e reversão segura em 1 clique.',
    componentes_canonicos: ['DecisionAuditTimeline', 'HumanValidatedBadge', 'ConfirmDecisionModal'],
    entradas: [
      'Log de decisões gravadas nas Telas 4, 5, 6, 7 e 11',
    ],
    saidas: [
      'Restauração determinística do estado Silver anterior sem perda de histórico',
      'Trilha de auditoria exportável para apêndice metodológico (PDF/DOCX)',
    ],
    regras_governanca: [
      'Nenhuma decisão é apagada fisicamente: reversões registram timestamp e justificativa própria.',
      'Decisões aprovadas na Tela 11 aparecem imediatamente abaixo com reversão ativa.',
    ],
    tela_ancora_relacionada: { id: 'tela-11', label: 'Aprovar novos lotes na Tela 11' },
  },
  'tela-10': {
    id: 'tela-10',
    numero: 'Tela 10',
    titulo: 'Exportação Científica (300 DPI · Gephi · PDF · DOCX)',
    fase: 'Fase 4 — Governança & Exportação',
    camada: 'gold',
    resumo:
      'Geração de pacotes reprodutíveis contendo figuras em 300 DPI com marginalia cartográfica, grafos Gephi (.gexf / .graphml), tabelas CSV com BOM UTF-8 e relatórios editoriais A4 em Calibri/Carlito.',
    componentes_canonicos: ['ExportBundleBuilder', 'CartographicPreviewCard', 'ProvenanceManifestJson'],
    entradas: [
      'Camada Gold calculada sob HASH 8f3a9c1b e trilha DEC-xxxx ativa',
    ],
    saidas: [
      'Pacote ZIP reprodutível (PNG/SVG 300 DPI, GEXF Gephi, PDF/DOCX A4, manifest.json)',
      'Marginalia obrigatória em cada figura: CORPUS · ESQUEMA · HASH · UTC',
    ],
    regras_governanca: [
      'Relatórios A4 aplicam tipografia Calibri/Carlito, capa assimétrica 25%/75% e caixas âmbar para ressalvas < 50%.',
      'Manifesto de exportação registra versão do pipeline e lista completa de DEC-xxxx aplicadas.',
    ],
    tela_ancora_relacionada: { id: 'tela-8', label: 'Pré-visualizar figuras na Tela 8' },
  },
};

interface PhasePlaceholderScreenProps {
  screenId: string;
  decisions: AuditDecisionRecord[];
  reviewerName: string;
  onRevertDecision: (decId: string, justificativa: string) => void;
  onNavigateScreen: (screenId: string) => void;
}

export const PhasePlaceholderScreen: React.FC<PhasePlaceholderScreenProps> = ({
  screenId,
  decisions,
  reviewerName,
  onRevertDecision,
  onNavigateScreen,
}) => {
  const spec = PLACEHOLDER_CONTRACTS[screenId] ?? PLACEHOLDER_CONTRACTS['tela-2'];
  const [revertTarget, setRevertTarget] = useState<AuditDecisionRecord | null>(null);

  const stratumClass =
    spec.camada === 'bronze'
      ? 'sg-stratum-bronze'
      : spec.camada === 'silver'
      ? 'sg-stratum-silver'
      : 'sg-stratum-gold';

  return (
    <div className="space-y-5">
      {/* Cabeçalho */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <LayerTag layer={spec.camada} />
            <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
              {screenId === 'tela-9'
                ? 'GOVERNANÇA EPISTÊMICA · AUDITORIA & REVERSÃO INTEGRAL'
                : `CONTRATO FUNCIONAL PREVISTO · ${spec.numero.toUpperCase()}`}
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            {spec.titulo}
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5 max-w-3xl">
            {spec.resumo}
          </p>
        </div>

        <button
          type="button"
          onClick={() => onNavigateScreen(spec.tela_ancora_relacionada.id)}
          className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-2 text-[12.5px] font-semibold text-white whitespace-nowrap cursor-pointer transition-opacity hover:opacity-95"
          style={{ backgroundColor: '#1B365D' }}
        >
          <span>{spec.tela_ancora_relacionada.label}</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Se for Tela 9, renderiza a trilha de auditoria real conectada à Tela 11 com reversão em 1 clique! */}
      {screenId === 'tela-9' && (
        <section
          aria-label="Registro vivo de decisões auditáveis"
          className="rounded-[8px] border overflow-hidden"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-default)',
          }}
        >
          <div
            className="px-4 py-3 border-b flex flex-wrap items-center justify-between gap-2"
            style={{
              backgroundColor: 'var(--sg-bg-subtle)',
              borderColor: 'var(--sg-border-default)',
            }}
          >
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[var(--sg-brand-accent-text)]" />
              <h2 className="text-[14px] font-semibold text-[var(--sg-fg-primary)]">
                Trilha Viva de Decisões ({decisions.length} registros · sincronizada com a Tela 11)
              </h2>
            </div>
            <span className="text-[12px] text-[var(--sg-fg-muted)]">
              Reversão auditável em 1 clique via ConfirmDecisionModal
            </span>
          </div>

          <div className="divide-y divide-[var(--sg-border-default)]">
            {decisions.length === 0 && (
              <div className="p-8 text-center text-[13px] text-[var(--sg-fg-muted)]">
                Nenhuma decisão de curadoria registrada ainda. Aprove uma ação nas Telas 4, 5, 6 ou 11 para visualizar a trilha auditável aqui.
              </div>
            )}
            {decisions.map((dec) => (
              <div key={dec.dec_id} className="p-4 flex flex-col lg:flex-row lg:items-start justify-between gap-4">
                <div className="space-y-1.5 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="sg-tabular text-[12.5px] font-semibold text-[var(--sg-brand-primary)]">
                      {dec.dec_id}
                    </span>
                    <span className="text-[12px] text-[var(--sg-fg-muted)]">{dec.tela_origem}</span>
                    {dec.status === 'ativa' ? (
                      <HumanValidatedBadge
                        revisor={dec.revisor}
                        utc={dec.utc}
                        decId={dec.dec_id}
                      />
                    ) : (
                      <SeverityBadge severity="alerta" label="Revertida" />
                    )}
                  </div>
                  <div className="text-[14px] font-semibold text-[var(--sg-fg-primary)]">
                    {dec.acao} — {dec.entidade_alvo}
                  </div>
                  <div className="text-[12.5px] text-[var(--sg-fg-secondary)]">
                    <strong>Impacto:</strong> {dec.impacto_resumo}
                  </div>
                  <div className="text-[12.5px] text-[var(--sg-fg-secondary)]">
                    <strong>Justificativa ({dec.revisor}):</strong> {dec.justificativa}
                  </div>
                  {dec.revertida_em_utc && (
                    <div className="sg-tabular text-[11.5px] text-[var(--sg-status-warn-fg)]">
                      Revertida em {dec.revertida_em_utc}
                    </div>
                  )}
                </div>

                {dec.status === 'ativa' && (
                  <button
                    type="button"
                    onClick={() => setRevertTarget(dec)}
                    className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12.5px] font-semibold whitespace-nowrap shrink-0 cursor-pointer hover:bg-[var(--sg-status-error-bg)] transition-colors"
                    style={{
                      borderColor: 'var(--sg-status-error-border)',
                      color: 'var(--sg-status-error-fg)',
                    }}
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    <span>Reverter em 1 clique</span>
                  </button>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Contrato estruturado apenas se não for Tela 9 */}
      {screenId !== 'tela-9' && (
      <section
        className={`${stratumClass} rounded-[8px] border p-5 space-y-5`}
        style={{
          backgroundColor: 'var(--sg-bg-surface)',
          borderColor: 'var(--sg-border-default)',
        }}
      >
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--sg-border-default)]">
          <div className="flex items-center gap-2">
            <ClipboardList className="w-4 h-4 text-[var(--sg-brand-primary)]" />
            <h2 className="text-[14.5px] font-semibold text-[var(--sg-fg-primary)]">
              Especificação do Contrato Funcional — {spec.numero}
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {spec.componentes_canonicos.map((comp) => (
              <span
                key={comp}
                className="sg-tabular rounded-[4px] border px-2 py-0.5 text-[11px]"
                style={{
                  backgroundColor: 'var(--sg-bg-subtle)',
                  borderColor: 'var(--sg-border-default)',
                  color: 'var(--sg-fg-secondary)',
                }}
              >
                {comp}
              </span>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div
            className="rounded-[6px] border p-3.5"
            style={{
              backgroundColor: 'var(--sg-bg-canvas)',
              borderColor: 'var(--sg-border-default)',
            }}
          >
            <h3 className="text-[12px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)] mb-2">
              Entradas Previstas
            </h3>
            <ul className="space-y-1.5 text-[12.5px] text-[var(--sg-fg-secondary)]">
              {spec.entradas.map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <span className="sg-tabular text-[var(--sg-brand-accent-text)] font-bold">›</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div
            className="rounded-[6px] border p-3.5"
            style={{
              backgroundColor: 'var(--sg-bg-canvas)',
              borderColor: 'var(--sg-border-default)',
            }}
          >
            <h3 className="text-[12px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)] mb-2">
              Saídas &amp; Artefatos
            </h3>
            <ul className="space-y-1.5 text-[12.5px] text-[var(--sg-fg-secondary)]">
              {spec.saidas.map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <span className="sg-tabular text-[var(--sg-brand-primary)] font-bold">›</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div
            className="rounded-[6px] border p-3.5"
            style={{
              backgroundColor: 'var(--sg-bg-canvas)',
              borderColor: 'var(--sg-border-default)',
            }}
          >
            <h3 className="text-[12px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)] mb-2">
              Regras de Governança Epistêmica
            </h3>
            <ul className="space-y-1.5 text-[12.5px] text-[var(--sg-fg-secondary)]">
              {spec.regras_governanca.map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <CheckCircle2 className="w-3.5 h-3.5 text-[var(--sg-brand-accent-text)] shrink-0 mt-0.5" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
      )}

      {/* Modal de reversão em 1 clique na Tela 9 */}
      <ConfirmDecisionModal
        open={revertTarget !== null}
        mode="revert"
        title={revertTarget ? `Reverter decisão ${revertTarget.dec_id}` : ''}
        actionLabel="Confirmar Reversão Auditável"
        reviewerName={reviewerName}
        impactMetrics={[
          { label: 'Decisão alvo', value: revertTarget?.dec_id ?? '' },
          { label: 'Variantes restauradas', value: String(revertTarget?.antes.length ?? 0) },
          { label: 'Estado Bronze', value: 'Intacto' },
        ]}
        diffBefore={revertTarget ? [revertTarget.depois] : []}
        diffAfter={
          revertTarget
            ? `Restaurar ${revertTarget.antes.length} variante(s) ao estado pendente`
            : ''
        }
        defaultJustification={
          revertTarget
            ? `Reversão solicitada para reavaliação metodológica das variantes associadas a ${revertTarget.entidade_alvo}.`
            : ''
        }
        onCancel={() => setRevertTarget(null)}
        onConfirm={(justificativa) => {
          if (!revertTarget) return;
          onRevertDecision(revertTarget.dec_id, justificativa);
          setRevertTarget(null);
        }}
      />
    </div>
  );
};
