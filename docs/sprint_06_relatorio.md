# Relatório do Sprint 6 (Final) — Interface Local Streamlit, Visualizações Científicas (300 DPI) e Fechamento

- **Projeto:** ScientiaGraph — Plataforma de Curadoria e Análise de Redes Científicas (PBL 3 — PPGCI/UFES)
- **Camadas cobertas:** Interface local (`src/scientiagraph/ui/`) integrada a Bronze, Silver, Semântica (Ollama) e Gold (Redes, Jaccard, Gephi, Sensibilidade, Modelo Nulo e Interpretação Abdutiva)
- **Status:** Concluído (22/22 testes automatizados aprovados, incluindo teste headless `AppTest` de todas as 10 telas sem exceções)

---

## 1. Procedimentos Implementados

### 1.1 Visualizações Científicas Interativas e 300 DPI (`src/scientiagraph/ui/visualizations.py`)
- **`make_plotly_movement_network`**: gera a visualização interativa direcionada de qualquer transição do esquema temporal ativo, preservando as coordenadas fixas travadas em `gold_layout_no` e escalas globais idênticas de nós (artigos distintos nos dois períodos) e espessura/opacidade de arestas (autores distintos, sem autolaços).
- **`export_matplotlib_4_networks_panel`**: exporta painel comparativo `2×2` em **300 DPI** (`redes_movimentacao_4_paineis.png`) das 4 redes direcionadas com posições idênticas dos 17 periódicos e escala comparável.
- **`make_plotly_jaccard_heatmap`** e **`export_matplotlib_jaccard_heatmap`**: produzem o mapa de calor interativo (Plotly) e de alta resolução (Matplotlib **300 DPI**, `matriz_jaccard_17x17.png`) no padrão visual do projeto (paleta Viridis, diagonal `—`, periódicos sem dados auditados sinalizados explicitamente como `s/d` em branco, preservando `N_A`, `N_B`, interseção, união e coeficiente de sobreposição).

### 1.2 Interface Local Streamlit com as 10 Telas Obrigatórias (§12)
- **`src/scientiagraph/ui/pages_curation.py` (Telas 1 a 6):**
  1. **Dashboard de qualidade:** KPIs do corpus, tabela de completude por periódico (DOI, afiliação, ORCID, palavras-chave, seções fronteiriças e alerta de viés institucional `< 50%`), gráficos Plotly de completude e evolução anual 2015–2025, e tabela filtrável de `achado_validacao` (`VAL-001`..`VAL-014`).
  2. **Importação e gestão do corpus:** formulário idempotente para execução dos Sprints 1 e 2, inventário Bronze (`bronze_arquivo` + SHA-256 + duplicatas), histórico `execucao_pipeline` e registro interativo de decisões sobre `divergencia_metodologica`.
  3. **Explorador de registros:** filtros por periódico, ano, título/DOI/ID editorial, autor e palavra-chave, com inspeção lado a lado de `registro_editorial_original` (observado), `artigo` (Silver normalizado), os 6 campos obrigatórios de proveniência do Bloco II, ocorrências de autoria, palavras-chave e payload JSON bruto da Camada Bronze.
  4. **Desambiguação de autores:** fila filtrável de candidatos multi-evidência (`candidato_reconciliacao`), exibição de evidências determinísticas e eventual sugestão IA somente leitura, adjudicação humana (**Aprovar / Rejeitar / Adiar**) gravada de modo reversível em `decisao_curadoria`, e reexecução determinística sob demanda.
  5. **Reconciliação institucional:** fila de candidatos institucionais, visualização de vínculos discentes (`eh_vinculo_discente = 1`), painel bidirecional **OpenRefine** (exportação de CSVs com IDs estáveis, upload/importação de CSV reconciliado e upload/versionamento de histórico JSON) e assistência semântica opcional via **Ollama** com guarda de memória sem swap.
  6. **Curadoria temática:** cadastro de categorias no vocabulário controlado (`categoria_tematica`), mapeamento auditável `termo_autoridade → cat_id` (propagado a `palavra_chave` com log em `decisao_curadoria`), fila de equivalências terminológicas e visualização dos termos compostos preservados sem cisão automática (`flag_termo_composto = 1`).
- **`src/scientiagraph/ui/pages_analysis.py` (Telas 7 a 10):**
  7. **Configuração da análise temporal:** listagem dos esquemas de `esquema_periodizacao`, criação de esquemas personalizados validados contra sobreposição de anos (`save_custom_periodization_scheme`) e execução configurável dos Sprints 3 (Gold/Gephi com recortes `only_orcid` / `only_strict_6`) e 5 (análises complementares, permutações PCG64, semente, peso fracionado e inclusão/exclusão de vínculos discentes).
  8. **Visualizações de redes e matrizes:** 4 abas integrando as 4 redes direcionadas interativas, o mapa de calor Jaccard 17×17 + tabela completa de pares, os painéis do Sprint 5 (trajetórias, modelo nulo com z-score/p-valor, endogenia editorial, sensibilidade e coautoria × circulação) e o ambiente de **Interpretação Abdutiva** (separando explicitamente evidências empíricas, hipótese explicativa, hipóteses concorrentes e testes complementares).
  9. **Histórico de decisões:** consulta integral de `decisao_curadoria`, `historico_openrefine`, `divergencia_metodologica` e `cache_semantico_llm`, além de formulário interativo de **reversão auditável** (`revert_curation_decision`, Princípio 9).
  10. **Exportação de dados e relatórios:** geração/download de figuras 300 DPI (PNG), pacote ZIP completo de Gold + Gephi (`GEXF`, `GraphML`, `CSV`, `Parquet`), regeração do pacote de revisão humana (XLSX) e CSVs do OpenRefine, download do quadro abdutivo (Markdown) e do **Relatório de Reprodutibilidade** (`build_reproducibility_report_markdown`).
