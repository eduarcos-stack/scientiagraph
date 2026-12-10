# Documentação Canônica do ScientiaGraph

**Versão do sistema:** `0.1.0`  
**Contexto acadêmico:** PBL 3 — *Análise de Redes Sociais e de Informação* (ARSI) · Programa de Pós-Graduação em Ciência da Informação (PPGCI) · Universidade Federal do Espírito Santo (UFES)  
**Repositório canônico:** `https://github.com/eduarcos-stack/scientiagraph`  
**Aplicação colaborativa (Modo B):** `https://scientiagraph-pbl3.streamlit.app`  
**Banco relacional em nuvem:** Supabase PostgreSQL 17.12 (`sa-east-1`, projeto `ScientiaGraph`, ref `uymjtehaemyvvqzxbgoi`)  
**Estatuto deste documento:** Referência descritiva e analítica consolidada da arquitetura, linguagens, estruturas de dados, motores computacionais, mecanismos de auditabilidade e garantias de reprodutibilidade da plataforma **ScientiaGraph**.

---

## 1. Identidade, Propósito e Escopo Empírico-Metodológico

O **ScientiaGraph** é uma plataforma computacional modular, auditável, reversível e reprodutível — operável tanto **localmente** (SQLite + Ollama + Streamlit) quanto em **ambiente colaborativo em nuvem** (PostgreSQL/Supabase + Streamlit Community Cloud) — desenvolvida para sustentar integralmente o ciclo metodológico do **PBL 3** (Blocos I a VI, Etapas 1 a 15).

### 1.1 Escopo empírico consolidado
O sistema investiga a circulação longitudinal de **autores, instituições e temas** entre os **17 periódicos brasileiros da Ciência da Informação** (2015–2025), com recorte analítico principal de 2016–2025 e preservação integral dos registros de 2015 na camada Silver:

- **Periódicos no catálogo:** 20 registros de referência (`17` ativos do núcleo do corpus, incluindo **6/6** títulos do subconjunto estrito Qualis A1/A2 nos dois ciclos: *Informação & Informação*, *Encontros Bibli*, *Perspectivas em Ciência da Informação*, *Em Questão*, *Transinformação* e *Informação & Sociedade: Estudos*).
- **Volume consolidado (snapshot auditado de 17/17 periódicos):**
  - **1.284** arquivos originais inventariados na Camada Bronze com hash criptográfico `SHA-256` (`72.796` linhas brutas preservadas em JSON imutável);
  - **7.207** artigos registrados na Camada Silver (**7.196** elegíveis + **11** marcados como inelegíveis de forma reversível em *Ciência da Informação*, conforme `DIV-M3`);
  - **476** fascículos editoriais;
  - **17.320** ocorrências de autoria;
  - **15.527** vínculos de afiliação institucional segmentados;
  - **12.795** registros de autoridade autoral;
  - **4.645** registros de autoridade institucional;
  - **47.375** ocorrências de palavras-chave vinculadas a **18.435** termos normalizados;
  - **31.915** presenças autorais, **9.968** movimentações individuais e **578** células Jaccard materializadas na Camada Gold (entre os esquemas `bienal_2016_2025` e `qualis_2015_2025`).

### 1.2 Conformidade técnica com os 10 Princípios Obrigatórios (§3)

| # | Princípio metodológico obrigatório | Mecanismo técnico de implementação no ScientiaGraph |
|---|---|---|
| 1 | Preservar integralmente os dados originais | Camada Bronze imutável (`bronze_arquivo`, `bronze_registro_bruto`) com `SHA-256` por arquivo e por linha + tabela `registro_editorial_original`. |
| 2 | Separar dados observados, normalizados, inferidos e derivados | Convenção de colunas `*_original` vs `*_normalizado`, tabelas isoladas para inferências (`candidato_reconciliacao`, `cache_semantico_llm`, `cache_reconciliacao_externa`) e produtos derivados (`gold_*`). |
| 3 | Não permitir que a IA altere diretamente o corpus canônico | O módulo `semantic/` possui acesso somente de leitura às entidades canônicas e grava apenas sugestões em `candidato_reconciliacao` + `cache_semantico_llm`. |
| 4 | Utilizar métodos determinísticos sempre que suficientes | Todo o núcleo de validação (`VAL-001..VAL-014`), deduplicação, ORCID ISO 7064, clustering Key Collision e cálculo de grafos é 100% determinístico em Python/SQL. |
| 5 | Registrar fontes, métodos, evidências, versões e decisões | 6 campos de proveniência do Bloco II, `execucao_pipeline` (`code_version`, `config_hash`), `decisao_curadoria`, `historico_openrefine` e `divergencia_metodologica`. |
| 6 | Manter identificadores internos estáveis | Chaves determinísticas prefixadas (`PER-`, `ART-`, `OCO-`, `AUT-`, `INS-`, `PAL-`, `TER-`, `PRS-`, `MOV-`, `JAC-`, `DEC-`, `CAND-`, `HIP-`) derivadas por hash estável ou catálogo fixo. |
| 7 | Permitir reprocessamento idempotente e incremental | Regras `ON CONFLICT`, limpeza controlada por `esquema_id` na Gold, detecção de duplicata por `SHA-256` na Bronze e testes automatizados de idempotência. |
| 8 | Tratar ausência de informação como ausência, não evidência negativa | Lista explícita de sentinelas de ausência em `config/validation_rules.yaml`, flag `afiliacao_ausente`, denominadores explícitos de endogenia e marcação de viés institucional `< 50%`. |
| 9 | Permitir revisão e reversão das decisões de reconciliação | Toda alteração humana grava `estado_anterior_json` e `estado_novo_json` em `decisao_curadoria` e é integralmente revertível via `revert_curation_decision()`. |
| 10 | Não gerar resultados científicos fictícios | Todos os gráficos, tabelas, métricas, modelos nulos e hipóteses são calculados exclusivamente a partir de registros auditados persistidos no banco. |

---

## 2. Linguagens, Padrões, Formatos e Pilha Tecnológica

