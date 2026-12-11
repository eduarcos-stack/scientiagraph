# Briefing Técnico e Especificação de Frontend — ScientiaGraph (para Google AI Studio)

**Objetivo deste documento:** fornecer ao **Google AI Studio** toda a especificação funcional, visual, estrutural e de contratos de dados da plataforma **ScientiaGraph** para concepção de um **frontend moderno, multi-página e responsivo**, garantindo **máxima compatibilidade arquitetural** para posterior integração direta ao backend Python já implementado (`SQLite` local + `Supabase PostgreSQL 17`).

---

## 1. Visão Geral do Projeto

### 1.1 Identidade e contexto científico
O **ScientiaGraph** é uma plataforma computacional modular, auditável, reversível e reprodutível construída para o **PBL 3** da disciplina *Análise de Redes Sociais e de Informação* (ARSI — PPGCI/UFES).

A plataforma investiga a **circulação longitudinal de autores, instituições e temas** entre **17 periódicos brasileiros da Ciência da Informação (2015–2025)**, com recorte analítico principal em 5 biênios (**2016–2025**: `P1` a `P5`) e preservação integral de 2015 na base.

### 1.2 Volume real do corpus consolidado (snapshot atual no Supabase)
Use estes números reais como referência de escala visual (paginação, densidade de tabelas, labels e mocks realistas):
- **17 / 17** periódicos ativos do núcleo (incluindo **6 / 6** do subconjunto estrito Qualis A1/A2 nos dois ciclos)
- **1.284** arquivos originais inventariados na Camada Bronze com `SHA-256` (`72.796` linhas brutas)
- **7.207** artigos na Camada Silver (**7.196** elegíveis · **11** inelegíveis reversíveis)
- **476** fascículos editoriais (450 com URL direta no portal OJS)
- **17.320** ocorrências de autoria · **15.527** vínculos institucionais
- **12.795** autores (autoridade) · **4.645** instituições · **47.375** palavras-chave (`18.435` termos normalizados)
- **3.462** achados determinísticos de validação (`VAL-001` a `VAL-014`) · **2** erros críticos abertos (`VAL-008`)
- **6.658** candidatos de reconciliação · **4.867** movimentações autorais (`bienal_2016_2025`) · Matriz de Jaccard **17 × 17**

### 1.3 Princípios obrigatórios que a interface DEVE respeitar (Regras de Ouro)
1. **Preservação dos originais:** sempre exibir o dado **observado (`*_original`)** separado do **normalizado (`*_normalizado`)** — nunca sobrescrever nem ocultar o texto original.
2. **IA nunca altera o corpus canônico:** qualquer sugestão de IA (Ollama) ou API externa (ROR, ORCID, Crossref, OpenAlex) aparece em painel **somente leitura** e exige **aprovação humana explícita** com **justificativa obrigatória**.
3. **Nunca fundir autores automaticamente** por coincidência de nome ou recomendação de IA.
4. **Ausência ≠ evidência negativa (Princípio 8):** valores ausentes (`NULL`, `"ausente na fonte"`) devem ser apresentados com selo neutro (*"Ausente na fonte"*), jamais como zero estatístico ou erro genérico; periódicos com cobertura de afiliação `< 50%` (caso de *Em Questão*: `27,39%`) recebem badge explícito **`ALERTA VIÉS (<50%)`**.
5. **Reversibilidade integral:** toda ação de curadoria envia `responsavel` (pré-preenchido com o revisor logado) + `justificativa`, retorna um `decisao_id` (ex.: `DEC-xxxx`) e oferece link direto para reversão na **Tela 9**.
6. **Interpretação abdutiva rigorosa:** separar visualmente em 4 blocos distintos: *(1) Evidências empíricas*, *(2) Hipótese explicativa*, *(3) Hipóteses concorrentes* e *(4) Testes complementares*.

---

## 2. Stack Recomendada e Contrato de Compatibilidade com o Backend

> **ATENÇÃO CRÍTICA PARA O GOOGLE AI STUDIO:** O backend científico inteiro já existe em **Python** (42 módulos testados com 35 testes `pytest`, rodando sobre **SQLite** e **Supabase PostgreSQL 17** com **Row Level Security [RLS] fechado** — `REVOKE ALL FROM anon, authenticated`).

Para que o código gerado no Google AI Studio seja plugado sem retrabalho ao nosso backend Python (via uma camada fina **FastAPI** em `src/scientiagraph/api/`):

### 2.1 Stack do Frontend (obrigatória)
- **Framework:** `React 19` + `TypeScript` (strict) + `Vite`
- **Estilização:** `Tailwind CSS` (limpo, utilitário, sem dependências proprietárias)
- **Roteamento:** `react-router-dom` (rotas reais por página, ex.: `/dashboard`, `/corpus`, `/explorer`, `/curation/studio`, etc.)
- **Ícones:** `lucide-react`
- **Gráficos & Redes:** `recharts` (barras, séries, correlações) + componente SVG/Canvas customizado ou `d3` / `plotly.js` para as **4 redes direcionadas com coordenadas fixas `(x, y)`** e para o **Mapa de Calor Jaccard 17×17** (com diagonal `—`).

