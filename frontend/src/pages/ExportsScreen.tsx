import React, { useCallback, useEffect, useState } from 'react';
import {
  Download,
  FileCode2,
  FileSpreadsheet,
  FileText,
  Network,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { downloadApiExport, fetchExportCatalog } from '../lib/api';
import type { ExportCatalogResponse } from '../shared/types';
import {
  ApiErrorBanner,
  LayerTag,
  SeverityBadge,
  SkeletonPanel,
} from '../components/EpistemicPrimitives';

interface ExportsScreenProps {
  onNavigateNetworks: () => void;
}

export const ExportsScreen: React.FC<ExportsScreenProps> = ({ onNavigateNetworks }) => {
  const [esquemaId, setEsquemaId] = useState<string>('bienal_2016_2025');
  const [catalog, setCatalog] = useState<ExportCatalogResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [downloadingFmt, setDownloadingFmt] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchExportCatalog(esquemaId);
      setCatalog(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Falha ao carregar catálogo de exportação.');
    } finally {
      setLoading(false);
    }
  }, [esquemaId]);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  const triggerDownload = async (fmt: string, fallbackName: string) => {
    setDownloadingFmt(fmt);
    setError(null);
    try {
      await downloadApiExport(fmt, esquemaId, fallbackName);
    } catch (err) {
      setError(err instanceof Error ? err.message : `Falha ao gerar ${fmt}.`);
    } finally {
      setDownloadingFmt(null);
    }
  };

  if (loading && !catalog) {
    return <SkeletonPanel rows={6} label="Verificando artefatos reproduzíveis disponíveis..." />;
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <LayerTag layer="gold" />
            <span className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
              GEPHI (.GEXF/.GRAPHML) · OPENREFINE CSV · PDF A4 · DOCX WORD · MANIFESTO JSON
            </span>
          </div>
          <h1 className="text-[20px] font-semibold tracking-tight text-[var(--sg-fg-primary)]">
            Exportação Científica &amp; Pacotes Reprodutíveis
          </h1>
          <p className="text-[13.5px] text-[var(--sg-fg-secondary)] mt-0.5">
            Exporte diretamente do banco ativo (SQLite ou Supabase) os pacotes de grafos, tabelas OpenRefine e relatórios metodológicos A4 assinados pelo hash de configuração.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {catalog && catalog.schemes.length > 0 && (
            <select
              aria-label="Selecionar esquema para exportação"
              value={esquemaId}
              onChange={(e) => setEsquemaId(e.target.value)}
              className="rounded-[6px] border px-3 py-1.5 text-[12.5px] sg-tabular"
              style={{
                backgroundColor: 'var(--sg-bg-surface)',
                borderColor: 'var(--sg-border-strong)',
                color: 'var(--sg-fg-primary)',
              }}
            >
              {catalog.schemes.map((s) => (
                <option key={s.esquema_id} value={s.esquema_id}>
                  {s.esquema_id} — {s.nome}
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            onClick={() => void loadCatalog()}
            className="inline-flex items-center gap-1 rounded-[6px] border px-2.5 py-1.5 text-[12px] cursor-pointer"
            style={{ borderColor: 'var(--sg-border-default)' }}
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Atualizar</span>
          </button>
        </div>
      </div>

      {error && <ApiErrorBanner message={error} onRetry={() => void loadCatalog()} />}

      {/* Selo de proveniência do snapshot */}
      {catalog && (
        <div
          className="rounded-[8px] border p-4 flex flex-wrap items-center justify-between gap-3"
          style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
        >
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="w-5 h-5 text-[var(--sg-brand-accent-text)]" />
            <div>
              <div className="text-[13.5px] font-semibold text-[var(--sg-fg-primary)]">
                Snapshot Ativo · {catalog.periodicos_ativos} periódicos · {catalog.artigos.toLocaleString('pt-BR')} artigos · {catalog.decisoes_ativas} decisões DEC ativas
              </div>
              <div className="sg-tabular text-[11.5px] text-[var(--sg-fg-muted)]">
                VERSÃO: {catalog.version} · ESQUEMA: {catalog.esquema_id} · HASH: {catalog.config_hash} · UTC: {catalog.utc.slice(0, 19)}Z
              </div>
            </div>
          </div>
          <SeverityBadge
            severity={catalog.gold_ready ? 'info' : 'alerta'}
            label={catalog.gold_ready ? 'Camada Gold pronta para Gephi' : 'Gold pendente para este esquema'}
          />
        </div>
      )}

      {/* Cards de Exportação */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* 1. Relatório de Reprodutibilidade */}
        <article
          className="sg-stratum-gold rounded-[8px] border p-4 flex flex-col justify-between gap-4"
          style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
        >
          <div>
            <div className="flex items-center gap-2 text-[14.5px] font-semibold text-[var(--sg-fg-primary)]">
              <FileText className="w-4 h-4 text-[var(--sg-brand-primary)]" />
              <span>Relatório de Reprodutibilidade &amp; Auditoria Metodológica</span>
            </div>
            <p className="text-[12.5px] text-[var(--sg-fg-secondary)] mt-1 leading-relaxed">
              Consolida hash de configuração, métricas de cobertura por periódico, ressalvas &lt; 50%, decisões humanas aplicadas e síntese do esquema <span className="sg-tabular">{esquemaId}</span>.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {[
              { fmt: 'reproducibility-pdf', label: 'Baixar PDF A4', file: `reprodutibilidade_${esquemaId}.pdf` },
              { fmt: 'reproducibility-docx', label: 'Baixar Word (.docx)', file: `reprodutibilidade_${esquemaId}.docx` },
              { fmt: 'reproducibility-md', label: 'Baixar Markdown (.md)', file: `reprodutibilidade_${esquemaId}.md` },
            ].map((b) => (
              <button
                key={b.fmt}
                type="button"
                disabled={downloadingFmt !== null}
                onClick={() => void triggerDownload(b.fmt, b.file)}
                className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12px] font-semibold cursor-pointer hover:bg-[var(--sg-bg-hover)] disabled:opacity-45"
                style={{ borderColor: 'var(--sg-border-strong)', color: 'var(--sg-brand-primary)' }}
              >
                <Download className="w-3.5 h-3.5" />
                <span>{downloadingFmt === b.fmt ? 'Gerando...' : b.label}</span>
              </button>
            ))}
          </div>
        </article>

        {/* 2. Quadro Abdutivo */}
        <article
          className="sg-stratum-teal rounded-[8px] border p-4 flex flex-col justify-between gap-4"
          style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
        >
          <div>
            <div className="flex items-center gap-2 text-[14.5px] font-semibold text-[var(--sg-fg-primary)]">
              <FileText className="w-4 h-4 text-[var(--sg-brand-accent-text)]" />
              <span>Quadro de Interpretação Abdutiva (Bloco I–V)</span>
            </div>
            <p className="text-[12.5px] text-[var(--sg-fg-secondary)] mt-1 leading-relaxed">
              Exporta os 4 blocos estruturados: evidências empíricas observadas, hipóteses principais, hipóteses concorrentes e testes complementares pendentes.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {[
              { fmt: 'abductive-pdf', label: 'Baixar PDF A4', file: 'quadro_abdutivo.pdf' },
              { fmt: 'abductive-docx', label: 'Baixar Word (.docx)', file: 'quadro_abdutivo.docx' },
              { fmt: 'abductive-md', label: 'Baixar Markdown (.md)', file: 'quadro_abdutivo.md' },
            ].map((b) => (
              <button
                key={b.fmt}
                type="button"
                disabled={downloadingFmt !== null}
                onClick={() => void triggerDownload(b.fmt, b.file)}
                className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-1.5 text-[12px] font-semibold cursor-pointer hover:bg-[var(--sg-bg-hover)] disabled:opacity-45"
                style={{ borderColor: 'var(--sg-border-strong)', color: 'var(--sg-brand-accent-text)' }}
              >
                <Download className="w-3.5 h-3.5" />
                <span>{downloadingFmt === b.fmt ? 'Gerando...' : b.label}</span>
              </button>
            ))}
          </div>
        </article>

        {/* 3. Pacote Gold & Gephi */}
        <article
          className="sg-stratum-gold rounded-[8px] border p-4 flex flex-col justify-between gap-4"
          style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
        >
          <div>
            <div className="flex items-center gap-2 text-[14.5px] font-semibold text-[var(--sg-fg-primary)]">
              <Network className="w-4 h-4 text-[var(--sg-brand-primary)]" />
              <span>Pacote Gold para Gephi (.gexf · .graphml · CSV)</span>
            </div>
            <p className="text-[12.5px] text-[var(--sg-fg-secondary)] mt-1 leading-relaxed">
              Contém nós em coordenadas fixas, arestas direcionadas de circulação por transição (sem autolaços) e matriz de Jaccard para importação direta no Gephi.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={downloadingFmt !== null || !catalog?.gold_ready}
              onClick={() => void triggerDownload('gold-gephi-zip', `scientiagraph_gold_gephi_${esquemaId}.zip`)}
              className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-2 text-[12.5px] font-semibold text-white cursor-pointer disabled:opacity-40"
              style={{ backgroundColor: 'var(--sg-brand-primary)' }}
            >
              <Download className="w-3.5 h-3.5" />
              <span>{downloadingFmt === 'gold-gephi-zip' ? 'Empacotando ZIP...' : 'Baixar Pacote Gold/Gephi (.zip)'}</span>
            </button>
            <button
              type="button"
              onClick={onNavigateNetworks}
              className="text-[12px] font-medium text-[var(--sg-brand-accent-text)] hover:underline cursor-pointer"
            >
              Pré-visualizar na Tela 8 →
            </button>
          </div>
        </article>

        {/* 4. Pacote OpenRefine + Manifesto JSON */}
        <article
          className="sg-stratum-silver rounded-[8px] border p-4 flex flex-col justify-between gap-4"
          style={{ backgroundColor: 'var(--sg-bg-surface)', borderColor: 'var(--sg-border-default)' }}
        >
          <div>
            <div className="flex items-center gap-2 text-[14.5px] font-semibold text-[var(--sg-fg-primary)]">
              <FileSpreadsheet className="w-4 h-4 text-[var(--sg-brand-accent-text)]" />
              <span>Tabelas OpenRefine (CSV UTF-8) &amp; Manifesto JSON</span>
            </div>
            <p className="text-[12.5px] text-[var(--sg-fg-secondary)] mt-1 leading-relaxed">
              Exporta tabelas Silver (`artigos`, `autores`, `instituicoes`, `palavras_chave`) prontas para OpenRefine, além do manifesto JSON com todas as decisões <span className="sg-tabular">DEC-xxxx</span> ativas.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={downloadingFmt !== null}
              onClick={() => void triggerDownload('openrefine-zip', 'scientiagraph_openrefine_csvs.zip')}
              className="inline-flex items-center gap-1.5 rounded-[6px] px-3.5 py-2 text-[12.5px] font-semibold text-white cursor-pointer disabled:opacity-45"
              style={{ backgroundColor: '#0F766E' }}
            >
              <Download className="w-3.5 h-3.5" />
              <span>{downloadingFmt === 'openrefine-zip' ? 'Gerando CSVs...' : 'Baixar OpenRefine CSVs (.zip)'}</span>
            </button>

            <button
              type="button"
              disabled={downloadingFmt !== null}
              onClick={() => void triggerDownload('manifest-json', `manifesto_scientiagraph_${esquemaId}.json`)}
              className="inline-flex items-center gap-1.5 rounded-[6px] border px-3 py-2 text-[12px] font-semibold cursor-pointer hover:bg-[var(--sg-bg-hover)] disabled:opacity-45"
              style={{ borderColor: 'var(--sg-border-strong)', color: 'var(--sg-fg-primary)' }}
            >
              <FileCode2 className="w-3.5 h-3.5" />
              <span>{downloadingFmt === 'manifest-json' ? 'Gerando...' : 'Manifesto JSON'}</span>
            </button>
          </div>
        </article>
      </div>
    </div>
  );
};
