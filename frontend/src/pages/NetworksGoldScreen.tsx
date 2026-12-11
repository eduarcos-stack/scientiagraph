import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Compass,
  FlaskConical,
  Grid2x2,
  Grid3x3,
  Lightbulb,
  Maximize2,
  Network,
  Play,
  Scale,
} from 'lucide-react';
import {
  apiPost,
  fetchGoldAbductive,
  fetchGoldJaccard,
  fetchGoldNetworks,
} from '../lib/api';
import type {
  AbductiveBoardResponse,
  DirectedNetworkTransition,
  FixedNetworkNode,
  JaccardMatrixResponse,
  NetworkResponse,
  NetworkTransitionEdge,
} from '../shared/types';
import { ApiErrorBanner, LayerTag, SkeletonPanel } from '../components/EpistemicPrimitives';

interface NetworksGoldScreenProps {
  activeSchemeLabel: string;
  activeSubsetLabel: string;
  darkMode: boolean;
}

type GoldSubTab = 'redes' | 'jaccard' | 'abdutivo';

// Escala cromática ScientiaGraph para Jaccard (do mais frio ao mais quente, com 0,00 neutro)
// Frio (menor índice > 0): #18A391 -> #178177 -> #204574 -> #B77C14 -> Quente (maior índice): #B06D20
const JACCARD_ZERO_LIGHT = { fill: '#F8FAFC', text: '#64748B' };
const JACCARD_ZERO_DARK = { fill: '#161E2B', text: '#94A3B8' };
const JACCARD_STOPS = ['#18A391', '#178177', '#204574', '#B77C14', '#B06D20'] as const;

function jaccardColor(val: number, maxVal: number, darkMode: boolean): { fill: string; text: string } {
  if (val <= 0.0005) return darkMode ? JACCARD_ZERO_DARK : JACCARD_ZERO_LIGHT;
  const ceiling = Math.max(maxVal, 0.1);
  const ratio = Math.min(1, Math.max(0, val / ceiling));
  if (ratio < 0.2) return { fill: JACCARD_STOPS[0], text: '#FFFFFF' };
  if (ratio < 0.4) return { fill: JACCARD_STOPS[1], text: '#FFFFFF' };
  if (ratio < 0.6) return { fill: JACCARD_STOPS[2], text: '#FFFFFF' };
  if (ratio < 0.8) return { fill: JACCARD_STOPS[3], text: '#FFFFFF' };
  return { fill: JACCARD_STOPS[4], text: '#FFFFFF' };
}