### 2.2 Regras obrigatórias de arquitetura do código gerado
1. **NÃO usar SDK direto do Supabase no frontend** (as 29 tabelas bloqueiam `anon`/`authenticated` por RLS) e **NÃO acoplar chaves de API (Gemini/OpenAI/Supabase)** no código do navegador.
2. **Isolamento total da camada de dados:**
   - Criar `src/types/scientiagraph.ts` com todas as interfaces TypeScript das entidades, respostas e payloads.
   - Criar `src/services/api.ts` centralizando todas as chamadas REST (`GET`/`POST`/`PUT`) para `import.meta.env.VITE_API_BASE_URL || "/api/v1"`, enviando header `Authorization: Bearer <token>` e `X-ScientiaGraph-Reviewer: <revisor>`.
   - Criar `src/services/mockData.ts` com dados realistas de demonstração (baseados nos números reais acima) acionado por flag `VITE_USE_MOCK=true` para visualização imediata dentro do AI Studio — **nenhum dado mockado pode ficar misturado dentro dos componentes visuais**.
3. **Estrutura de pastas esperada no projeto gerado:**
   ```text
   frontend/
   ├── index.html
   ├── package.json
   ├── vite.config.ts
   ├── tailwind.config.ts
   └── src/
       ├── main.tsx
       ├── App.tsx
       ├── types/scientiagraph.ts
       ├── services/
       │   ├── api.ts
       │   └── mockData.ts
       ├── context/AuthContext.tsx
       ├── components/
       │   ├── layout/ (AppShell, Sidebar, TopBar, StepperHeader)
       │   ├── common/ (KpiCard, DataTable, StatusBadge, AuditDrawer, ConfirmDecisionModal)
       │   └── charts/ (MovementNetworkCanvas, JaccardHeatmap, CoverageBarChart, NullModelChart)
       └── pages/
           ├── LoginPage.tsx
           ├── DashboardPage.tsx          # Tela 1
           ├── CorpusManagementPage.tsx   # Tela 2
           ├── RecordExplorerPage.tsx     # Tela 3
           ├── AuthorDisambigPage.tsx     # Tela 4
           ├── InstitutionReconcilPage.tsx# Tela 5
           ├── ThematicCurationPage.tsx   # Tela 6
           ├── BatchStudioPage.tsx        # Tela 11
           ├── TemporalConfigPage.tsx     # Tela 7
           ├── NetworksAnalyticsPage.tsx  # Tela 8
           ├── DecisionHistoryPage.tsx    # Tela 9
           └── ExportsReportsPage.tsx     # Tela 10
   ```

---

## 3. Direção Visual, Layout e Navegação por Fases (UX)

### 3.1 Estética científica editorial
- **Tema principal:** *Light Mode* editorial limpo (fundo `#F8FAFC`, cartões `#FFFFFF` com borda `1px solid #E2E8F0`, sombra sutil) + opção de alternância suave para *Dark Mode*.
- **Paleta semântica:**
  - Primária institucional: Azul-marinho acadêmico (`#1F4E78` / `#1B365D`)
  - Secundária analítica: Teal científico (`#0D9488`)
  - Status: Verde esmeralda (`#15803D`, auditado/aprovado), Âmbar (`#B45309`, alerta/`VAL-011`/viés `<50%`), Carmesim (`#B91C1C`, erro crítico/`VAL-008`), Cinza ardósia (`#64748B`, ausente na fonte — neutro!).
- **Tipografia:** `Inter` ou `Plus Jakarta Sans` para interface e leitura analítica + `JetBrains Mono` para códigos estáveis (`ART-`, `AUT-`, `INS-`, `DEC-`, `ORCID`, `DOI`, `SHA-256`, regras `VAL-xxx`, divergências `DIV-Mx`).

### 3.2 Shell persistente e agrupamento das 11 Telas em 4 Fases de Trabalho
Em vez de uma lista plana de 11 itens, organizar a **Sidebar colapsável** em **4 Fases do Fluxo Científico** (preservando os números originais das telas para rastreabilidade documental):

- **Barra Superior (TopBar) fixa em todas as páginas:**
  - Breadcrumb da fase e página atual
  - Seletor global de **Esquema Temporal** (`bienal_2016_2025` / `qualis_2015_2025` / customizados)
  - Pill de status do **Backend** (`PostgreSQL · Supabase` em verde ou `SQLite Local`)
  - Pill de **Revisor ativo** (editável/visível, ex.: `Eduardo`) + botão `Sair`
