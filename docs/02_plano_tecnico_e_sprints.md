# Plano Técnico de Implementação e Roadmap de Sprints

**Projeto:** ScientiaGraph — Plataforma de Curadoria e Análise de Redes Científicas  
**Arquitetura:** Três camadas (**Bronze → Silver → Gold**) sobre **SQLite 3** + **Python 3.11+**, com **Ollama** local opcional/delimitado (Sprints futuros), integração bidirecional com **OpenRefine**, exportação **Gephi (GEXF/GraphML/CSV)** e interface **Streamlit**.

---

## 1. Arquitetura em Três Camadas

```
[Pasta de Entrada (XLSX, CSV, JSON, ZIP)]
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ CAMADA BRONZE (Imutável)                                 │
│ • Scanner recursivo + inspeção de ZIPs                   │
│ • Cálculo SHA-256, classificação de papel e deduplicação │
│   de arquivos idênticos                                  │
│ • Relatório de Compatibilidade de Esquemas               │
│ • Persistência lossless em bronze_arquivo /              │
│   bronze_esquema_aba / bronze_registro_bruto (JSON)      │
└─────────────────────────┬────────────────────────────────┘
                          │ Carga idempotente e rastreável
                          ▼
┌──────────────────────────────────────────────────────────┐
│ CAMADA SILVER (Validada, Normalizada e Curada)           │
│ • Tabelas de autoridade (periodico, autor, instituicao,  │
│   termo_autoridade, categoria_tematica)                  │
│ • Entidades observadas (fasciculo, artigo,               │
│   registro_editorial_original, ocorrencia_autoria,       │
│   ocorrencia_instituicao, palavra_chave)                 │
│ • Validação determinística -> achado_validacao           │
│ • Deduplicação / Desambiguação -> candidato_reconciliacao│
│ • Curadoria reversível -> decisao_curadoria + OpenRefine │
│ • Camada semântica (Ollama) -> sugestões apenas em       │
│   candidato_reconciliacao / cache_semantico_llm          │
└─────────────────────────┬────────────────────────────────┘
                          │ Projeção configurável por esquema
                          ▼
┌──────────────────────────────────────────────────────────┐
│ CAMADA GOLD (Produtos Analíticos e Exportação)           │
│ • Tabelas de presença (autor / instituição / categoria)  │
│ • 4 redes direcionadas de movimentação (P1→P2..P4→P5)    │
│   sem autolaços, layout de nós fixo (gold_layout_no)     │
│ • Matriz de similaridade Jaccard 17×17 (2016–2025)       │
│ • Coautoria, endogenia, comunidades, modelos nulos       │
│ • Interpretação abdutiva + Exportação Gephi / Parquet    │
└──────────────────────────────────────────────────────────┘
```

---

## 2. Alinhamento aos 10 Princípios Obrigatórios (§3)

1. **Preservação integral dos originais:** `bronze_registro_bruto` guarda cada linha bruta em JSON com `row_sha256`, e `registro_editorial_original` preserva os metadados originais de cada registro editorial.
2. **Separação observado / normalizado / inferido / derivado:** colunas `_original` nunca são sobrescritas; valores tratados ficam em colunas `_normalizado`, tabelas de autoridade ou coluna `origem_camada`.
3. **IA nunca altera o corpus canônico:** o módulo Ollama (Sprint 4) só escreve em `cache_semantico_llm` e `candidato_reconciliacao.sugestao_ia_json`; somente decisões humanas ou regras determinísticas auditadas promovem alterações na Silver.
4. **Determinismo primeiro:** validação estrutural, ORCID ISO 7064, DOI, ano do fascículo, deduplicação bibliográfica, blocagem de autores e métricas de rede são 100% determinísticos.
5. **Proveniência completa:** 6 campos do Bloco II (`fonte`, `fonte_registro`, `data_coleta`, `extracao_metodo`, `status_validacao`, `validado_por`) + `execucao_pipeline` + `config_hash`.
6. **IDs internos estáveis:** geração determinística baseada em chave natural estável (`ART-...`, `OCO-...`, `FAS-...`, `PAL-...`) preservada entre reexecuções.
7. **Idempotência e incrementalidade:** `UPSERT` controlado por chaves naturais e hashes SHA-256; reprocessar a mesma pasta não duplica linhas nem altera IDs estáveis.
8. **Ausência ≠ evidência negativa:** sentinelas textuais (`ausente nas fontes...`) são normalizadas como `NULL` + flag explícito de ausência; nunca há imputação.
9. **Reversibilidade:** toda alteração de curadoria gera evento em `decisao_curadoria` com `estado_anterior_json` e `estado_novo_json`, permitindo reversão auditada.
10. **Zero resultados fictícios:** ausência de cobertura ou pendências bloqueiam declarações de completude e aparecem explícitas nos relatórios.