A arquitetura privilegia sobriedade tecnológica: **nenhuma infraestrutura acessória** (filas distribuídas, bancos NoSQL, motores de busca externos ou microserviços desnecessários) foi introduzida além do estritamente necessário para persistência relacional, computação científica e uso colaborativo do grupo.

### 2.1 Linguagens utilizadas

| Linguagem / Notação | Papel na plataforma | Onde é empregada |
|---|---|---|
| **Python (`>= 3.11`; validado em `3.13.17` local e `3.14` nuvem)** | Linguagem principal de todo o pipeline determinístico, camada semântica, análise de redes, visualização, CLI e interface web | `src/scientiagraph/**/*.py`, `tests/*.py` (41 módulos Python em `src/` e 14 arquivos em `tests/`) |
| **SQL — Dialeto Dual (SQLite 3 + PostgreSQL 17)** | Definição do esquema físico (`DDL` das 29 tabelas, restrições `CHECK`, chaves estrangeiras, índices, políticas `RLS`) e consultas analíticas (`DML`) | `src/scientiagraph/db/schema.sql`, `schema_postgres.sql`, tradutor `backend.py` |
| **YAML (`1.2`)** | Configuração declarativa e versionada de periódicos, mapeamentos de colunas, periodizações, regras de validação e parâmetros do Ollama | `config/*.yaml` (5 arquivos) |
| **TOML** | Empacotamento Python (PEP 517/518), configuração do Streamlit e gestão isolada de segredos em nuvem | `pyproject.toml`, `.streamlit/config.toml`, `.streamlit/secrets.toml.example` |
| **XML — GEXF 1.2 (`viz`) e GraphML** | Intercâmbio padronizado de redes direcionadas com coordenadas fixas (`viz:position`), tamanhos proporcionais (`viz:size`) e cores para o Gephi | `src/scientiagraph/gold/gephi_exporter.py` |
| **JSON** | Serialização estruturada de registros brutos Bronze, esquemas de validação LLM, logs reproduzíveis estilo OpenRefine, snapshots de reversão e relatórios analíticos | `bronze_registro_bruto`, `decisao_curadoria`, `historico_openrefine`, `data/reports/*.json`, `data/operacoes_lote/*.json` |
| **Markdown (GFM) e PDF (A4)** | Documentação metodológica, relatórios de sprints, quadro abdutivo e relatório de reprodutibilidade (com conversão nativa para PDF A4) | `docs/*.md`, `docs/pdf/*.pdf`, `src/scientiagraph/ui/pdf_exporter.py` |
| **PowerShell (`.ps1`)** | Script auxiliar de inicialização rápida em ambiente Windows local | `scripts/run_scientiagraph_ui.ps1` |

### 2.2 Pilha de bibliotecas Python e justificativa funcional

| Camada / Função | Bibliotecas (com restrições de versão) | Papel específico |
|---|---|---|
| Manipulação tabular & I/O | `pandas >= 2.2`, `openpyxl >= 3.1`, `pyarrow >= 18.0`, `pyyaml >= 6.0` | Leitura de planilhas XLSX/CSV/JSON/ZIP, exportação de tabelas CSV (UTF-8-SIG), XLSX de revisão humana e arquivos colunares Apache Parquet |
| Contratos & validação de dados | `pydantic >= 2.8` | Modelos tipados de entrada/saída entre módulos (`contracts.py`), schemas estritos das respostas JSON do Ollama e validação do quadro abdutivo |
| Normalização & matching textual | `rapidfuzz >= 3.9`, `scikit-learn >= 1.5` | Similaridade de títulos (deduplicação), agrupamento aproximado (Estúdio de Curadoria em Lote) e similaridade de cosseno temática |
| Grafos & estatística | `networkx >= 3.3`, `numpy >= 2.0`, `scipy >= 1.14` | Redes direcionadas, coautoria, redes institucionais, detecção de comunidades (Louvain), correlação de Spearman e modelo nulo por permutação (`PCG64`) |
| Persistência Dual Backend | `sqlite3` (stdlib), `psycopg[binary] >= 3.2`, `pg8000 >= 1.31` | Operação 100% local (SQLite em modo WAL) ou nuvem colaborativa (PostgreSQL/Supabase via `psycopg` v3 com fallback automático para `pg8000` 100% Python puro, imune a bloqueios corporativos de DLL) |
| Interface & visualização | `streamlit >= 1.40`, `plotly >= 5.24`, `matplotlib >= 3.9` | Interface web local/nuvem com 11 telas, gráficos interativos Plotly, figuras científicas 300 DPI (`Matplotlib`) e renderização vetorial de relatórios em PDF A4 (`PdfPages`) |
| Qualidade & testes | `pytest >= 8.3` | Suíte automatizada de 31 testes de unidade, integração, idempotência, regressão de interface (`AppTest`) e compatibilidade Dual Backend |

---

## 3. Arquitetura de Dados em Três Camadas (Bronze, Silver e Gold)

O ScientiaGraph implementa uma arquitetura **Medallion** rigorosamente disciplinada pela separação epistêmica exigida nos Blocos II e III:

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ ENTRADAS EXTERNAS (Pastas locais / Google Drive / XLSX, CSV, JSON, ZIP)      │
└───────────────────────────────────┬──────────────────────────────────────────┘
                                    ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ CAMADA BRONZE (Imutável · Somente leitura após ingestão)                     │
│ • bronze_arquivo (inventário completo + SHA-256 + detecção de duplicatas)    │
│ • bronze_esquema_aba (inspeção de abas, colunas e relatório compatibilidade) │
│ • bronze_registro_bruto (cada linha original preservada em payload_json)     │
└───────────────────────────────────┬──────────────────────────────────────────┘
                                    ▼  (Parser determinístico + YAML mappings)