- **Menu Lateral (4 Fases):**
  1. **Fase 1 · Corpus & Auditoria (Bronze/Silver)**
     - `1. Dashboard de Qualidade` (`/dashboard`)
     - `2. Gestão do Corpus & Acervos OJS` (`/corpus`)
     - `3. Explorador de Registros` (`/explorer`)
  2. **Fase 2 · Curadoria Humana & APIs (Silver)**
     - `4. Desambiguação de Autores` (`/curation/authors`)
     - `5. Reconciliação Institucional` (`/curation/institutions`)
     - `6. Curadoria Temática` (`/curation/themes`)
     - `11. Estúdio em Lote & APIs` (`/curation/studio`)
  3. **Fase 3 · Redes, Estatística & Interpretação (Gold)**
     - `7. Análise Temporal & Pipelines` (`/analysis/temporal`)
     - `8. Redes, Jaccard & Abdutivo` (`/analysis/networks`)
  4. **Fase 4 · Governança & Publicação (Bloco VI)**
     - `9. Histórico & Reversão` (`/governance/history`)
     - `10. Exportação & Relatórios` (`/exports`)

---

## 4. Especificação Detalhada de Cada Tela (Login + 11 Abas)

### Tela 0 · Login Colaborativo (`/login` — Modo B)
- **Propósito:** autenticar membros do grupo PBL 3 sem expor o banco e identificar nominalmente o revisor responsável por cada decisão de curadoria.
- **Campos:** `Nome / identificador do revisor` (obrigatório, ex.: `"Eduardo"`), `Senha do grupo` (tipo password).
- **Ação:** `POST /api/v1/auth/login` → salva `token` + `reviewer` no `AuthContext` e redireciona para `/dashboard`.

---

### Tela 1 · Dashboard de Qualidade do Corpus (`/dashboard`)
- **Propósito:** visão executiva da cobertura bibliográfica, completude de metadados por periódico e fila de achados determinísticos (`VAL-001` a `VAL-014`).
- **5 Cards KPI no topo:**
  1. `Periódicos ativos` (`17 / 17`)
  2. `Artigos (Silver)` (`7.207` — subtítulo: `7.196 elegíveis · 11 inelegíveis`)
  3. `Ocorrências de autoria` (`17.320`)
  4. `Autores ORCID` (`4.701+`)
  5. `Erros / Alertas abertos` (`2 / 2.798`, clicável para rolar aos achados)
- **Tabela principal:** *Cobertura e Completude por Periódico (17 títulos do núcleo)*
  - Colunas: `per_id`, `sigla`, `titulo`, `qualis`, `status_corpus`, `artigos`, `ano_min`, `ano_max`, `pct_doi`, `pct_afiliacao`, `pct_orcid`, `pct_kw`, `secoes_fronteiricas`, `vies_institucional` (`OK` ou badge âmbar `ALERTA (<50%)`, como `emq: 27,39%`).
- **2 Gráficos lado a lado:**
  - *Completude de Metadados por Periódico (%)* — barras agrupadas (`DOI %`, `Afiliação %`, `ORCID %`, `Palavras-chave %`) por sigla.
  - *Evolução Anual de Artigos Coletados (2015–2025)* — barras verticais com rótulo numérico, destacando 2015 preservado fora do recorte bienal.
- **Painel de Achados Determinísticos (`achado_validacao`):**
  - Filtros: `Severidade` (multi-select: `erro`, `alerta`, `info`), `Regra` (`VAL-001`..`VAL-014`), `Periódico`.
  - Tabela paginada: `achado_id`, `severidade` (badge), `regra_codigo`, `periodico`, `entidade_tipo`, `entidade_id`, `campo`, `valor_observado`, `mensagem`, `status_resolucao`.
- **Endpoints:** `GET /api/v1/dashboard/summary`, `GET /api/v1/dashboard/coverage`, `GET /api/v1/dashboard/annual`, `GET /api/v1/validation/findings`.

---