const DirectedNetworkSvg: React.FC<{
  nodes: FixedNetworkNode[];
  transition: DirectedNetworkTransition;
  metricMode: 'abs' | 'oe';
  compact?: boolean;
  darkMode: boolean;
  hoveredSigla: string | null;
  onHoverSigla: (sigla: string | null) => void;
  onHoverEdge?: (edge: NetworkTransitionEdge | null) => void;
}> = ({
  nodes,
  transition,
  metricMode,
  compact = false,
  darkMode,
  hoveredSigla,
  onHoverSigla,
  onHoverEdge,
}) => {
  const markerId = `sg-arrow-${transition.id}-${compact ? 'c' : 'f'}`;
  const markerActiveId = `sg-arrow-act-${transition.id}-${compact ? 'c' : 'f'}`;

  const nodeBySigla = useMemo(
    () => Object.fromEntries(nodes.map((n) => [n.sigla, n])),
    [nodes]
  );

  const degreeBySigla = useMemo(() => {
    const deg: Record<string, number> = {};
    for (const e of transition.edges) {
      deg[e.source] = (deg[e.source] ?? 0) + 1;
      deg[e.target] = (deg[e.target] ?? 0) + 1;
    }
    return deg;
  }, [transition.edges]);

  const maxWeight = useMemo(
    () =>
      Math.max(
        ...transition.edges.map((e) => (metricMode === 'abs' ? e.peso_abs : e.razao_oe)),
        1
      ),
    [transition.edges, metricMode]
  );

  const edgeStroke = darkMode ? '#2DD4BF' : '#0D9488';
  const nodeFillA1 = darkMode ? '#93C5FD' : '#1B365D';
  const nodeFillA2 = darkMode ? '#2DD4BF' : '#0F766E';
  const labelColor = darkMode ? '#E2E8F0' : '#0F172A';
  const gridStroke = darkMode ? '#1E293B' : '#E2E8F0';

  return (
    <svg
      viewBox="0 0 1000 640"
      className="w-full h-auto block select-none"
      role="img"
      aria-label={`Rede direcionada ${transition.codigo} (${transition.rotulo}) com coordenadas fixas`}
    >
      <defs>
        <marker
          id={markerId}
          viewBox="0 0 10 10"
          refX="8.5"
          refY="5"
          markerWidth="5.5"
          markerHeight="5.5"
          orient="auto-start-reverse"
        >
          <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill={edgeStroke} opacity="0.82" />
        </marker>
        <marker
          id={markerActiveId}
          viewBox="0 0 10 10"
          refX="8.5"
          refY="5"
          markerWidth="6.5"
          markerHeight="6.5"
          orient="auto-start-reverse"
        >
          <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill={darkMode ? '#FCD34D' : '#1B365D'} />
        </marker>
      </defs>

      {/* Grade sutil de coordenadas fixas */}
      <g stroke={gridStroke} strokeWidth="0.8" strokeDasharray="3 4" opacity="0.65">
        {[200, 400, 600, 800].map((x) => (
          <line key={`vx-${x}`} x1={x} y1={36} x2={x} y2={604} />
        ))}
        {[160, 320, 480].map((y) => (
          <line key={`hy-${y}`} x1={48} y1={y} x2={952} y2={y} />
        ))}
      </g>

      {/* Arestas direcionadas curvas */}
      <g>
        {transition.edges.map((edge) => {
          const s = nodeBySigla[edge.source];
          const t = nodeBySigla[edge.target];
          if (!s || !t) return null;

          const dx = t.x - s.x;
          const dy = t.y - s.y;
          const dist = Math.hypot(dx, dy) || 1;
          const ux = dx / dist;
          const uy = dy / dist;

          const rSource = (compact ? 11 : 14) + Math.min(degreeBySigla[s.sigla] ?? 0, 20) * 0.35;
          const rTarget = (compact ? 11 : 14) + Math.min(degreeBySigla[t.sigla] ?? 0, 20) * 0.35;

          const x1 = s.x + ux * rSource;
          const y1 = s.y + uy * rSource;
          const x2 = t.x - ux * (rTarget + 5);
          const y2 = t.y - uy * (rTarget + 5);

          const curveOffset = Math.min(44, dist * 0.14);
          const cx = (x1 + x2) / 2 - uy * curveOffset;
          const cy = (y1 + y2) / 2 + ux * curveOffset;

          const weight = metricMode === 'abs' ? edge.peso_abs : edge.razao_oe;
          const norm = weight / maxWeight;
          const strokeWidth = (compact ? 1.2 : 1.5) + norm * (compact ? 3.2 : 4.4);

          const isHighlighted =
            hoveredSigla === edge.source || hoveredSigla === edge.target;
          const isDimmed = hoveredSigla !== null && !isHighlighted;

          return (
            <path
              key={`${edge.source}-${edge.target}`}
              d={`M ${x1.toFixed(1)} ${y1.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`}
              fill="none"
              stroke={
                isHighlighted
                  ? darkMode
                    ? '#FCD34D'
                    : '#1B365D'
                  : edgeStroke
              }
              strokeWidth={isHighlighted ? strokeWidth + 0.9 : strokeWidth}
              strokeOpacity={isDimmed ? 0.14 : isHighlighted ? 0.95 : 0.42 + norm * 0.42}
              markerEnd={`url(#${isHighlighted ? markerActiveId : markerId})`}
              className="transition-opacity duration-150 cursor-pointer"
              onMouseEnter={() => onHoverEdge?.(edge)}
              onMouseLeave={() => onHoverEdge?.(null)}
            />
          );
        })}
      </g>

      {/* Nós fixos */}
      <g>
        {nodes.map((node) => {
          const deg = Math.min(degreeBySigla[node.sigla] ?? 0, 20);
          const r = (compact ? 11 : 13.5) + deg * 0.35;
          const isFocused = hoveredSigla === node.sigla;
          const isConnected =
            hoveredSigla === null ||
            isFocused ||
            transition.edges.some(
              (e) =>
                (e.source === hoveredSigla && e.target === node.sigla) ||
                (e.target === hoveredSigla && e.source === node.sigla)
            );

          return (
            <g
              key={node.per_id}
              className="cursor-pointer"
              opacity={isConnected ? 1 : 0.25}
              onMouseEnter={() => onHoverSigla(node.sigla)}
              onMouseLeave={() => onHoverSigla(null)}
            >
              <circle
                cx={node.x}
                cy={node.y}
                r={r}
                fill={node.qualis === 'A1' ? nodeFillA1 : nodeFillA2}
                stroke={
                  isFocused
                    ? darkMode
                      ? '#FCD34D'
                      : '#0F172A'
                    : darkMode
                    ? '#0F141C'
                    : '#FFFFFF'
                }
                strokeWidth={isFocused ? 3 : 2}
              />
              <text
                x={node.x}
                y={node.y - r - 6}
                textAnchor="middle"
                fill={labelColor}
                fontSize={compact ? 14 : 13}
                fontWeight={600}
                fontFamily="JetBrains Mono, monospace"
              >
                {node.sigla}
              </text>
            </g>
          );
        })}
      </g>
    </svg>
  );
};

