# ScientiaGraph — Plataforma de Curadoria e Análise de Redes Científicas

Aplicação computacional local, modular, auditável e reprodutível desenvolvida para apoiar o **PBL 3** da disciplina *Análise de Redes Sociais e de Informação* (PPGCI / UFES), investigando a circulação longitudinal de autores, instituições e temas entre **17 periódicos brasileiros da Ciência da Informação (2015–2025)**.

---

## 1. Arquitetura em 3 Camadas

- **Camada Bronze (Imutável):** inventário completo de arquivos (`XLSX`, `CSV`, `JSON`, `ZIP`), hashes `SHA-256`, relatórios de compatibilidade de esquemas e preservação integral dos registros brutos em JSON (`bronze_arquivo`, `bronze_esquema_aba`, `bronze_registro_bruto`).
- **Camada Silver (Validada, Normalizada e Reconciliável):** modelo relacional físico fiel ao Bloco II (`periodico`, `fasciculo`, `artigo`, `registro_editorial_original`, `autor`, `ocorrencia_autoria`, `instituicao`, `ocorrencia_instituicao`, `categoria_tematica`, `termo_autoridade`, `palavra_chave`, `termo_titulo`), validações determinísticas (`VAL-001`..`VAL-014`), detecção de duplicatas, desambiguação multi-evidência de autores, normalização de instituições e termos, curadoria humana 100% reversível (`decisao_curadoria`), ponte bidirecional **OpenRefine** (`historico_openrefine`) e assistência semântica local delimitada via **Ollama** (`cache_semantico_llm`).
- **Camada Gold (Analítica e Configurável):** esquemas temporais configuráveis (`bienal_2016_2025`, `qualis_2015_2025`, `piloto_2015_2025` ou personalizados), tabela de presença, 4 redes direcionadas de movimentação sem autolaços com coordenadas fixas (`gold_layout_no`) e escalas comparáveis, matriz de similaridade de Jaccard 17×17, exportação para **Gephi** (`GEXF 1.2`, `GraphML`, `CSV`) e `Parquet`, análises complementares (trajetórias, endogenia editorial, coautoria, redes institucionais, afinidade temática e comunidades Louvain), análise de sensibilidade, modelo nulo por permutação (`PCG64`), quadro de interpretação abdutiva (`gold_hipotese_abdutiva`) e figuras 300 DPI.

---

## 2. Estrutura do Repositório

```text
scientiagraph/
├── config/
│   ├── journals_registry.yaml       # Funil dos 20 periódicos (17 corpus + 3 excluídos; flag estrito-6)
│   ├── column_mappings.yaml         # Mapeamento configurável de abas e colunas
│   ├── periodizations.yaml          # Esquemas temporais configuráveis (§9)
│   ├── validation_rules.yaml        # Regras determinísticas de validação e elegibilidade
│   └── ollama.yaml                  # Configuração semântica local sem swap (§8)
├── docs/
│   ├── 01_auditoria_e_divergencias.md
│   ├── 02_plano_tecnico_e_sprints.md
│   ├── 03_modelo_relacional_fisico.sql
│   ├── 04_contratos_modulos.md
│   ├── 05_estrategia_testes_e_aceite.md
│   └── sprint_01_relatorio.md .. sprint_06_relatorio.md
├── scripts/
│   ├── start_ollama_scientiagraph.ps1   # Inicia Ollama com as 5 variáveis obrigatórias (§8)
│   └── run_scientiagraph_ui.ps1         # Inicia a interface local Streamlit (§12)
├── src/scientiagraph/
│   ├── bronze/                      # Varredura, compatibilidade e ingestão imutável
│   ├── db/                          # Schema SQLite (28 tabelas) e gestão de execuções
│   ├── silver/                      # Parser, loader, validadores, deduplicação, curadoria, OpenRefine
│   ├── semantic/                    # Guarda de RAM sem swap, prompts versionados, cliente Ollama
│   ├── gold/                        # Presença, movimentações, Jaccard, Gephi, analytics, modelo nulo, abdutivo
│   ├── ui/                          # Interface Streamlit (10 telas) + visualizações Plotly/Matplotlib 300 DPI
│   └── cli.py                       # Interface de linha de comando completa
└── tests/                           # 22 testes automatizados (Pytest + Streamlit AppTest)
```

---

## 3. Como Executar

### 3.1 Suíte de Testes Automatizados
```powershell
.\.venv\Scripts\pytest.exe -v
```

### 3.2 Interface Local Streamlit (10 Telas — §12)
```powershell
.\scripts\run_scientiagraph_ui.ps1
# ou informando banco e porta explicitamente:
.\scripts\run_scientiagraph_ui.ps1 -DbPath "data\scientiagraph.db" -Port 8501
```

### 3.3 Pipeline Completo via CLI (Reprodução Headless)
```powershell
$env:PYTHONPATH="src"

# Sprint 1 — Ingestão Bronze + Carga Silver + Validação Determinística + Deduplicação
.\.venv\Scripts\python.exe -m scientiagraph.cli ingest-validate `
  --source "G:\Meu Drive\PBL3 — Auditoria dos 15 periódicos — 2015 a 2025" `
  --db "data/scientiagraph.db" --reports "data/reports"

# Sprint 2 — Desambiguação determinística, normalização, pacote de revisão humana e CSVs OpenRefine
.\.venv\Scripts\python.exe -m scientiagraph.cli reconcile-deterministic --db "data/scientiagraph.db"

# Sprint 3 — Camada Gold (presença, 4 redes direcionadas, Jaccard 17×17, Gephi GEXF/GraphML/CSV e Parquet)
.\.venv\Scripts\python.exe -m scientiagraph.cli build-gold --db "data/scientiagraph.db" --scheme bienal_2016_2025

# Sprint 4 — Camada Semântica Local (Ollama — opcional, somente sugestão, sem swap)
.\scripts\start_ollama_scientiagraph.ps1
.\.venv\Scripts\python.exe -m scientiagraph.cli semantic-check
.\.venv\Scripts\python.exe -m scientiagraph.cli semantic-assist --db "data/scientiagraph.db" --type reconciliacao_instituicao --limit 10

# Sprint 5 — Análises complementares, sensibilidade, modelo nulo por permutação e quadro abdutivo
.\.venv\Scripts\python.exe -m scientiagraph.cli run-analytics --db "data/scientiagraph.db" --scheme bienal_2016_2025 --permutations 200 --seed 42

# Sprint 6 — Exportação de figuras científicas em 300 DPI
.\.venv\Scripts\python.exe -m scientiagraph.cli export-figures --db "data/scientiagraph.db" --scheme bienal_2016_2025 --dpi 300
```

---

## 4. Princípios Obrigatórios Garantidos (§3)

1. Fontes originais preservadas integralmente na camada Bronze com inventário `SHA-256`.
2. Separação estrita entre dados observados (`_original`), normalizados (`_normalizado`), inferidos (`sugestao_ia_json`) e derivados (`gold_*`).
3. A IA local (Ollama) nunca altera o corpus canônico; toda alteração estrutural exige decisão humana explícita.
4. Métodos determinísticos priorizados em todas as etapas; reexecuções idempotentes com IDs internos estáveis.
5. Divergências metodológicas registradas em `divergencia_metodologica` e `docs/01_auditoria_e_divergencias.md`, sem resolução silenciosa.
6. Ausência de metadado tratada como ausência (nunca como evidência negativa).
7. Todas as decisões de curadoria e integrações OpenRefine são auditáveis e integralmente reversíveis (`decisao_curadoria`).
8. Nenhum resultado científico fictício é gerado.