### Tela 2 · Importação, Gestão do Corpus & Auditoria de Acervos (`/corpus`)
- **Propósito:** ingestão idempotente (Bronze/Silver), inventário criptográfico, governança de divergências metodológicas e **auditoria ao vivo dos acervos OJS/OAI-PMH** dos 17 periódicos.
- **5 Sub-abas internas (Tabs):**
  1. **Executar Ingestão / Reconciliação:**
     - `textarea` de pastas de entrada (modo local) ou aviso amigável de modo nuvem + checkbox `Inspecionar pacotes ZIP` + botões `Executar Sprint 1 (Ingestão + Validação)` e `Reexecutar Sprint 2 (Reconciliação Determinística)`.
  2. **Acervos & Auditoria de Periódicos (OJS / OAI):** *(camada de auditoria do corpus)*
     - Tabela dos 17 periódicos com links externos diretos: `Acervo OJS (/issue/archive)`, `Portal`, `OAI-PMH (Identify)`, mais `artigos_banco` e `fasciculos_banco`.
     - Seletor de periódico com 4 botões de acesso rápido (`Abrir Acervo /issue/archive`, `Edição Atual`, `Portal`, `OAI-PMH`) + painel expansível para editar/salvar `url_portal` e `endpoint_oai`.
     - Controles de confronto ao vivo: slider `Páginas de /issue/archive a varrer` (**1 a 10, padrão = 10**), `Ano início` (`2015`), `Ano fim` (`2025`), botão **`Consultar Acervo OJS e Confrontar com o Banco`** e botão **`Testar Endpoint OAI-PMH`**.
     - Resultado do confronto: 4 KPIs (`Fascículos no portal`, `Presentes em ambos`, `Somente no portal`, `Somente no banco`), tabela de resumo anual (`2015–2025`), tabela por fascículo com status + link clicável `Abrir volume` e download CSV.
  3. **Inventário Bronze (SHA-256):** tabela filtrável de `bronze_arquivo` (`nome_arquivo`, `extensao`, `papel_detectado`, `periodico_inferido`, `tamanho_bytes`, `sha256_curto`, `status_conteudo`, `ingested_at`).
  4. **Histórico de Execuções:** tabela de `execucao_pipeline` (`run_id`, `stage`, `status`, `started_at`, `finished_at`, `config_hash`, `notes`).
  5. **Divergências Metodológicas (`DIV-M1..DIV-M8`, `DIV-S1`):** tabela de divergências + painel lateral/modal para registrar ou atualizar a decisão do pesquisador (`decisao_pesquisador`, `responsavel`, `status`: `decidida_pesquisador` | `configuravel_em_sistema` | `aberta`).
- **Endpoints:** `POST /api/v1/pipelines/sprint1`, `POST /api/v1/pipelines/sprint2`, `GET /api/v1/journals`, `PUT /api/v1/journals/{per_id}/urls`, `POST /api/v1/journals/{per_id}/audit-ojs`, `POST /api/v1/journals/{per_id}/audit-oai`, `GET /api/v1/bronze/files`, `GET /api/v1/runs`, `GET /api/v1/divergences`, `PUT /api/v1/divergences/{codigo}`.

---

### Tela 3 · Explorador de Registros (`/explorer`)
- **Propósito:** inspeção auditável lado a lado entre o dado **observado** (`registro_editorial_original`), o **normalizado** (`artigo` + 6 campos de proveniência do Bloco II), o **payload bruto Bronze** e o **acervo oficial do periódico**.
- **Barra de Filtros (4 controles):** `Periódico` (`Todos` ou sigla `ii`, `eb`, ...), `Ano` (`Todos` ou `2015..2025`), `Buscar título / DOI / ID editorial`, `Buscar autor ou palavra-chave`.
- **Cartão Contextual de Acervo do Periódico** *(exibido automaticamente quando um periódico específico é selecionado, ex.: `ii`)*:
  - Título, ISSN-e, Qualis + 4 links diretos (`Abrir Acervo /issue/archive`, `Edição Atual`, `Portal`, `OAI-PMH`).
  - Acordeão *Fascículos no banco (filtrados pelo ano)* com links clicáveis de cada volume (`url_edicao`) + botão 1-clique `Confrontar ao vivo com /issue/archive`.
- **Tabela de Artigos (paginada):** `art_id`, `sigla`, `id_editorial_principal`, `ano`, `secao_original`, `titulo_original`, `doi_normalizado`, `n_autores_observado`, `elegivel_flag`, `status_validacao`.
- **Painel / Drawer de Inspeção Detalhada (ao clicar em uma linha):**
  - 4 botões de verificação externa direta: `Abrir Artigo no Portal`, `Abrir DOI Oficial`, `Abrir Fascículo do Artigo`, `Acervo (/issue/archive)`.
  - Comparação em 2 colunas: **Registro Editorial Original (Observado)** vs **Silver Normalizado + 6 Campos de Proveniência Bloco II** (`fonte`, `fonte_registro`, `data_coleta`, `extracao_metodo`, `status_validacao`, `validado_por`).
  - Subtabelas: **Ocorrências de Autoria & Afiliações** (`ordem`, `aut_id`, `nome_original`, `orcid_normalizado`, `afiliacao_original`, `afiliacao_ausente`) e **Palavras-chave** (`ordem`, `termo_original`, `termo_normalizado`, `idioma_iso639_1`, `flag_termo_composto`, `cat_id`).
  - Acordeão **Payload JSON Bruto (Camada Bronze Imutável)** com `bruto_id`, `aba`, `linha`, `row_sha256` e JSON formatado.
- **Endpoints:** `GET /api/v1/articles`, `GET /api/v1/articles/{art_id}`, `GET /api/v1/journals/{per_id}/issues`.

---