---

## 3. Organização em Sprints Incrementais

| Sprint | Foco e Entregáveis | Critério de Saída (Gate) |
|---|---|---|
| **Sprint 1 (Atual — Fundação)** | Infraestrutura SQLite (DDL completo), configs YAML, scanner Bronze (XLSX/CSV/JSON/ZIP + SHA-256), relatório de compatibilidade, carga idempotente Bronze→Silver, validação determinística completa, deduplicação bibliográfica por candidatos, CLI, suíte `pytest` e execução real no corpus. | 100% dos testes unitários e de integração passando; execução real sem perda de registros; reexecução idempotente comprovada; zero alteração silenciosa. |
| **Sprint 2 — Reconciliação Determinística e OpenRefine** | Bloqueio e desambiguação determinística de autores (ORCID + nome + coautores + afiliação + cronologia, sem fusão apenas por nome), segmentação e normalização determinística de instituições e palavras-chave, exportação/importação de CSVs e histórico JSON do OpenRefine, motor de `decisao_curadoria` com reversão (`undo`). | Pipeline de candidatos de autores/instituições/termos + fluxo round-trip OpenRefine + teste de reversão de decisões passando. |
| **Sprint 3 — Camada Gold Obrigatória e Exportação Gephi** | Motor de periodização configurável (`bienal_2016_2025` e `qualis_2015_2025`), tabela de presença, 4 redes direcionadas (`P1→P2`..`P4→P5`) sem autolaços, dimensionamento de nós por artigos distintos da base bibliográfica, layout fixo comparável, matriz Jaccard 17×17 (preservando interseção, união, $N_A$, $N_B$), exportação GEXF/GraphML/CSV/Parquet. | Testes de propriedades matemáticas (simetria Jaccard, ausência de autolaços, contagem única por autor/par/transição, paridade de nós com base bibliográfica). |
| **Sprint 4 — Camada Semântica Local (Ollama)** | Cliente Ollama com parâmetros rígidos (`OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_CONTEXT_LENGTH=2048`), guardião de memória sem swap (interrupção segura), temperatura 0, schemas JSON Pydantic, prompts versionados, cache em `cache_semantico_llm`, suporte a `qwen2.5:3b-instruct-q4_K_M` e avaliação comparativa com `qwen2.5:3b-instruct-q8_0`. | Testes com mock + teste de guardião de RAM + verificação de que nenhuma chamada LLM altera tabelas canônicas. |
| **Sprint 5 — Análises Complementares e Sensibilidade** | Indicadores relativos (`Observado ÷ Esperado`), circulação nova vs permanência, trajetórias (permanência/expansão/migração/entrada/saída), endogenia editorial, coautoria, colaboração institucional, afinidade/difusão temática, detecção de comunidades, análise de sensibilidade (17 vs 6 títulos) e modelos nulos por permutação + módulo abdutivo estruturado. | Testes estatísticos determinísticos (semente fixa) e documentação das premissas nulas. |
| **Sprint 6 — Interface Streamlit e Pacote de Reprodutibilidade** | Aplicação Streamlit completa (10 páginas do §12): Dashboard de qualidade, Importação/gestão do corpus, Explorador, Desambiguação de autores, Reconciliação institucional, Curadoria temática, Configuração temporal, Visualizações de redes e matrizes (Plotly/Matplotlib), Histórico de decisões (com reversão), Exportação de relatórios e pacote reprodutível final. | Fluxo ponta a ponta testado na UI + guia de reprodução independente. |