┌──────────────────────────────────────────────────────────────────────────────┐
│ CAMADA SILVER (Validada · Normalizada · Reconciliada · Reversível)           │
│ • Observado: registro_editorial_original, artigo (*_original),               │
│   ocorrencia_autoria (*_original), ocorrencia_instituicao, palavra_chave     │
│ • Autoridades: periodico, fasciculo, autor, instituicao, termo_autoridade,   │
│   categoria_tematica                                                         │
│ • Qualidade & Inferência (nunca altera canônico sem decisão humana):         │
│   achado_validacao (VAL-001..014), candidato_reconciliacao,                  │
│   cache_semantico_llm (Ollama), cache_reconciliacao_externa (APIs)           │
│ • Governança reversível: decisao_curadoria, historico_openrefine             │
└───────────────────────────────────┬──────────────────────────────────────────┘
                                    ▼  (Periodização configurável YAML / UI)
┌──────────────────────────────────────────────────────────────────────────────┐
│ CAMADA GOLD (Derivada · Idempotente · Recalculável sob qualquer recorte)     │
│ • gold_presenca (autor × periódico × período)                                │
│ • gold_movimentacao (transições P_t → P_{t+1} sem autolaços, 1x por autor)   │
│ • gold_jaccard (matriz 17×17 preservando N_A, N_B, interseção e união)       │
│ • gold_layout_no (coordenadas fixas locked=1 compartilhadas nas 4 redes)     │
│ • gold_hipotese_abdutiva (evidências ≠ hipóteses ≠ concorrentes ≠ testes)    │
│ • Produtos: Gephi (GEXF 1.2 / GraphML / CSV), Parquet, Figuras 300 DPI, PDF  │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 3.1 Separação ontológica dos estados do dado
- **Dado observado (`*_original`):** texto exatamente como extraído da fonte editorial; jamais sobrescrito por normalizadores, scripts de lote ou LLMs.
- **Dado normalizado (`*_normalizado`):** forma higienizada por regra determinística documentada (lowercase/NFKD, DOI canônico, ORCID com dígito verificador ISO 7064, idioma ISO 639-1, tipografia de nomes sem fusão de homônimos).
- **Dado inferido / candidato:** sugestões geradas por heurística (similaridade, coautoria), API externa (ROR, ORCID, Crossref, OpenAlex) ou LLM local (Ollama), sempre confinadas a tabelas de candidatos e cache até adjudicação humana.
- **Dado derivado (`gold_*`):** agregações analíticas estritamente reprodutíveis a partir do estado atual da Camada Silver e do esquema de periodização selecionado.

---

## 4. Arquitetura de Software, Módulos, CLI e Interface

### 4.1 Mapa completo de pacotes (`src/scientiagraph/`)

| Pacote | Módulos | Responsabilidade arquitetural |
|---|---|---|
| Raiz (`scientiagraph/`) | `__init__.py`, `config.py`, `contracts.py`, `cli.py` | Versão do pacote, carregador de YAML + `config_hash` SHA-256, contratos Pydantic entre estágios e orquestrador CLI (14 subcomandos) |
| `db/` | `schema.sql`, `schema_postgres.sql`, `backend.py`, `connection.py`, `migrator.py` | DDL físico (29 tabelas SQLite e PostgreSQL + RLS), tradutor Dual Backend (`DualRow`, `PostgresCompatConnection`, batching multi-linha), governança de execuções (`start_run`/`finish_run`) e migração bidirecional SQLite ⇄ PostgreSQL |
| `bronze/` | `scanner.py`, `compatibility.py`, `ingestor.py` | Varredura recursiva de XLSX/CSV/JSON/ZIP, hashing SHA-256, detecção de arquivos duplicados, inspeção de abas/colunas contra `column_mappings.yaml` e carga imutável na Bronze |
| `silver/` | `parser.py`, `loader.py`, `validators.py`, `deduplicator.py`, `author_disambiguator.py`, `normalizers.py`, `curation.py`, `openrefine_bridge.py`, `batch_studio.py`, `external_reconciler.py` | Extração e normalização sintática, carga Silver preservando `registro_editorial_original`, motor de validação (`VAL-001..014`), deduplicação sem descarte, desambiguação determinística de autores, normalização institucional/terminológica, curadoria 100% reversível, ponte OpenRefine, estúdio nativo em lote e conectores ROR/ORCID/Crossref/OpenAlex |
| `semantic/` | `memory_guard.py`, `ollama_client.py`, `prompts.py`, `assistant.py` | Proteção de RAM sem swap (Windows/Linux), cliente HTTP local do Ollama, prompts versionados em JSON estrito com temperatura zero, cache por hash e avaliação comparativa `q4_K_M` vs `q8_0` |
| `gold/` | `presence.py`, `movements.py`, `jaccard.py`, `gephi_exporter.py`, `analytics.py`, `networks_extra.py`, `sensitivity_and_null.py`, `abductive.py` | Presença autoral, 4 redes direcionadas + layout fixo, matriz Jaccard 17×17, exportação Gephi/CSV/Parquet (inclusive direto do banco sem disco prévio), trajetórias, endogenia editorial, coautoria, rede institucional, afinidade temática, análise de sensibilidade (4 cenários), modelo nulo PCG64 e quadro abdutivo |
| `ui/` | `app.py`, `pages_curation.py`, `pages_analysis.py`, `pages_studio.py`, `visualizations.py`, `pdf_exporter.py` | Aplicação Streamlit de 11 telas com autenticação Modo B, renderização interativa Plotly, figuras 300 DPI Matplotlib e exportador nativo Markdown → PDF A4 |