### Tela 4 · Desambiguação de Autores (`/curation/authors`)
- **Propósito:** curadoria humana multi-evidência de candidatos de desambiguação de autores (`tipo_reconciliacao = 'desambiguacao_autor'`).
- **Faixa de KPIs (4 cards):** `Pendentes`, `Aprovados`, `Rejeitados`, `Adiados / Revertidos`.
- **Filtros:** `Status`, `Regra de disparo`, slider `Score determinístico mínimo (0.0–1.0)`.
- **Layout Mestre-Detalhe (Split View recomendado):**
  - Lista de candidatos (`cand_id`, `aut_a`, `aut_b`, `score`, `regra`, `tem_sugestao_ia`, `status`).
  - Painel de evidências comparando Autor A × Autor B: nomes/variantes, ORCIDs, coautores compartilhados, instituições, períodos/artigos + painel separado **Sugestão Semântica Auxiliar (Somente Leitura)**.
  - Formulário de decisão humana: `Responsável` (pré-preenchido), `Justificativa` (**obrigatória**), `Fonte/Evidência externa` (URL ORCID/Lattes) e 3 botões: **`Aprovar fusão (B → A)`**, **`Rejeitar (autores distintos)`**, **`Adiar`**.
  - Ação secundária: `Reexecutar detecção determinística de candidatos`.
- **Endpoints:** `GET /api/v1/candidates?tipo=desambiguacao_autor`, `POST /api/v1/candidates/{cand_id}/decide`, `POST /api/v1/pipelines/disambiguate-authors`.

---

### Tela 5 · Reconciliação Institucional & OpenRefine (`/curation/institutions`)
- **Propósito:** reconciliar autoridades institucionais mantendo vínculos múltiplos na ocorrência de autoria e preservando vínculos discentes.
- **4 Sub-abas internas:**
  1. **Candidatos Institucionais:** fila filtrável por status + visualização de evidências determinísticas × sugestão IA + formulário de decisão (`Aprovar fusão B → A`, `Rejeitar`, `Adiar`, com justificativa obrigatória).
  2. **Vínculos Discentes:** tabela de `ocorrencia_instituicao` onde `eh_vinculo_discente = 1` (`sigla`, `ano`, `nome_original`, `afiliacao_segmento_original`, `afiliacao_normalizada`).
  3. **Integração OpenRefine:** botão de exportação dos 4 CSVs + upload de `openrefine_instituicoes.csv` reconciliado + upload de histórico JSON (`Undo/Redo → Extract`).
  4. **Assistência Semântica Local (Ollama):** verificação de saúde/RAM sem swap + disparo em lote delimitado (somente sugestão; exibe aviso claro quando em ambiente nuvem sem Ollama local).
- **Endpoints:** `GET /api/v1/candidates?tipo=reconciliacao_instituicao`, `GET /api/v1/institutions/student-ties`, `POST /api/v1/openrefine/export`, `POST /api/v1/openrefine/import-institutions`, `POST /api/v1/openrefine/import-history`, `GET /api/v1/semantic/health`, `POST /api/v1/semantic/assist`.

---

### Tela 6 · Curadoria Temática (`/curation/themes`)
- **Propósito:** gerir taxonomia de categorias temáticas, mapear termos de autoridade e revisar equivalências/termos compostos.
- **4 Sub-abas internas:**
  1. **Categorias Temáticas:** lista de `categoria_tematica` (`cat_id`, `rotulo`, `definicao`, `n_termos`, `aprovada_por`) + formulário `Cadastrar Nova Categoria Temática`.
  2. **Mapear Termos → Categoria:** busca por `termo_normalizado`, tabela ordenada por frequência + formulário de associação (`termo_aut_id` → `cat_id`, `responsavel`, `justificativa`).
  3. **Equivalências Terminológicas:** fila de candidatos `equivalencia_termo` (`termo_a`, `termo_b`, `score`, `regra`) com botões `Aprovar`, `Rejeitar`, `Adiar`.
  4. **Termos Compostos Preservados:** tabela de `palavra_chave` com `flag_termo_composto = 1` (preservados sem cisão automática).
- **Endpoints:** `GET /api/v1/themes/categories`, `POST /api/v1/themes/categories`, `GET /api/v1/themes/terms`, `POST /api/v1/themes/terms/{termo_aut_id}/assign`, `GET /api/v1/candidates?tipo=equivalencia_termo`, `GET /api/v1/themes/compound-keywords`.

---