export const NetworksGoldScreen: React.FC<NetworksGoldScreenProps> = ({
  activeSchemeLabel,
  activeSubsetLabel,
  darkMode,
}) => {
  const [activeTab, setActiveTab] = useState<GoldSubTab>('redes');
  const [networkLayout, setNetworkLayout] = useState<'individual' | 'grid2x2'>('grid2x2');
  const [selectedTransitionId, setSelectedTransitionId] = useState<string>('');
  const [metricMode, setMetricMode] = useState<'abs' | 'oe'>('abs');
  const [hoveredSigla, setHoveredSigla] = useState<string | null>(null);
  const [hoveredEdge, setHoveredEdge] = useState<NetworkTransitionEdge | null>(null);
  const [hoveredCell, setHoveredCell] = useState<{ i: number; j: number } | null>(null);

  const [networkData, setNetworkData] = useState<NetworkResponse | null>(null);
  const [jaccardData, setJaccardData] = useState<JaccardMatrixResponse | null>(null);
  const [abductiveData, setAbductiveData] = useState<AbductiveBoardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [runningGold, setRunningGold] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const subsetParam = activeSubsetLabel.includes('6') ? 'strict6' : 'all17';

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [net, jac, abd] = await Promise.all([
        fetchGoldNetworks({ esquemaId: activeSchemeLabel, subset: subsetParam }),
        fetchGoldJaccard(activeSchemeLabel),
        fetchGoldAbductive(),
      ]);
      setNetworkData(net);
      setJaccardData(jac);
      setAbductiveData(abd);
      if (net.transitions.length > 0) {
        setSelectedTransitionId((prev) =>
          net.transitions.some((t) => t.id === prev) ? prev : net.transitions[0].id
        );
      } else {
        setSelectedTransitionId('');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao carregar camada Gold.');
    } finally {
      setLoading(false);
    }
  }, [activeSchemeLabel, subsetParam]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleComputeGold = async () => {
    setRunningGold(true);
    setError(null);
    try {
      await apiPost('/gold/run', {
        esquema_id: activeSchemeLabel,
        only_orcid_confirmed: false,
        only_strict_6: subsetParam === 'strict6',
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao executar Camada Gold.');
    } finally {
      setRunningGold(false);
    }
  };

  const nodes = networkData?.nodes ?? [];
  const transitions = networkData?.transitions ?? [];
  const nodeBySigla = useMemo(() => Object.fromEntries(nodes.map((n) => [n.sigla, n])), [nodes]);
  const qualisCounts = useMemo(
    () => ({
      a1: nodes.filter((n) => n.qualis === 'A1').length,
      a2: nodes.filter((n) => n.qualis !== 'A1').length,
    }),
    [nodes]
  );

  const selectedTransition =
    transitions.find((t) => t.id === selectedTransitionId) ?? transitions[0] ?? null;

  const cartographicUtc = useMemo(() => new Date().toISOString().slice(0, 16) + 'Z', []);
  const cartographicFooter = `CORPUS: ${activeSubsetLabel.toUpperCase().replace('PERIÓDICOS', 'PER.')} (${networkData?.janela_temporal ?? '2015–2025'}) · ESQUEMA: ${networkData?.esquema_id ?? activeSchemeLabel} · HASH: ${networkData?.config_hash ?? jaccardData?.config_hash ?? '—'} · UTC: ${cartographicUtc}`;

  const jaccardJournals = jaccardData?.journals ?? [];
  const jaccardMatrix = jaccardData?.matrix ?? [];
  const jaccardMaxVal = useMemo(() => {
    let mx = 0;
    for (const row of jaccardMatrix) {
      for (const cell of row) {
        if (cell.value !== null && cell.value > mx) mx = cell.value;
      }
    }
    // Arredonda o teto para múltiplos de 0,05 (ex.: 0,10 para o corpus real de 17 periódicos)
    return Math.max(0.1, Math.ceil(mx * 20) / 20);
  }, [jaccardMatrix]);
  const hoveredJaccardData =
    hoveredCell !== null &&
    jaccardMatrix[hoveredCell.i] &&
    jaccardMatrix[hoveredCell.i][hoveredCell.j]
      ? jaccardMatrix[hoveredCell.i][hoveredCell.j]
      : null;

  // Dimensões dinâmicas do SVG da Matriz de Jaccard (suporta 17x17, 6x6 ou qualquer N)
  const nJac = jaccardJournals.length;
  const jacSvgWidth = Math.max(540, 66 + nJac * 29 + 46);
  const jacSvgHeight = Math.max(260, 48 + nJac * 27 + 46);

  return (
    <div className="space-y-5">
      {/* Cabeçalho */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <LayerTag layer="gold" />
            <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
              ANÁLISE LONGITUDINAL · COORDENADAS FIXAS · 300 DPI READY
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            Redes Direcionadas, Matriz de Jaccard &amp; Quadro Abdutivo
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5">
            Circulação direcionada de autores entre periódicos, similaridade simétrica em escala perceptual Teal-Navy e síntese abdutiva estruturada.
          </p>
        </div>

        <button
          type="button"
          disabled={runningGold}
          onClick={() => void handleComputeGold()}
          className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12.5px] font-semibold whitespace-nowrap transition-colors hover:bg-[var(--sg-bg-hover)] cursor-pointer disabled:opacity-50"
          style={{
            backgroundColor: 'var(--sg-bg-surface)',
            borderColor: 'var(--sg-border-strong)',
            color: 'var(--sg-brand-primary)',
          }}
        >
          <Play className="w-3.5 h-3.5" />
          <span>{runningGold ? 'Recalculando Gold...' : 'Recalcular Camada Gold'}</span>
        </button>
      </div>

      {/* Abas internas da Tela 8 */}
      <div
        className="inline-flex flex-wrap items-center gap-1 rounded-[8px] border p-1"
        style={{
          backgroundColor: 'var(--sg-bg-subtle)',
          borderColor: 'var(--sg-border-default)',
        }}
        role="tablist"
      >
        {[
          { id: 'redes' as const, label: `Redes Direcionadas (${transitions.length})`, Icon: Network },
          { id: 'jaccard' as const, label: `Matriz de Jaccard ${nJac}×${nJac}`, Icon: Grid3x3 },
          { id: 'abdutivo' as const, label: 'Quadro Abdutivo', Icon: Compass },
        ].map(({ id, label, Icon }) => {
          const active = activeTab === id;
          return (
            <button
              key={id}
              role="tab"
              aria-selected={active}
              type="button"
              onClick={() => setActiveTab(id)}
              className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-1.5 text-[13px] font-semibold transition-colors cursor-pointer whitespace-nowrap"
              style={{
                backgroundColor: active ? 'var(--sg-bg-surface)' : 'transparent',
                color: active ? 'var(--sg-brand-primary)' : 'var(--sg-fg-secondary)',
                boxShadow: active ? '0 1px 2px rgba(15,23,42,0.06)' : 'none',
              }}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{label}</span>
            </button>
          );
        })}
      </div>

      {loading ? (
        <SkeletonPanel rows={8} label="Carregando redes direcionadas, matriz de Jaccard e quadro abdutivo da Camada Gold..." />
      ) : error ? (
        <ApiErrorBanner message={error} onRetry={() => void loadAll()} />
      ) : (
        <>
          {/* ABA 1: REDES DIRECIONADAS */}
          {activeTab === 'redes' && (
            <section className="space-y-4">
              {transitions.length === 0 ? (
                <div
                  className="rounded-[8px] border p-8 text-center space-y-3"
                  style={{
                    backgroundColor: 'var(--sg-bg-surface)',
                    borderColor: 'var(--sg-border-default)',
                  }}
                >
                  <p className="text-[13.5px] text-[var(--sg-fg-secondary)]">
                    Nenhuma rede direcionada calculada para o esquema <strong className="sg-tabular">{activeSchemeLabel}</strong> ainda.
                  </p>
                  <button
                    type="button"
                    disabled={runningGold}
                    onClick={() => void handleComputeGold()}
                    className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-2 text-[12.5px] font-semibold text-white cursor-pointer"
                    style={{ backgroundColor: 'var(--sg-brand-primary)' }}
                  >
                    <Play className="w-3.5 h-3.5" />
                    <span>Executar Camada Gold agora</span>
                  </button>
                </div>
              ) : (
                <>
                  {/* Barra de controles */}
                  <div
                    className="rounded-[8px] border px-4 py-3 flex flex-wrap items-center justify-between gap-3"
                    style={{
                      backgroundColor: 'var(--sg-bg-surface)',
                      borderColor: 'var(--sg-border-default)',
                    }}
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-[12px] font-semibold uppercase tracking-wider text-[var(--sg-fg-muted)] mr-1">
                        Visualização:
                      </span>
                      <button
                        type="button"
                        onClick={() => setNetworkLayout('individual')}
                        className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12.5px] font-medium cursor-pointer"
                        style={{
                          backgroundColor:
                            networkLayout === 'individual'
                              ? 'var(--sg-brand-primary)'
                              : 'var(--sg-bg-canvas)',
                          color:
                            networkLayout === 'individual' ? '#FFFFFF' : 'var(--sg-fg-secondary)',
                          borderColor:
                            networkLayout === 'individual'
                              ? 'var(--sg-brand-primary)'
                              : 'var(--sg-border-default)',
                        }}
                      >
                        <Maximize2 className="w-3.5 h-3.5" />
                        <span>Individual</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setNetworkLayout('grid2x2')}
                        className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12.5px] font-medium cursor-pointer"
                        style={{
                          backgroundColor:
                            networkLayout === 'grid2x2'
                              ? 'var(--sg-brand-primary)'
                              : 'var(--sg-bg-canvas)',
                          color: networkLayout === 'grid2x2' ? '#FFFFFF' : 'var(--sg-fg-secondary)',
                          borderColor:
                            networkLayout === 'grid2x2'
                              ? 'var(--sg-brand-primary)'
                              : 'var(--sg-border-default)',
                        }}
                      >
                        <Grid2x2 className="w-3.5 h-3.5" />
                        <span>Painel 2×2 (Coordenadas Fixas)</span>
                      </button>
                    </div>

                    <div className="flex flex-wrap items-center gap-3">
                      <div className="flex items-center gap-1.5 text-[12px]">
                        <span className="text-[var(--sg-fg-muted)] font-medium">Peso da aresta (DIV-M2):</span>
                        <button
                          type="button"
                          onClick={() => setMetricMode('abs')}
                          className="rounded-[6px] border px-2.5 py-1 font-medium cursor-pointer"
                          style={{
                            backgroundColor:
                              metricMode === 'abs' ? 'var(--sg-bg-selected)' : 'var(--sg-bg-canvas)',
                            color:
                              metricMode === 'abs'
                                ? 'var(--sg-brand-primary)'
                                : 'var(--sg-fg-secondary)',
                            borderColor:
                              metricMode === 'abs'
                                ? 'var(--sg-brand-primary)'
                                : 'var(--sg-border-default)',
                          }}
                        >
                          Absoluto (autores)
                        </button>
                        <button
                          type="button"
                          onClick={() => setMetricMode('oe')}
                          className="rounded-[6px] border px-2.5 py-1 font-medium cursor-pointer"
                          style={{
                            backgroundColor:
                              metricMode === 'oe' ? 'var(--sg-bg-selected)' : 'var(--sg-bg-canvas)',
                            color:
                              metricMode === 'oe'
                                ? 'var(--sg-brand-primary)'
                                : 'var(--sg-fg-secondary)',
                            borderColor:
                              metricMode === 'oe'
                                ? 'var(--sg-brand-primary)'
                                : 'var(--sg-border-default)',
                          }}
                        >
                          Razão O/E
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Legenda compartilhada + HUD de hover */}
                  <div className="flex flex-wrap items-center justify-between gap-3 text-[12px] text-[var(--sg-fg-secondary)] px-1">
                    <div className="flex flex-wrap items-center gap-4">
                      <span className="inline-flex items-center gap-1.5">
                        <span
                          className="w-3 h-3 rounded-full inline-block"
                          style={{ backgroundColor: darkMode ? '#93C5FD' : '#1B365D' }}
                        />
                        <span>Periódico Qualis A1 ({qualisCounts.a1})</span>
                      </span>
                      <span className="inline-flex items-center gap-1.5">
                        <span
                          className="w-3 h-3 rounded-full inline-block"
                          style={{ backgroundColor: darkMode ? '#2DD4BF' : '#0F766E' }}
                        />
                        <span>Periódico Qualis A2/Outros ({qualisCounts.a2})</span>
                      </span>
                      <span className="text-[var(--sg-fg-muted)]">
                        Passe o mouse sobre um nó para destacar seus fluxos sincronizados.
                      </span>
                    </div>
                    <div className="sg-tabular text-[12px] font-medium text-[var(--sg-brand-primary)]">
                      {hoveredEdge
                        ? `Fluxo ${hoveredEdge.source} → ${hoveredEdge.target}: ${hoveredEdge.peso_abs} autores · O/E = ${hoveredEdge.razao_oe.toFixed(2)}`
                        : hoveredSigla
                        ? `Nó em foco: ${hoveredSigla} (${nodeBySigla[hoveredSigla]?.titulo ?? ''})`
                        : `Coordenadas (x, y) travadas entre ${transitions.map((t) => t.codigo).join(', ')}`}
                    </div>
                  </div>

                  {networkLayout === 'grid2x2' ? (
                    <div
                      className="sg-stratum-gold rounded-[8px] border overflow-hidden"
                      style={{
                        backgroundColor: 'var(--sg-bg-surface)',
                        borderColor: 'var(--sg-border-default)',
                      }}
                    >
                      <div className="grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:gap-px bg-[var(--sg-border-default)]">
                        {transitions.map((tr) => (
                          <div
                            key={tr.id}
                            className="p-3.5"
                            style={{ backgroundColor: 'var(--sg-bg-surface)' }}
                          >
                            <div className="flex items-center justify-between gap-2 mb-2">
                              <div>
                                <span className="sg-tabular text-[13px] font-semibold text-[var(--sg-brand-primary)]">
                                  {tr.codigo}
                                </span>
                                <span className="text-[12px] text-[var(--sg-fg-muted)] ml-2">
                                  {tr.rotulo}
                                </span>
                              </div>
                              <button
                                type="button"
                                onClick={() => {
                                  setSelectedTransitionId(tr.id);
                                  setNetworkLayout('individual');
                                }}
                                className="text-[11.5px] font-medium text-[var(--sg-brand-accent-text)] hover:underline cursor-pointer"
                              >
                                Ampliar
                              </button>
                            </div>

                            <div
                              className="rounded-[6px] border p-1.5"
                              style={{
                                backgroundColor: 'var(--sg-bg-canvas)',
                                borderColor: 'var(--sg-border-default)',
                              }}
                            >
                              <DirectedNetworkSvg
                                nodes={nodes}
                                transition={tr}
                                metricMode={metricMode}
                                compact
                                darkMode={darkMode}
                                hoveredSigla={hoveredSigla}
                                onHoverSigla={setHoveredSigla}
                                onHoverEdge={setHoveredEdge}
                              />
                            </div>

                            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11.5px] sg-tabular text-[var(--sg-fg-muted)]">
                              <span>Autores: {tr.autores_circulantes}</span>
                              <span>Arestas: {tr.arestas_ativas}</span>
                              <span>Densidade: {tr.densidade.toFixed(3)}</span>
                              <span>Mod. Q: {tr.modularidade_q.toFixed(2)}</span>
                            </div>
                          </div>
                        ))}
                      </div>

                      <div
                        className="px-4 py-2 border-t sg-tabular text-[11px] text-[var(--sg-fg-muted)] flex flex-wrap items-center justify-between gap-2"
                        style={{
                          backgroundColor: 'var(--sg-bg-subtle)',
                          borderColor: 'var(--sg-border-default)',
                        }}
                      >
                        <span>{cartographicFooter}</span>
                        <span>COORDENADAS FIXAS ({nodes.length} NÓS) · SEM AUTOLAÇOS</span>
                      </div>
                    </div>
                  ) : (
                    selectedTransition && (
                      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
                        <div
                          className="xl:col-span-8 sg-stratum-gold rounded-[8px] border overflow-hidden"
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
                            <div className="flex flex-wrap items-center gap-1.5">
                              {transitions.map((tr) => (
                                <button
                                  key={tr.id}
                                  type="button"
                                  onClick={() => setSelectedTransitionId(tr.id)}
                                  className="sg-tabular rounded-[6px] border px-2.5 py-1 text-[12px] font-semibold cursor-pointer"
                                  style={{
                                    backgroundColor:
                                      tr.id === selectedTransition.id
                                        ? 'var(--sg-brand-primary)'
                                        : 'var(--sg-bg-surface)',
                                    color:
                                      tr.id === selectedTransition.id
                                        ? '#FFFFFF'
                                        : 'var(--sg-fg-secondary)',
                                    borderColor:
                                      tr.id === selectedTransition.id
                                        ? 'var(--sg-brand-primary)'
                                        : 'var(--sg-border-default)',
                                  }}
                                >
                                  {tr.codigo}
                                </button>
                              ))}
                            </div>
                            <span className="text-[12px] text-[var(--sg-fg-muted)]">
                              {selectedTransition.rotulo}
                            </span>
                          </div>

                          <div className="p-4">
                            <DirectedNetworkSvg
                              nodes={nodes}
                              transition={selectedTransition}
                              metricMode={metricMode}
                              darkMode={darkMode}
                              hoveredSigla={hoveredSigla}
                              onHoverSigla={setHoveredSigla}
                              onHoverEdge={setHoveredEdge}
                            />
                          </div>

                          <div
                            className="px-4 py-2 border-t sg-tabular text-[11px] text-[var(--sg-fg-muted)] flex flex-wrap items-center justify-between gap-2"
                            style={{
                              backgroundColor: 'var(--sg-bg-subtle)',
                              borderColor: 'var(--sg-border-default)',
                            }}
                          >
                            <span>{cartographicFooter}</span>
                            <span>
                              DENSIDADE: {selectedTransition.densidade.toFixed(3)} · MODULARIDADE Q:{' '}
                              {selectedTransition.modularidade_q.toFixed(2)}
                            </span>
                          </div>
                        </div>

                        {/* Painel lateral de corredores principais */}
                        <div
                          className="xl:col-span-4 rounded-[8px] border p-4 flex flex-col justify-between gap-3"
                          style={{
                            backgroundColor: 'var(--sg-bg-surface)',
                            borderColor: 'var(--sg-border-default)',
                          }}
                        >
                          <div>
                            <h2 className="text-[14px] font-semibold text-[var(--sg-fg-primary)]">
                              Principais Corredores · <span className="sg-tabular">{selectedTransition.codigo}</span>
                            </h2>
                            <p className="text-[12px] text-[var(--sg-fg-muted)] mt-0.5">
                              Ordenados por {metricMode === 'abs' ? 'contagem absoluta de autores distintos' : 'razão Observado / Esperado (Modelo Nulo)'}.
                            </p>

                            <div className="mt-3 divide-y divide-[var(--sg-border-default)] border-t border-b border-[var(--sg-border-default)]">
                              {[...selectedTransition.edges]
                                .sort((a, b) =>
                                  metricMode === 'abs'
                                    ? b.peso_abs - a.peso_abs
                                    : b.razao_oe - a.razao_oe
                                )
                                .slice(0, 10)
                                .map((edge) => (
                                  <div
                                    key={`${edge.source}-${edge.target}`}
                                    onMouseEnter={() => setHoveredEdge(edge)}
                                    onMouseLeave={() => setHoveredEdge(null)}
                                    className="py-2 flex items-center justify-between text-[12.5px] hover:bg-[var(--sg-bg-hover)] px-1.5 rounded-[4px]"
                                  >
                                    <span className="sg-tabular font-semibold text-[var(--sg-fg-primary)]">
                                      {edge.source} → {edge.target}
                                    </span>
                                    <div className="flex items-center gap-3 sg-tabular">
                                      <span className="text-[var(--sg-fg-secondary)]">
                                        {edge.peso_abs} aut.
                                      </span>
                                      <span className="font-semibold text-[var(--sg-brand-accent-text)]">
                                        O/E {edge.razao_oe.toFixed(2)}
                                      </span>
                                    </div>
                                  </div>
                                ))}
                            </div>
                          </div>

                          <div
                            className="rounded-[6px] border p-3 text-[12px] text-[var(--sg-fg-secondary)]"
                            style={{
                              backgroundColor: 'var(--sg-bg-canvas)',
                              borderColor: 'var(--sg-border-default)',
                            }}
                          >
                            <strong className="text-[var(--sg-fg-primary)]">Autores circulantes:</strong>{' '}
                            <span className="sg-tabular font-semibold">
                              {selectedTransition.autores_circulantes}
                            </span>{' '}
                            em <span className="sg-tabular font-semibold">{selectedTransition.arestas_ativas}</span>{' '}
                            arestas ativas.
                          </div>
                        </div>
                      </div>
                    )
                  )}
                </>
              )}
            </section>
          )}

          {/* ABA 2: MATRIZ DE JACCARD */}
          {activeTab === 'jaccard' && (
            <section
              aria-label={`Matriz de similaridade de Jaccard ${nJac} por ${nJac}`}
              className="sg-stratum-gold rounded-[8px] border overflow-hidden"
              style={{
                backgroundColor: 'var(--sg-bg-surface)',
                borderColor: 'var(--sg-border-default)',
              }}
            >
              <div
                className="px-4 py-2.5 border-b flex flex-wrap items-center justify-between gap-2.5"
                style={{
                  backgroundColor: 'var(--sg-bg-subtle)',
                  borderColor: 'var(--sg-border-default)',
                }}
              >
                <div>
                  <h2 className="text-[14px] font-semibold text-[var(--sg-fg-primary)]">
                    Matriz Simétrica de Jaccard {nJac}×{nJac} (Sobreposição de Autores ·{' '}
                    <span className="sg-tabular">{jaccardData?.periodo_escopo ?? '2015–2025'}</span>)
                  </h2>
                  <p className="text-[11.5px] text-[var(--sg-fg-secondary)]">
                    Escala calibrada ao intervalo real (<span className="sg-tabular">0,00 → {jaccardMaxVal.toFixed(2).replace('.', ',')}</span>): mais frio{' '}
                    <span className="sg-tabular">#18A391 → #178177 → #204574 → #B77C14 → #B06D20</span> mais quente, com diagonal neutra (<span className="sg-tabular">—</span>).
                  </p>
                </div>

                <div
                  className="rounded-[6px] border px-2.5 py-1 sg-tabular text-[11.5px] min-w-[260px] text-right"
                  style={{
                    backgroundColor: 'var(--sg-bg-surface)',
                    borderColor: 'var(--sg-border-strong)',
                    color: 'var(--sg-fg-primary)',
                  }}
                >
                  {hoveredCell && hoveredJaccardData && jaccardJournals[hoveredCell.i] && jaccardJournals[hoveredCell.j] ? (
                    hoveredJaccardData.value === null ? (
                      <span>
                        Diagonal ({jaccardJournals[hoveredCell.i].sigla}) ·{' '}
                        <span className="text-[var(--sg-fg-muted)]">— Autocomparação neutra</span>
                      </span>
                    ) : (
                      <span>
                        J({jaccardJournals[hoveredCell.i].sigla}, {jaccardJournals[hoveredCell.j].sigla}) ={' '}
                        <strong className="text-[var(--sg-brand-accent-text)]">
                          {hoveredJaccardData.value.toFixed(3)}
                        </strong>{' '}
                        · {hoveredJaccardData.sharedAuthors} aut.
                      </span>
                    )
                  ) : (
                    <span className="text-[var(--sg-fg-muted)]">
                      Passe o cursor sobre qualquer célula {nJac}×{nJac}
                    </span>
                  )}
                </div>
              </div>

              {nJac === 0 ? (
                <div className="p-8 text-center text-[13px] text-[var(--sg-fg-muted)]">
                  Matriz de Jaccard ainda não calculada. Clique em &quot;Recalcular Camada Gold&quot;.
                </div>
              ) : (
                <div className="px-4 py-2.5 overflow-x-auto">
                  <div className="w-fit mx-auto">
                    <svg
                      viewBox={`0 0 ${jacSvgWidth} ${jacSvgHeight}`}
                      width={jacSvgWidth}
                      height={jacSvgHeight}
                      className="max-w-full h-auto block select-none"
                      role="img"
                      aria-label={`Mapa de calor da Matriz de Jaccard ${nJac} por ${nJac}`}
                    >
                      {jaccardJournals.map((col, j) => {
                        const x = 66 + j * 29 + 13.5;
                        const active = hoveredCell?.j === j;
                        return (
                          <text
                            key={`col-${col.per_id}`}
                            x={x}
                            y={42}
                            textAnchor="start"
                            transform={`rotate(-45 ${x} 42)`}
                            fontSize="10"
                            fontWeight={active ? 700 : 600}
                            fontFamily="JetBrains Mono, monospace"
                            fill={
                              active
                                ? darkMode
                                  ? '#2DD4BF'
                                  : '#0F766E'
                                : darkMode
                                ? '#CBD5E1'
                                : '#334155'
                            }
                          >
                            {col.sigla}
                          </text>
                        );
                      })}

                      {jaccardJournals.map((row, i) => {
                        const y = 48 + i * 27;
                        const rowActive = hoveredCell?.i === i;
                        return (
                          <g key={`row-${row.per_id}`}>
                            <text
                              x={58}
                              y={y + 16.5}
                              textAnchor="end"
                              fontSize="10"
                              fontWeight={rowActive ? 700 : 600}
                              fontFamily="JetBrains Mono, monospace"
                              fill={
                                rowActive
                                  ? darkMode
                                    ? '#2DD4BF'
                                    : '#0F766E'
                                  : darkMode
                                  ? '#CBD5E1'
                                  : '#334155'
                              }
                            >
                              {row.sigla}
                            </text>

                            {(jaccardMatrix[i] ?? []).map((cell, j) => {
                              const x = 66 + j * 29;
                              const isDiag = cell.value === null;
                              const isHover = hoveredCell?.i === i && hoveredCell?.j === j;
                              const color = isDiag
                                ? {
                                    fill: darkMode ? '#1C2533' : '#F1F5F9',
                                    text: darkMode ? '#94A3B8' : '#64748B',
                                  }
                                : jaccardColor(cell.value ?? 0, jaccardMaxVal, darkMode);

                              return (
                                <g
                                  key={`cell-${i}-${j}`}
                                  className="cursor-crosshair"
                                  onMouseEnter={() => setHoveredCell({ i, j })}
                                  onMouseLeave={() => setHoveredCell(null)}
                                >
                                  <rect
                                    x={x}
                                    y={y}
                                    width={27}
                                    height={25}
                                    rx={2.5}
                                    fill={color.fill}
                                    stroke={
                                      isHover
                                        ? darkMode
                                          ? '#FCD34D'
                                          : '#0F172A'
                                        : darkMode
                                        ? '#263244'
                                        : '#E2E8F0'
                                    }
                                    strokeWidth={isHover ? 1.6 : 0.6}
                                  />
                                  <text
                                    x={x + 13.5}
                                    y={y + 16}
                                    textAnchor="middle"
                                    fontSize={isDiag ? '11' : '9.5'}
                                    fontWeight={isDiag ? 500 : 600}
                                    fontFamily="JetBrains Mono, monospace"
                                    fill={color.text}
                                  >
                                    {isDiag ? '—' : (cell.value ?? 0).toFixed(2).slice(1)}
                                  </text>
                                </g>
                              );
                            })}
                          </g>
                        );
                      })}

                      <g transform={`translate(56, ${48 + nJac * 27 + 12})`}>
                        <text
                          x={0}
                          y={12}
                          fontSize="10"
                          fontWeight="600"
                          fontFamily="IBM Plex Sans, sans-serif"
                          fill={darkMode ? '#94A3B8' : '#475569'}
                        >
                          Jaccard:
                        </text>
                        {(() => {
                          const s = jaccardMaxVal / 5;
                          const fmt = (v: number) => v.toFixed(2).replace('.', ',');
                          return [
                            { color: darkMode ? JACCARD_ZERO_DARK.fill : JACCARD_ZERO_LIGHT.fill, label: '0,00' },
                            { color: JACCARD_STOPS[0], label: `>0–${fmt(s)}` },
                            { color: JACCARD_STOPS[1], label: `${fmt(s)}–${fmt(s * 2)}` },
                            { color: JACCARD_STOPS[2], label: `${fmt(s * 2)}–${fmt(s * 3)}` },
                            { color: JACCARD_STOPS[3], label: `${fmt(s * 3)}–${fmt(s * 4)}` },
                            { color: JACCARD_STOPS[4], label: `≥${fmt(s * 4)}` },
                          ];
                        })().map((step, idx) => (
                          <g key={step.label} transform={`translate(${52 + idx * 82}, 0)`}>
                            <rect
                              x={0}
                              y={2}
                              width={13}
                              height={11}
                              rx={2}
                              fill={step.color}
                              stroke={darkMode ? '#36455B' : '#CBD5E1'}
                              strokeWidth={0.7}
                            />
                            <text
                              x={17}
                              y={11}
                              fontSize="9.5"
                              fontFamily="JetBrains Mono, monospace"
                              fill={darkMode ? '#CBD5E1' : '#334155'}
                            >
                              {step.label}
                            </text>
                          </g>
                        ))}
                      </g>
                    </svg>
                  </div>
                </div>
              )}

              <div
                className="px-4 py-2 border-t sg-tabular text-[11px] text-[var(--sg-fg-muted)] flex flex-wrap items-center justify-between gap-2"
                style={{
                  backgroundColor: 'var(--sg-bg-subtle)',
                  borderColor: 'var(--sg-border-default)',
                }}
              >
                <span className="font-medium text-[var(--sg-fg-secondary)]">
                  {cartographicFooter}
                </span>
                <span>DIAGONAL NEUTRA (—) · ESCALA SCIENTIAGRAPH (#18A391 → #B06D20)</span>
              </div>
            </section>
          )}

          {/* ABA 3: QUADRO ABDUTIVO */}
          {activeTab === 'abdutivo' && (
            <section aria-label="Quadro de síntese abdutiva" className="space-y-4">
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {(abductiveData?.blocks ?? []).map((block) => {
                  const styleByVariant = {
                    navy: {
                      stratumClass: 'sg-stratum-navy',
                      borderStyle: 'solid' as const,
                      borderColor: 'var(--sg-border-default)',
                      bg: 'var(--sg-bg-surface)',
                      headerBg: 'var(--sg-bg-selected)',
                      titleColor: 'var(--sg-brand-primary)',
                      badgeBg: 'var(--sg-brand-primary)',
                      badgeFg: '#FFFFFF',
                      Icon: Scale,
                    },
                    teal: {
                      stratumClass: 'sg-stratum-teal',
                      borderStyle: 'solid' as const,
                      borderColor: 'var(--sg-border-default)',
                      bg: 'var(--sg-bg-surface)',
                      headerBg: darkMode ? '#11292A' : '#F0FDFA',
                      titleColor: 'var(--sg-brand-accent-text)',
                      badgeBg: '#0F766E',
                      badgeFg: '#FFFFFF',
                      Icon: Lightbulb,
                    },
                    amber: {
                      stratumClass: 'sg-stratum-amber',
                      borderStyle: 'solid' as const,
                      borderColor: 'var(--sg-status-warn-border)',
                      bg: 'var(--sg-bg-surface)',
                      headerBg: 'var(--sg-status-warn-bg)',
                      titleColor: 'var(--sg-status-warn-fg)',
                      badgeBg: '#B45309',
                      badgeFg: '#FFFFFF',
                      Icon: AlertTriangle,
                    },
                    dashed: {
                      stratumClass: '',
                      borderStyle: 'dashed' as const,
                      borderColor: 'var(--sg-status-ai-border)',
                      bg: 'var(--sg-bg-surface)',
                      headerBg: 'var(--sg-status-ai-bg)',
                      titleColor: 'var(--sg-status-ai-fg)',
                      badgeBg: '#4F46E5',
                      badgeFg: '#FFFFFF',
                      Icon: FlaskConical,
                    },
                  }[block.variante];

                  const Icon = styleByVariant.Icon;

                  return (
                    <article
                      key={block.id}
                      className={`${styleByVariant.stratumClass} rounded-[8px] border overflow-hidden flex flex-col`}
                      style={{
                        backgroundColor: styleByVariant.bg,
                        borderColor: styleByVariant.borderColor,
                        borderStyle: styleByVariant.borderStyle,
                      }}
                    >
                      <div
                        className="px-4 py-3 border-b flex items-start justify-between gap-2"
                        style={{
                          backgroundColor: styleByVariant.headerBg,
                          borderColor:
                            block.variante === 'dashed'
                              ? 'var(--sg-status-ai-border)'
                              : 'var(--sg-border-default)',
                          borderBottomStyle: styleByVariant.borderStyle,
                        }}
                      >
                        <div>
                          <div
                            className="flex items-center gap-2 text-[14.5px] font-semibold"
                            style={{ color: styleByVariant.titleColor }}
                          >
                            <Icon className="w-4 h-4 shrink-0" />
                            <span>{block.titulo}</span>
                          </div>
                          <p className="text-[12px] text-[var(--sg-fg-secondary)] mt-0.5">
                            {block.subtitulo}
                          </p>
                        </div>
                        <span
                          className="sg-tabular rounded-[4px] px-2 py-0.5 text-[11px] font-semibold shrink-0"
                          style={{
                            backgroundColor: styleByVariant.badgeBg,
                            color: styleByVariant.badgeFg,
                          }}
                        >
                          {block.itens.length} itens
                        </span>
                      </div>

                      <div className="p-4 space-y-3 flex-1">
                        {block.itens.map((item) => (
                          <div
                            key={item.codigo}
                            className="rounded-[6px] border p-3"
                            style={{
                              backgroundColor: 'var(--sg-bg-canvas)',
                              borderColor: 'var(--sg-border-default)',
                              borderStyle: block.variante === 'dashed' ? 'dashed' : 'solid',
                            }}
                          >
                            <div className="flex items-center justify-between gap-2 mb-1">
                              <span
                                className="sg-tabular text-[11.5px] font-semibold"
                                style={{ color: styleByVariant.titleColor }}
                              >
                                {item.codigo}
                              </span>
                              <span className="sg-tabular text-[11px] text-[var(--sg-fg-muted)]">
                                {item.evidencia_ref}
                              </span>
                            </div>
                            <h3 className="text-[13.5px] font-semibold text-[var(--sg-fg-primary)]">
                              {item.titulo}
                            </h3>
                            <p className="text-[12.5px] text-[var(--sg-fg-secondary)] leading-relaxed mt-1">
                              {item.descricao}
                            </p>
                          </div>
                        ))}
                      </div>
                    </article>
                  );
                })}
              </div>

              <div
                className="rounded-[6px] border px-4 py-2 sg-tabular text-[11.5px] text-[var(--sg-fg-muted)] flex flex-wrap items-center justify-between gap-2"
                style={{
                  backgroundColor: 'var(--sg-bg-subtle)',
                  borderColor: 'var(--sg-border-default)',
                }}
              >
                <span>{cartographicFooter}</span>
                <span>QUADRO ABDUTIVO · RASTREABILIDADE GOLD</span>
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
};