### 4.2 Interface Web em Streamlit (11 Telas)
1. **Dashboard de qualidade:** KPIs globais, cobertura e completude por periódico (17 títulos), achados `VAL-001..VAL-014` e avisos de ausência/viés.
2. **Importação e gestão do corpus:** seleção de pastas locais, relatório de compatibilidade, execução dos Sprints 1 e 2 e registro de decisões sobre divergências metodológicas (`DIV-M1..M8`).
3. **Explorador de registros:** consulta paginada e filtrável de artigos, autorias, afiliações, palavras-chave e proveniência.
4. **Desambiguação de autores:** fila de candidatos `autor` com evidências lado a lado (ORCID, coautores, instituições, janela temporal) e decisão humana reversível.
5. **Reconciliação institucional:** fila de candidatos `instituicao`, sugestões opcionais do Ollama (quando em execução local) e exportação/importação OpenRefine.
6. **Curadoria temática:** revisão de termos controlados, equivalências terminológicas e categorização temática.
7. **Configuração da análise temporal:** listagem e criação de esquemas temporais personalizados, disparo da Camada Gold (Sprint 3) e das Análises Complementares + Modelo Nulo (Sprint 5) sob qualquer esquema ou filtro de sensibilidade.
8. **Visualizações de redes e matrizes:** 4 redes direcionadas interativas (Plotly), matriz de Jaccard 17×17, painel de análises complementares/sensibilidade/modelo nulo (com leitura direta de `execucao_pipeline.summary_json` na nuvem) e editor do Quadro de Interpretação Abdutiva.
9. **Histórico de decisões:** auditoria completa de `decisao_curadoria` (com botão de reversão justificada), `historico_openrefine`, `divergencia_metodologica` e `cache_semantico_llm`.
10. **Exportação de dados e relatórios:** geração e download em 1 clique de figuras 300 DPI, pacote Gold + Gephi (`.zip` gerado direto do banco), pacote de revisão humana (`.xlsx`), 4 CSVs OpenRefine (`.zip`), Quadro Abdutivo (MD/PDF), Relatório de Reprodutibilidade (MD/PDF) e coletânea de relatórios metodológicos em PDF.
11. **Estúdio de curadoria em lote & APIs:** substituto nativo em Python do OpenRefine com 6 abas — Clustering de Instituições (linhas expansíveis para inspeção variante a variante), Clustering de Termos, Desmembramento de Palavras-Chave Compostas (`VAL-012`), Seções Fronteiriças em Lote (`VAL-011`), Higienização Tipográfica + Resolução `VAL-008` via ORCID API, e Enriquecimento Externo (ROR v2, Crossref, OpenAlex) com logs JSON reproduzíveis.

### 4.3 Interface de Linha de Comando (14 Subcomandos CLI)
Exposta como `python -m scientiagraph.cli <comando>` (ou `scientiagraph <comando>` após instalação editable):
- **Ingestão e Curadoria:** `ingest-validate`, `reconcile-deterministic`, `record-decision`, `import-openrefine-history`, `import-openrefine-institutions`.
- **Camada Semântica (Ollama):** `semantic-check`, `semantic-assist`, `semantic-eval`.
- **Camada Gold, Análises e Publicação:** `build-gold`, `run-analytics`, `export-figures`, `export-reports-pdf`.
- **Dual Backend & Congelamento:** `migrate-sqlite-to-postgres`, `export-postgres-to-sqlite`.

---

## 5. Modelo Relacional Físico (29 Tabelas) e Dual Backend

### 5.1 Inventário das 29 tabelas físicas (SQLite e PostgreSQL 17)

| Grupo | Tabela | Finalidade estrutural | Linhas atuais (Supabase) |
|---|---|---|---:|
| **A. Governança** | `execucao_pipeline` | Histórico de execuções, `code_version`, `config_hash` e resumos JSON | 12 |
| | `esquema_periodizacao` | Esquemas temporais configuráveis (`bienal_2016_2025`, `qualis_2015_2025`, `piloto_2015_2025` + customizados) | 3 |
| | `divergencia_metodologica` | Registro explícito de conflitos entre documentos e decisões do pesquisador | 8 |
| **B. Camada Bronze** | `bronze_arquivo` | Inventário de arquivos originais (XLSX, CSV, JSON, ZIP) com `SHA-256` | 1.284 |
| | `bronze_esquema_aba` | Diagnóstico de colunas, aliases e compatibilidade por aba | 224 |
| | `bronze_registro_bruto` | Cópia imutável linha a linha em `payload_json` + `row_sha256` | 72.796 |
| **C. Silver — Autoridades** | `periodico` | Catálogo de periódicos (17 do corpus + 3 de referência, Qualis, URLs, flags) | 20 |
| | `fasciculo` | Fascículos/edições normalizados por periódico e ano | 476 |
| | `instituicao` | Autoridade institucional (nome canônico, sigla, UF, país, `ror_id`, `wikidata_id`) | 4.645 |
| | `autor` | Autoridade autoral (nome canônico, `orcid`, método de desambiguação, variantes) | 12.795 |
| | `categoria_tematica` | Taxonomia temática de alto nível (curadoria Bloco III/V) | 0 |
| | `termo_autoridade` | Vocabulário normalizado de termos/descritores | 18.435 |
| **C. Silver — Bibliográficos** | `artigo` | Entidade bibliográfica canônica (título, ano, DOI, idioma, elegibilidade, 6 campos de proveniência) | 7.207 |
| | `registro_editorial_original` | Preserva cada registro editorial recebido mesmo após deduplicação/traduções | 7.207 |
| | `ocorrencia_autoria` | Relação N:1 entre artigo e autor, com ordem, nome observado, ORCID e proveniência | 17.320 |
| | `ocorrencia_instituicao` | Relação N:N (0 ou mais) entre ocorrência de autoria e instituição (Bloco II) | 15.527 |
| | `palavra_chave` | Ocorrências de palavras-chave por artigo (preservando forma original e idioma) | 47.375 |
| | `termo_titulo` | Termos relevantes extraídos de títulos para análise temática complementar | 0 |
| **D. Validação, Curadoria & Caches** | `achado_validacao` | Achados determinísticos `VAL-001..VAL-014` com severidade (`erro`/`alerta`/`info`) | 3.462 |
| | `candidato_reconciliacao` | Fila de candidatos (duplicatas, autores, instituições, termos, categorias) | 6.658 |
| | `decisao_curadoria` | Log auditável e reversível de toda decisão humana (com `estado_anterior_json` / `estado_novo_json`) | 16 |
| | `historico_openrefine` | Registro versionado com `SHA-256` dos históricos JSON do OpenRefine e do Estúdio em Lote | 5 |
| | `cache_semantico_llm` | Cache determinístico por hash das chamadas ao Ollama (modelo, prompt, latência, validade JSON) | 0 |
| | `cache_reconciliacao_externa` | Cache por hash `SHA-256` das consultas às APIs externas (ROR, ORCID, Crossref, OpenAlex) | 0 |
| **E. Camada Gold** | `gold_presenca` | Presença de autores distintos por `(esquema_id, per_id, periodo_codigo)` | 31.915 |
| | `gold_movimentacao` | Movimentações direcionadas `(P_t → P_{t+1}, per_origem != per_destino)` com flag `eh_circulacao_nova` | 9.968 |
| | `gold_jaccard` | Matriz 17×17 de similaridade de Jaccard preservando `n_a`, `n_b`, `intersecao`, `uniao` e sobreposição | 578 |
| | `gold_layout_no` | Coordenadas `(x, y)` bloqueadas (`locked = 1`) para comparabilidade visual entre períodos | 34 |
| | `gold_hipotese_abdutiva` | Quadro estruturado de interpretação abdutiva (Etapa 13) | 4 |