### Tela 11 · Estúdio de Curadoria em Lote & APIs Externas (`/curation/studio`)
- **Propósito:** estúdio nativo estilo OpenRefine com controle granular variante a variante, conectores oficiais gratuitos com cache `SHA-256` e logs JSON reproduzíveis.
- **6 Sub-abas internas (Step Tabs):**
  1. **Clustering de Instituições:**
     - Filtros: Algoritmo (`fingerprint`, `ngram_2`, `rapidfuzz`), limiar RapidFuzz (`80–99%`), ocorrência mínima, busca textual, paginação (15 clusters/página).
     - **Padrão de UX obrigatório (aprovado pelo pesquisador):** lista de **linhas expansíveis (Accordion)** mostrando `#idx | Canônico sugerido | N variantes · M ocorrências`. Ao clicar/expandir uma linha, abre tabela interativa com **checkbox individual por variante** (para desmarcar falsos positivos), campos editáveis de `Nome canônico final`, `ID canônico de destino`, `Sigla`, `ROR ID`, `País`, `Justificativa` e botão `Aprovar e fundir N variantes selecionadas`.
  2. **Clustering & Split de Palavras-chave:**
     - **Seção A:** mesmo padrão de **linhas expansíveis com checkboxes por variante** para clusters de `termo_autoridade`.
     - **Seção B (`VAL-012`):** faceta por periódico + tamanho do lote + pré-visualização `termo_original → tokens_derivados` + botão `Aplicar split controlado` (preserva o original intacto).
  3. **Seções Fronteiriças (`VAL-011`) & Tipografia de Autores:**
     - **Seção A:** tabela agrupada `(Periódico :: Seção, n_artigos, VAL-011 abertos)` + decisão em lote `Manter TODOS elegíveis` ou `Marcar TODOS inelegíveis` (com justificativa obrigatória).
     - **Seção B:** pré-visualização de limpeza tipográfica (`nome_atual → nome_sugerido` para espaços duplos, CAIXA ALTA e `Sobrenome, Nome`, **explicitando aviso: SEM fusão de autores**).
  4. **Reconciliação ROR (Instituições):** top instituições sem `ror_id`, campo editável de busca na ROR API v2, botão `Consultar ROR API v2`, exibição de `cache_hit`, URL oficial, tabela de candidatos ranqueados e formulário de confirmação (`ror_id`, `nome_canonico`, `sigla`, `pais`).
  5. **ORCID (`VAL-008`) / Crossref / OpenAlex:**
     - **Seção A (`VAL-008`):** lista os conflitos críticos abertos (ex.: `P2P-6844`, `TINF-5961`), mostra as autorias em conflito, botão `Consultar titular oficial na ORCID Public API`, seletor de quem é o titular real e botão `Aplicar resolução reversível`.
     - **Seção B:** artigos sem DOI ou idioma, botões `Consultar Crossref API` e `Consultar OpenAlex API`, e formulário para aplicar enriquecimento derivado preservando originais.
  6. **Histórico JSON Reproduzível:** tabela de `historico_openrefine` (com `SHA-256`), botão `Baixar Histórico Consolidado da Etapa 7 (JSON)` e estatísticas de `cache_reconciliacao_externa` por provedor.
- **Endpoints:** `GET /api/v1/studio/clusters/institutions`, `POST /api/v1/studio/clusters/institutions/merge`, `GET /api/v1/studio/clusters/keywords`, `POST /api/v1/studio/clusters/keywords/merge`, `GET /api/v1/studio/compound-keywords/preview`, `POST /api/v1/studio/compound-keywords/split`, `GET /api/v1/studio/borderline-sections`, `POST /api/v1/studio/borderline-sections/decide`, `GET /api/v1/studio/author-typography/preview`, `POST /api/v1/studio/author-typography/apply`, `POST /api/v1/external/ror`, `POST /api/v1/external/ror/apply`, `GET /api/v1/validation/val008`, `POST /api/v1/external/orcid/{orcid}`, `POST /api/v1/external/val008/resolve`, `POST /api/v1/external/article-enrich`, `POST /api/v1/external/article-enrich/apply`, `GET /api/v1/studio/history`.

---

### Tela 7 · Configuração Temporal & Execução Gold / Modelo Nulo (`/analysis/temporal`)
- **Propósito:** gerir esquemas temporais configuráveis (§9) e disparar recálculos idempotentes da Camada Gold e Análises Complementares.
- **Layout em 2 colunas:**
  - **Esquerda (Execução de Pipelines):**
    - Tabela de esquemas cadastrados (`bienal_2016_2025` [padrão], `qualis_2015_2025`, `piloto_2015_2025` + customizados).
    - **Bloco Gold (Sprint 3):** seletor de esquema + checkboxes de sensibilidade (`Apenas autores ORCID`, `Apenas 6 periódicos Qualis estrito`) + botão `Construir / Recalcular Camada Gold + Gephi`.
    - **Bloco Análises & Modelo Nulo (Sprint 5):** `Permutações PCG64` (`20–2000`, padrão `200`), `Seed PRNG` (`42`), `Coautoria peso fracionado (1/(k-1))`, `Incluir vínculos discentes` + botão `Executar Análises Complementares + Modelo Nulo`.
  - **Direita (Criar Esquema Temporal Personalizado):**
    - Formulário com `ID do esquema`, `Nome`, `Descrição`, editor visual de períodos (`Código`, `Ano início`, `Ano fim`, validando ausência de sobreposição) e intervalo `Jaccard início–fim`.