- **`src/scientiagraph/ui/app.py`** e **`scripts/run_scientiagraph_ui.ps1`**: aplicação principal com barra lateral de navegação, seletor de banco SQLite (`SCIENTIAGRAPH_DB`) e monitoramento em tempo real de RAM disponível (guarda sem swap).
- **Novo subcomando CLI (`export-figures`)** em `src/scientiagraph/cli.py` para geração reproduzível em linha de comando das figuras 300 DPI, além da remoção de definição duplicada de `run_sprint5_analytics_pipeline`.

---

## 2. Arquivos Produzidos e Atualizados

| Arquivo | Finalidade |
|---|---|
| `src/scientiagraph/ui/__init__.py` | Pacote da camada de interface e visualizações |
| `src/scientiagraph/ui/visualizations.py` | Construtores Plotly e exportadores Matplotlib 300 DPI |
| `src/scientiagraph/ui/pages_curation.py` | Telas 1 a 6 (§12) e helpers testáveis de curadoria temática |
| `src/scientiagraph/ui/pages_analysis.py` | Telas 7 a 10 (§12), periodização customizada e relatório de reprodutibilidade |
| `src/scientiagraph/ui/app.py` | Aplicação principal Streamlit |
| `scripts/run_scientiagraph_ui.ps1` | Script PowerShell de inicialização local da interface |
| `src/scientiagraph/cli.py` | Adição do subcomando `export-figures` e limpeza estrutural |
| `tests/test_sprint6_ui_and_visualizations.py` | Testes de Plotly/Matplotlib 300 DPI, helpers e `AppTest` das 10 telas |
| `data/gold/bienal_2016_2025/figuras/redes_movimentacao_4_paineis.png` | Figura real 300 DPI — 4 redes comparáveis (`bienal_2016_2025`) |
| `data/gold/bienal_2016_2025/figuras/matriz_jaccard_17x17.png` | Figura real 300 DPI — Matriz Jaccard 17×17 (`bienal_2016_2025`) |
| `data/gold/qualis_2015_2025/figuras/redes_movimentacao_4_paineis.png` | Figura real 300 DPI — 4 redes comparáveis (`qualis_2015_2025`) |
| `data/gold/qualis_2015_2025/figuras/matriz_jaccard_17x17.png` | Figura real 300 DPI — Matriz Jaccard 17×17 (`qualis_2015_2025`) |
| `README.md` | Documentação completa da plataforma (Sprints 1 a 6) |
| `docs/sprint_06_relatorio.md` | Este relatório |

---

## 3. Testes Automatizados Executados

- **Comando:** `.\.venv\Scripts\pytest.exe -v`
- **Resultado:** **22 passed, 0 failed, 0 warnings** cobrindo todos os Sprints 1 a 6:
  - `test_visualizations_plotly_and_matplotlib_300dpi`: valida geração de figuras Plotly e PNGs válidos (`\x89PNG`) em alta resolução.
  - `test_thematic_curation_and_custom_periodization_helpers`: valida criação de categorias temáticas, mapeamento reversível de termos, criação de esquemas temporais customizados, bloqueio de sobreposição de anos e relatório de reprodutibilidade.
  - `test_streamlit_app_renders_all_10_pages_without_exceptions`: percorre todas as 10 telas no `streamlit.testing.v1.AppTest` contra um banco SQLite populado pelos Sprints 1–3, verificando zero exceções em qualquer tela.
- **Inspeção visual das figuras reais:** ambas as figuras 300 DPI de `bienal_2016_2025` foram verificadas visualmente (diagonal `—`, `s/d` em branco para `PCI` e `EMQ`, rótulos legíveis e layout circular fixo idêntico nos 4 painéis).

---

## 4. Limitações Identificadas e Próximos Passos do Pesquisador

1. **Conclusão do corpus de 17 periódicos (`DIV-M3` e `DIV-M4`):** a base operacional (`data/scientiagraph.db`) mantém os 15 periódicos auditados conforme decisão formal do pesquisador. Assim que as planilhas auditadas de *Em Questão*, *Perspectivas em Ciência da Informação* e a nova auditoria de *Ciência da Informação* estiverem prontas, basta reexecutar a ingestão idempotente pela **Tela 2** (ou `ingest-validate`) e recalcular os Sprints 2, 3, 5 e `export-figures`.
2. **Curadoria humana de anomalias e reconciliação:**
   - Adjudicar os 2 conflitos `VAL-008` (`TINF-5961` e `P2P-6844`), 13 pares de duplicatas bibliográficas e 122 seções fronteiriças (`VAL-011`) usando `data/revisao_humana/pacote_validacao_humana_sprint1.xlsx` ou as telas da interface.
   - Conduzir a desambiguação humana dos candidatos multi-evidência de autores (**Tela 4**), a reconciliação institucional via **OpenRefine** (**Tela 5**) e a definição do vocabulário temático (**Tela 6**).
3. **Execução do Ollama local:** o equipamento atual dispõe de ~5,8 GB de RAM física total (com ~680 MB livres sob carga observada no Sprint 4); a guarda sem swap (`memory_guard.py`) interrompe chamadas automaticamente quando a RAM livre cai abaixo de `min_free_ram_mb`, exigindo fechar aplicativos pesados ou executar em máquina com maior folga de memória caso deseje utilizar a assistência semântica local.