### 5.2 Arquitetura Dual Backend (SQLite Local + PostgreSQL/Supabase) e Segurança
O módulo `src/scientiagraph/db/backend.py` permite que toda a base de código opere de forma transparente sobre dois bancos sem duplicação de lógica:

1. **Modo A — Local (SQLite 3):** arquivo único `data/scientiagraph.db`, `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`, zero latência de rede, ideal para desenvolvimento, execução do Ollama local e arquivamento final do Bloco VI.
2. **Modo B — Colaborativo em Nuvem (Supabase PostgreSQL 17.12 + Streamlit Community Cloud):**
   - **Camada de compatibilidade (`PostgresCompatConnection` + `DualRow`):** traduz placeholders `?` → `%s`, `INSERT OR IGNORE` → `ON CONFLICT DO NOTHING`, `PRAGMA` → *no-op*, e agrupa automaticamente `executemany` em **INSERTs multi-linha de até 300 registros por pacote**, reduzindo operações em massa de dezenas de minutos para poucos segundos sobre WAN.
   - **Resiliência de driver:** tenta `psycopg` (v3) e faz fallback automático para `pg8000` (100% Python puro, sem dependências nativas `.dll`/`.so`), com parsing seguro de URL (`rsplit("@", 1)`) e TLS `sslmode=require` compatível com o *Session Pooler* do Supabase (`aws-1-sa-east-1.pooler.supabase.com:5432`).
   - **Segurança de banco e aplicação:** todas as **29 tabelas** em `public` possuem **Row Level Security (`RLS`) habilitado** e privilégios revogados (`REVOKE ALL FROM anon, authenticated`), bloqueando integralmente a exposição pública via API REST do Supabase; o acesso à interface web exige autenticação por senha compartilhada do grupo (`SCIENTIAGRAPH_APP_PASSWORD`) e identificação nominal obrigatória do revisor para autoria das decisões.

---

## 6. Motores Computacionais, Algorítmicos e Analíticos

### 6.1 Motor de Ingestão, Inventário e Compatibilidade (`bronze/`)
- Varre recursivamente pastas de entrada (`.xlsx`, `.csv`, `.json`, `.zip`), inspeciona conteúdo interno de arquivos ZIP sem extração destrutiva, calcula `SHA-256` de cada artefato e identifica arquivos duplicados por conteúdo.
- Avalia cada aba/tabela contra aliases declarativos em `config/column_mappings.yaml`, classificando compatibilidade (`compativel`, `compativel_com_aliases`, `incompativel`, `informativa`) e registrando colunas não mapeadas ou obrigatórias ausentes.

### 6.2 Motor de Validação Determinística (`VAL-001` a `VAL-014`) e Deduplicação (`silver/`)
Executa 14 verificações determinísticas reprodutíveis configuradas em `config/validation_rules.yaml`:

| Regra | Severidade | Verificação determinística |
|---|---|---|
| `VAL-001` | Erro | Campos obrigatórios ausentes (`titulo_original`, `ano`) |
| `VAL-002` | Erro | Ano de fascículo fora do recorte 2015–2025 |
| `VAL-003` | Alerta | Divergência entre ano do campo e ano no rótulo da edição |
| `VAL-004` | Info | Ano da data de publicação eletrônica difere do ano do fascículo |
| `VAL-005` | Erro | Contagem de autores informada difere da contagem observada em `ocorrencia_autoria` (ou zero autores) |
| `VAL-006` | Erro | Ordem de autoria não contígua (`1..N` com saltos ou duplicações) |
| `VAL-007` | Erro | ORCID com formato inválido ou falha no dígito verificador **ISO 7064 (MOD 11-2)** |
| `VAL-008` | Erro | Mesmo ORCID atribuído a dois autores distintos dentro do mesmo artigo |
| `VAL-009` | Erro | Sintaxe de DOI inválida |
| `VAL-010` | Erro | Seção editorial claramente inelegível (editorial, resenha, entrevista, errata, tradução etc.) |
| `VAL-011` | Alerta | Seção editorial fronteiriça (relato de experiência, comunicação oral, anais/eventos, estudo de caso, artigo de dados) encaminhada para revisão humana |
| `VAL-012` | Alerta | Palavras-chave compostas preservadas para desmembramento controlado |
| `VAL-013` | Alerta | Múltiplas afiliações ou delimitador ambíguo na ocorrência de autoria |
| `VAL-014` | Alerta | Indicadores de cobertura por periódico (`palavras-chave PT < 90%`, `afiliação < 50%` [marca de viés institucional], `URL de edição < 95%`, ausência de idioma) |

A **deduplicação bibliográfica** (`deduplicator.py`) combina chave exata por DOI normalizado, `id_oai`, e similaridade aproximada de título (`RapidFuzz`, limiares `92%` intra-periódico e `95%` inter-periódico), **sempre preservando os registros originais** e encaminhando conflitos para `candidato_reconciliacao`.