- **Endpoints:** `GET /api/v1/schemes`, `POST /api/v1/schemes`, `POST /api/v1/pipelines/gold`, `POST /api/v1/pipelines/analytics-s5`.

---

### Tela 8 · Visualizações de Redes, Matrizes & Interpretação Abdutiva (`/analysis/networks`)
- **Propósito:** exploração visual e analítica dos produtos obrigatórios (§10) e complementares (§11).
- **Seletor superior:** `Esquema temporal ativo` (padrão `bienal_2016_2025`).
- **4 Sub-abas internas:**
  1. **4 Redes de Movimentação (`P1→P2`, `P2→P3`, `P3→P4`, `P4→P5`):**
     - Controles: seletor de transição (ou opção de visualização **Painel 2×2 comparativo lado a lado**!) + slider `Peso mínimo de aresta (autores distintos, 1–30)`.
     - **Regras visuais obrigatórias (§10):** coordenadas fixas `(x, y)` idênticas nas 4 transições (`gold_layout_no`), **sem autolaços**, tamanho de cada nó proporcional à raiz quadrada de `n_artigos_dois_periodos` na mesma escala global, espessura das setas proporcional a `peso_autores`, tooltip exibindo `origem → destino`, `autores distintos`, `circulação nova`, `recorrente` e razão `Observado ÷ Esperado`.
     - Tabela *Top fluxos direcionados* logo abaixo.
  2. **Matriz de Similaridade de Jaccard 17 × 17:**
     - Mapa de calor interativo 17×17 com **diagonal exibindo `—` (branco/neutro)**, escala de cor perceptual (`viridis`/`teal-navy`), percentual dentro das células e tooltip preservando `N_A`, `N_B`, `interseção`, `união`, `Jaccard (%)` e `sobreposição (%)`.
     - Tabela *Top 50 pares de periódicos*.
  3. **Análises Complementares, Sensibilidade & Modelo Nulo:**
     - Carrega automaticamente do banco (`execucao_pipeline.summary_json`) ou oferece botão 1-clique para calcular.
     - Cards/tabelas para: *Trajetórias Autorais por Transição*, *Modelo Nulo por Permutação (Observado vs Média Nula, z-score, p-valor empírico)*, *Endogenia Editorial* (destacando cobertura de afiliação e flag `marca_vies_cobertura`), *Análise de Sensibilidade (4 cenários)*, *Coautoria × Circulação* (`Spearman ρ grau` e `força` + Top 10 autores centrais) e gráfico de barras *Top 15 Fluxos Excedentes vs Modelo Nulo (`z-score`)*.
  4. **Interpretação Abdutiva (Etapa 13):**
     - Cards expansíveis por hipótese (`HIP-B1-01`..`HIP-B1-04` + novas) estruturados rigidamente em **4 seções visuais distintas**: *(1) Evidências empíricas observadas (com ressalvas)*, *(2) Hipótese explicativa principal*, *(3) Hipóteses concorrentes* e *(4) Testes complementares necessários*, + status (`em_avaliacao` | `corroborada` | `refutada` | `inconclusiva`).
     - Formulário modal/inline para registrar nova hipótese abdutiva.
- **Endpoints:** `GET /api/v1/gold/{esquema_id}/movements`, `GET /api/v1/gold/{esquema_id}/jaccard`, `GET /api/v1/gold/{esquema_id}/analytics`, `GET /api/v1/abductive/hypotheses`, `POST /api/v1/abductive/hypotheses`.

---

### Tela 9 · Histórico de Decisões & Reversão Auditável (`/governance/history`)
- **Propósito:** transparência e reversibilidade integral (Princípios 5 e 9).
- **4 Sub-abas internas:**
  1. **Decisões de Curadoria (`decisao_curadoria`):** tabela completa (`decisao_id`, `entidade_tipo`, `entidade_id`, `acao`, `justificativa`, `responsavel`, `origem`, `revertida`, `decidido_em`) com inspeção do diff JSON (`estado_anterior_json` vs `estado_novo_json`) e ação **`Reverter decisão selecionada`** (modal com justificativa obrigatória).
  2. **Histórico OpenRefine / Lote (`historico_openrefine`):** receitas JSON versionadas com `SHA-256`.
  3. **Divergências Metodológicas:** visão consolidada somente leitura/link para Tela 2.
  4. **Cache Semântico LLM (`cache_semantico_llm`):** auditoria de modelo, versão de prompt, temperatura `0.0`, validade de schema e latência.
- **Endpoints:** `GET /api/v1/governance/decisions`, `POST /api/v1/governance/decisions/{decisao_id}/revert`, `GET /api/v1/governance/openrefine-history`, `GET /api/v1/governance/llm-cache`.

---