### 6.3 Motor de Desambiguação de Autores e Normalização (`silver/`)
- **Desambiguação determinística (`author_disambiguator.py`):** agrupa automaticamente apenas quando há **ORCID válido (ISO 7064) idêntico** (sem conflito `VAL-008`); autores sem ORCID permanecem separados como registros individuais até revisão humana, sendo pareados como **candidatos** com escore de evidência combinando similaridade nominal, sobreposição de coautores, instituição compartilhada e janela cronológica. **O sistema nunca funde autores exclusivamente por homonímia nem por recomendação de LLM (§7).**
- **Normalizadores (`normalizers.py`):** higienizam nomes institucionais e termos preservando a forma original e agrupando candidatos por chaves normalizadas e similaridade aproximada para revisão.

### 6.4 Motor de Curadoria em Lote & Reconciliação Externa (`batch_studio.py`, `external_reconciler.py`, `openrefine_bridge.py`)
- **Clustering estilo OpenRefine nativo em Python:** implementa os mesmos algoritmos clássicos de *Key Collision* (**Fingerprint** — Unicode NFKD, remoção de pontuação, deduplicação e ordenação alfabética de tokens — e **N-gram Fingerprint `n=2`**) além de *Nearest Neighbor* com **RapidFuzz**, com inspeção interativa variante a variante.
- **Operações em lote 100% reversíveis:** mesclagem controlada de instituições e termos, desmembramento auditado de palavras-chave compostas (`VAL-012`), adjudicação em lote de seções fronteiriças (`VAL-011`), higienização tipográfica de nomes autorais (preservando partículas `da`, `de`, `do`, `dos`, `das`, `e`, **nunca** mesclando IDs) e gravação automática de logs JSON reproduzíveis com `SHA-256` em `data/operacoes_lote/` e `historico_openrefine`.
- **Reconciliação com APIs externas em cache (`cache_reconciliacao_externa`):** conectores HTTP determinísticos com cache por hash `SHA-256` para **ROR API v2** (identificadores institucionais, país e UF), **ORCID Public API v3** (verificação oficial do titular de um ORCID e resolução reversível de `VAL-008`), **Crossref API** (verificação de DOI e metadados bibliográficos) e **OpenAlex API** (enriquecimento institucional e bibliográfico).
- **Ponte bidirecional OpenRefine (`openrefine_bridge.py`):** exporta os 4 CSVs estruturados (`openrefine_artigos.csv`, `openrefine_autores.csv`, `openrefine_instituicoes.csv`, `openrefine_palavras_chave.csv`) e reimporta tanto históricos JSON quanto tabelas reconciliadas.

### 6.5 Motor Semântico Local (`semantic/`)
- Integra-se exclusivamente ao **Ollama local** (`http://127.0.0.1:11434`), configurado em `config/ollama.yaml`:
  - **Modelo principal:** `qwen2.5:3b-instruct-q4_K_M`
  - **Modelo alternativo de avaliação:** `qwen2.5:3b-instruct-q8_0`
  - **Parâmetros obrigatórios (§8):** `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_CONTEXT_LENGTH=2048`, `temperature=0.0`, `seed=42`, `num_predict=384`.
- **Guarda de memória sem swap (`memory_guard.py`):** verifica RAM física disponível e razão *commit/física* (`<= 1.05`) antes de cada chamada (piso de `2.800 MB` para `q4_K_M` e `4.400 MB` para `q8_0`), interrompendo com segurança caso haja risco de paginação em disco.
- **Delimitadores epistêmicos:** tarefas curtas com **schemas JSON validados por Pydantic**, prompts versionados (`prompts.py`), cache determinístico por hash (`cache_semantico_llm`) e proibição arquitetural de escrita em tabelas canônicas.

### 6.6 Motor de Redes Científicas, Estatística e Interpretação Abdutiva (`gold/`)
- **Periodização configurável (`presence.py`):** suporta `bienal_2016_2025` (padrão: P1 `2016–2017` a P5 `2024–2025`), `qualis_2015_2025` (P0/Q1/Q2/P3), `piloto_2015_2025` e qualquer esquema customizado criado na Tela 7, sem acoplamento rígido no código.
- **Redes direcionadas de movimentação (`movements.py`):** gera P1→P2, P2→P3, P3→P4 e P4→P5 (ou transições do esquema ativo), **excluindo autolaços**, contabilizando cada autor **uma única vez por par `(per_origem, per_destino)` e transição**, distinguindo **circulação nova vs. recorrente**, calculando a razão **Observado ÷ Esperado ao acaso** e dimensionando nós pelo número real de artigos distintos nos dois períodos envolvidos (direto da tabela `artigo`), com **coordenadas fixas** (`gold_layout_no`, layout circular regular dos 17 periódicos) e **escala global comparável** entre as 4 redes (`viz_size` proporcional a `sqrt(n_artigos)`).
- **Matriz de Similaridade de Jaccard 17×17 (`jaccard.py`):** calculada sobre conjuntos de autores distintos no intervalo do esquema (padrão `2016–2025`), preservando `n_a`, `n_b`, `intersecao`, `uniao`, coeficiente de Jaccard e coeficiente de sobreposição (*Szymkiewicz–Simpson*).
- **Análises complementares (`analytics.py`, `networks_extra.py`):**
  - Trajetórias autorais por transição (`permanência`, `expansão`, `migração`, `entrada`, `saída`) e indicadores relativos por periódico (saldo, taxa de retenção, razão entrada/saída);
  - Endogenia editorial com denominador estrito nas ocorrências com afiliação observada, flag de vínculo discente configurável (`DIV-M8`) e alerta explícito de viés de cobertura `< 50%`;
  - Evolução temporal anual (2015–2025: artigos, autorias, média de autores/artigo, taxa de coautoria);
  - Rede de coautoria (peso inteiro ou fracionado `1/(k-1)`), comunidades Louvain (`seed=42`) e **correlação de Spearman** entre grau/força e número de periódicos visitados;
  - Rede de colaboração institucional e matriz de afinidade temática por similaridade de cosseno.
- **Análise de sensibilidade e Modelo Nulo (`sensitivity_and_null.py`):**
  - Compara 4 cenários: corpus completo (17 títulos), corpus apenas ORCID, subconjunto estrito Qualis (6 títulos) e subconjunto estrito apenas ORCID;
  - **Modelo Nulo por Permutação (`numpy.random.PCG64`, `seed=42`):** fixa os marginais por período (número de presenças de cada autor em `P_t` e volume total de cada periódico em `P_t`), permuta aleatoriamente a atribuição de periódicos dentro de cada período e calcula média nula, desvio-padrão, razão Observado/Nulo, `z-score` e **p-valor empírico com correção de continuidade `(1 + extremos) / (N + 1)`** (Phipson & Smyth, 2010), evitando `p = 0`.
- **Interpretação Abdutiva (`abductive.py`):** impõe separação estrutural obrigatória entre (1) *Evidências empíricas observadas*, (2) *Hipótese explicativa principal*, (3) *Hipóteses concorrentes* e (4) *Testes complementares necessários*.

### 6.7 Motor Visual e de Exportação Científica (`visualizations.py`, `gephi_exporter.py`, `pdf_exporter.py`)
- **Interativo:** gráficos Plotly para as 4 redes direcionadas, mapa de calor Jaccard 17×17 (com diagonal `—` e tooltips completos) e barras de `z-score` do modelo nulo.
- **Publicação 300 DPI:** painel 2×2 comparativo das 4 redes direcionadas e matriz de Jaccard 17×17 em PNG 300 DPI via Matplotlib.
- **Gephi e Ciência Aberta:** GEXF 1.2 (com namespace `viz` preservando posições, tamanhos e cores), GraphML, tabelas `nodes.csv`/`edges.csv` do Data Laboratory, tabelas CSV (UTF-8-SIG) e Apache Parquet — exportáveis diretamente do banco tanto em SQLite quanto em PostgreSQL/Supabase.
- **Relatórios PDF A4 nativos (`pdf_exporter.py`):** converte qualquer documento Markdown do projeto para PDF A4 paginado com cabeçalho/rodapé, quebra automática de tabelas e `parse_math=False`, sem nenhuma dependência de sistema operacional (sem LaTeX/WeasyPrint/Chrome).

---

## 7. Auditabilidade, Governança e Registro de Divergências

### 7.1 Trilha de auditoria de ponta a ponta
1. **Proveniência em nível de registro (Bloco II):** as tabelas `artigo`, `registro_editorial_original` e `ocorrencia_autoria` carregam os 6 atributos obrigatórios (`fonte`, `fonte_registro`, `data_coleta`, `extracao_metodo`, `status_validacao`, `validado_por`) além da referência criptográfica ao `arquivo_id` e `bruto_id` da Camada Bronze.
2. **Reversibilidade integral (`decisao_curadoria`):** toda decisão manual ou em lote (mesclagem de autores/instituições/termos, elegibilidade editorial, separação de palavras-chave compostas, correção de ORCID `VAL-008`, higienização tipográfica) registra `responsavel`, `justificativa`, `decidido_em`, `estado_anterior_json` e `estado_novo_json`. A função `revert_curation_decision()` restaura o estado exato anterior e grava um novo registro de auditoria (`reversao_de_<acao>`), sem apagar o histórico.
3. **Versionamento de execução (`execucao_pipeline`):** cada rodada grava `run_id`, `stage`, `code_version`, `config_hash` (SHA-256 concatenado de todos os YAMLs em `config/`), timestamps UTC e `summary_json`.

### 7.2 Estado consolidado das divergências metodológicas e estruturais

| Código | Categoria | Síntese da divergência | Status atual | Resolução / Controle no sistema |
|---|---|---|---|---|
| `DIV-M1` | Metodológica | Periodização bienal (2016–2025) vs Qualis (2015–2025) vs Piloto | `configuravel_em_sistema` | Todos os 3 esquemas pré-cadastrados em `config/periodizations.yaml` + criação livre na Tela 7 |
| `DIV-M2` | Metodológica | Peso das arestas absoluto vs Observado ÷ Esperado | `configuravel_em_sistema` | Ambos calculados e exportados simultaneamente nos arquivos Gephi (GEXF/GraphML/CSV) |
| `DIV-M3` | Metodológica | 3 versões conflitantes de *Ciência da Informação* (ChatGPT 360 vs Claude 299 vs Parcial 310) | **`decidida_pesquisador`** | Mantida `Parcial` (310 originais; 99,03% DOI; 100% afiliação) com 11 registros marcados inelegíveis de forma reversível (`299` elegíveis) |
| `DIV-M4` | Metodológica | Pasta inicial com 15/17 periódicos (ausência prévia de PCI e Em Questão) | **`decidida_pesquisador`** | Auditoria prévia concluída (`docs/06_auditoria_previa_emq_pci_ciinf.md`) e incorporação de PCI (450) e Em Questão (605) fechando 17/17 periódicos |
| `DIV-M5` | Metodológica | Contradição empírica na tolerância C5 (*Múltiplos Olhares/MI* em 2016 e *I&S* em 2022) | `aberta` | Preservação transparente no banco + flag `c5_tolerancia_flag` para decisão analítica do grupo |
| `DIV-M7` | Metodológica | Recorte ampliado (17 títulos) vs critério estrito do enunciado (6 títulos) | `configuravel_em_sistema` | Flag `in_strict_6_subset` + análise de sensibilidade automática comparando 17 vs 6 títulos |
| `DIV-M8` | Metodológica | Decisões abertas dos Blocos II/III (peso de coautoria, vínculo discente, seções fronteiriças) | `aberta` | Parâmetros explícitos nas Telas 7 e 11 (`fractional_coauthorship`, `include_student_ties`, fila `VAL-011`) |
| `DIV-S1` | Estrutural | Heterogeneidade de cabeçalhos, formatos de ORCID/DOI, delimitadores e redundância XLSX/ZIP | `configuravel_em_sistema` | Mapeamentos declarativos em `config/column_mappings.yaml`, deduplicação SHA-256 e parser tolerante |