### Tela 10 · Central de Exportação & Relatórios (`/exports`)
- **Propósito:** gerar e baixar todos os produtos científicos e arquiváveis (Bloco VI) em 1 clique, lendo diretamente do banco mesmo em nuvem.
- **Seletor superior:** `Esquema temporal para exportação`.
- **Grade de Cards de Exportação (2 colunas):**
  1. **Figuras Científicas (Matplotlib 300 DPI):** slider de peso mínimo de arestas (`1–30`, padrão `5`), botão `Gerar Figuras 300 DPI`, pré-visualização inline e botões de download PNG (`Painel 4 Redes` + `Matriz Jaccard 17×17`).
  2. **Pacote Gold + Gephi (`.zip`):** mostra status no banco (`4.867 movimentações · 289 células Jaccard`) + botão `Baixar Pacote Gold + Gephi (.zip)` contendo `GEXF 1.2`, `GraphML`, CSVs Gephi, CSVs Gold e `Parquet`.
  3. **Pacote de Revisão Humana (`.xlsx`) & CSVs OpenRefine (`.zip`):** 4 CSVs (`artigos`, `autores`, `instituicoes`, `palavras_chave`) + planilha de validação.
  4. **Relatórios de Reprodutibilidade, Quadro Abdutivo & Documentação:** downloads em **Markdown (`.md`)**, **PDF A4 (`.pdf`)** e **Word (`.docx`)**, + pré-visualização expansível do Relatório de Reprodutibilidade.
- **Endpoints:** `POST /api/v1/exports/{esquema_id}/figures`, `GET /api/v1/exports/{esquema_id}/gold-gephi.zip`, `GET /api/v1/exports/openrefine.zip`, `GET /api/v1/exports/human-review.xlsx`, `GET /api/v1/exports/{esquema_id}/reproducibility.{md|pdf}`, `GET /api/v1/exports/abductive.{md|pdf}`, `GET /api/v1/exports/docs-pdf.zip`.

---

## 5. Prompt Pronto para Colar no Google AI Studio

> Copie e cole o bloco abaixo junto com este documento (anexado ou colado) no **Google AI Studio** para iniciar a geração do frontend:

```text
Atue como Arquiteto de Frontend Sênior e Product Designer especializado em plataformas científicas e de análise de dados.

Quero projetar e gerar o frontend moderno, multi-página e responsivo da plataforma **ScientiaGraph** (PBL 3 — PPGCI/UFES), seguindo INTEGRALMENTE a especificação técnica e funcional anexa (`08_briefing_frontend_ai_studio.md`).

Requisitos obrigatórios de implementação:
1. Stack: React 19 + TypeScript (strict) + Vite + Tailwind CSS + react-router-dom + lucide-react + recharts (e componente SVG interativo dedicado para as 4 redes direcionadas com coordenadas fixas e para a matriz de calor Jaccard 17x17 com diagonal "—").
2. Estética: Editorial científica limpa (Light Mode primário #F8FAFC / #FFFFFF, azul-marinho acadêmico #1F4E78, teal analítico #0D9488, tipografia Inter + JetBrains Mono para IDs/DOI/ORCID/SHA-256). Evitar visual "genérico de dashboard SaaS neon".
3. Arquitetura desacoplada para integração posterior ao meu backend Python (FastAPI + SQLite/Supabase PostgreSQL):
   - NÃO usar SDK do Supabase no frontend e NÃO embutir chaves de API.
   - Concentrar todos os tipos em `src/types/scientiagraph.ts`, todas as chamadas HTTP em `src/services/api.ts` (respeitando os endpoints `/api/v1/...` documentados) e os dados realistas de demonstração em `src/services/mockData.ts` controlados por `VITE_USE_MOCK=true`.
4. Entregar a navegação agrupada nas 4 Fases Científicas (Sidebar colapsável + TopBar com Revisor ativo, Backend e Esquema Temporal) cobrindo a tela de Login + todas as 11 Telas especificadas, incluindo:
   - Tela 2 e Tela 3 com a camada de Auditoria de Acervos OJS (`/issue/archive`, padrão 10 páginas) e links diretos por periódico/fascículo/artigo;
   - Tela 11 com linhas expansíveis (Accordion) e checkboxes individuais por variante nos clusters de instituições e palavras-chave;
   - Tela 8 com as 4 redes direcionadas de layout fixo, matriz Jaccard 17x17 (diagonal "—"), painel de modelo nulo/sensibilidade e Quadro de Interpretação Abdutiva em 4 seções obrigatórias;
   - Modal reutilizável de decisão auditável (exigindo justificativa e exibindo `decisao_id` reversível na Tela 9).
5. Respeitar estritamente o Princípio 8 (ausência de metadado renderizada como selo neutro "Ausente na fonte", nunca como zero ou erro) e o Princípio 3 (IA/APIs sempre somente leitura até aprovação humana).

Comece apresentando o plano de componentes/rotas e gerando a estrutura base (`types`, `services/api.ts`, `services/mockData.ts`, `AppShell` e `LoginPage`), avançando em seguida pelas Fases 1, 2, 3 e 4.
```