---

## 8. Reprodutibilidade Integral e Verificação Automatizada

### 8.1 Garantias de reprodutibilidade
- **Determinismo computacional:** hashes `SHA-256` para IDs e inventário; ordenação determinística em todas as consultas e algoritmos; sementes fixas (`seed = 42`) em `PCG64` (modelo nulo), `Louvain` (comunidades) e `Ollama` (`temperature = 0.0`).
- **Configuração externa versionada:** alterações de periódicos, mapeamentos, regras ou periodizações alteram automaticamente o `config_hash` gravado em `execucao_pipeline`.
- **Relatório automatizado de reprodutibilidade:** gerável sob demanda em Markdown e PDF na Tela 10, consolidando versão do código, inventário Bronze/Silver/Gold, estado de todas as divergências e últimas execuções.
- **Protocolo de congelamento (Bloco VI):** ao término da curadoria colaborativa em nuvem, o comando `export-postgres-to-sqlite` congela o banco PostgreSQL do Supabase em um único arquivo `scientiagraph_final_congelado.db` (SQLite) para arquivamento permanente e depósito de dados abertos junto ao manuscrito científico.

### 8.2 Suíte de testes automatizados (`pytest`)
O projeto mantém **31 testes automatizados** distribuídos em **13 arquivos de teste** (`tests/`), todos executáveis sem acesso à rede nem serviços externos:
- `test_bronze_scanner.py` e `test_compatibility.py`: varredura de arquivos, ZIPs, SHA-256, deduplicação de artefatos e compatibilidade de abas.
- `test_db_schema.py` e `test_pipeline_idempotency.py`: integridade das 29 tabelas, chaves estrangeiras, `CHECK` constraints e reprocessamento idempotente.
- `test_validators.py` e `test_deduplicator.py`: regras `VAL-001..VAL-014`, dígito verificador ORCID ISO 7064 e detecção de duplicatas sem perda de originais.
- `test_sprint2_curation_and_reconciliation.py` e `test_sprint7_batch_studio.py`: desambiguação de autores, reversibilidade de decisões, ponte OpenRefine, clustering em lote e cache de APIs externas.
- `test_sprint3_gold_and_gephi.py`, `test_sprint4_semantic_ollama.py`, `test_sprint5_analytics_null_abductive.py`: presença, 4 redes direcionadas sem autolaços, Jaccard 17×17, guarda sem swap + cache Ollama, análises complementares, modelo nulo PCG64 e quadro abdutivo.
- `test_sprint6_ui_and_visualizations.py` e `test_dual_backend_postgres.py`: renderização *headless* das telas Streamlit (`AppTest`), figuras 300 DPI, tradução SQL Dual Backend, *batching* multi-linha no PostgreSQL, exportação Gold+Gephi direta do banco, fallback do Sprint 5 via `execucao_pipeline` e tela de login Modo B.

---

## 9. Limitações Conhecidas, Ressalvas Metodológicas e Fluxo Operacional

### 9.1 Ressalvas metodológicas transparentes
1. **Cobertura heterogênea de afiliação institucional:** *Em Questão* apresenta cobertura de afiliação de **27,39%** (sinalizada com `marca_vies_cobertura = true` conforme limiar `< 50%` do Bloco I). Indicadores de endogenia e redes institucionais devem ser reportados sempre acompanhados da taxa de cobertura por periódico.
2. **Sensibilidade da circulação à curadoria de autores sem ORCID:** no estado pré-curadoria humana, autores sem ORCID permanecem como registros individuais (para respeitar o princípio de nunca fundir por homonímia). Assim, o volume atual de **4.867 movimentações** (2016–2025) constitui um **limite inferior conservador**, tendendo a crescer conforme o grupo adjudica candidatos na Tela 4 e valida identidades.
3. **Anomalias residuais de ORCID (`VAL-008`):** 2 registros permanecem abertos para adjudicação humana na Tela 11 (Aba 5 — consulta direta à ORCID Public API v3): `P2P-6844` (ORCID `0009-0004-1292-155X`) e `TINF-5961` (ORCID `0000-0003-2257-1907`).
4. **Camada semântica Ollama restrita ao modo local:** no ambiente Streamlit Cloud (Modo B), o motor Ollama local não está disponível; tarefas semânticas assistidas por LLM local são executadas em estação local e seus registros sincronizados via banco, mantendo-se integralmente disponíveis na nuvem todos os motores determinísticos, o Estúdio em Lote e as APIs externas (ROR, ORCID, Crossref, OpenAlex).

### 9.2 Fluxo operacional recomendado para o grupo (Blocos III a VI)
1. **Curadoria colaborativa na nuvem (`scientiagraph-pbl3.streamlit.app`):** resolver os 2 alertas `VAL-008` (Tela 11, Aba 5), revisar clusters de instituições e termos (Tela 11, Abas 1–2), adjudicar seções fronteiriças `VAL-011` (Tela 11, Aba 4) e revisar candidatos de desambiguação autoral (Tela 4).
2. **Recálculo auditável da Camada Gold e Sprint 5 (Tela 7):** após cada rodada relevante de curadoria, recalcular Gold + Análises Complementares + Modelo Nulo em `bienal_2016_2025` e `qualis_2015_2025`.
3. **Interpretação e exportação científica (Telas 8 e 10):** atualizar o Quadro de Interpretação Abdutiva, baixar os pacotes **Gephi (`.zip`)**, **Figuras 300 DPI** e **Relatórios PDF A4**.
4. **Congelamento para entrega final (Bloco VI):** executar `export-postgres-to-sqlite` para gerar o artefato relacional arquivável e anexar o Relatório de Reprodutibilidade + logs JSON de curadoria ao pacote de dados abertos da pesquisa.
