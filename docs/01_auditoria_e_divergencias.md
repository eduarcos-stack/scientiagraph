# Auditoria Documental, Inventário do Corpus e Registro de Divergências

**Projeto:** ScientiaGraph — PBL 3 (ARSI / PPGCI-UFES)  
**Data da inspeção:** 2026-12-09  
**Princípio aplicado:** Toda divergência entre documentos metodológicos e dados reais é identificada e registrada explicitamente, **sem resolução silenciosa**.

---

## 1. Inventário Integral das Fontes Inspecionadas

### 1.1 Documentação metodológica fornecida
| Documento | Data / Referência | Papel no projeto |
|---|---|---|
| Bloco I — Protocolo de seleção do corpus e pergunta de pesquisa | 15/10/2026 (atualizado 22–23/10/2026) | Critérios C1–C7, funil dos 20 periódicos BRAPCI → 17 no corpus, pergunta central, limitações |
| Bloco II — Modelo conceitual e dicionário de dados | 15/10/2026 (atualizado 23/10/2026) | **Referência principal** de entidades (9), relacionamentos (10), dicionário de campos e proveniência (6 campos) |
| Bloco III — Etapa 5 (estudo-piloto e dataficação) | 22/10/2026 (atualizado 23/10/2026) | Piloto de 68 artigos (6 títulos), prioridades de fontes, validação IA, ajustes 1–13 |
| Bloco III — Escopo de trabalho (Etapas 5 a 7) | 23/10/2026 | Metas M5.1–M7.4, divisão de papéis, critérios de aceite e integração com OpenRefine |
| Ampliação do corpus pelo C3 ampliado | 22–23/10/2026 | Diagnóstico OAI/Crossref/UnB dos 11 títulos novos |
| Status do trabalho (Blocos I a III) | 23/10/2026 | Síntese de decisões em vigor e pendências |
| Figuras ilustrativas (4 imagens) | Fornecidas no prompt | Fluxo Blocos I–VI, tabela de movimentações (P1–P5 bienais 2016–2025), rede direcionada, matriz Jaccard |
| Prompts de coleta (17 periódicos) + Relatórios metodológicos (`RBBD`, `RDBCI`, `EMQ`, `I&S`) | Out–Nov/2026 | Padrão das 6 abas XLSX, 4 CSVs, regras de coleta e controles de qualidade |

### 1.2 Dados reais inspecionados (17 periódicos — 7.207 artigos, 17.320 autorias, 47.377 unidades de palavras-chave)
1. **Pasta `g:\Meu Drive\PBL3 — Auditoria dos 15 periódicos — 2015 a 2025\`** (30/11/2026):
   - 15 planilhas auditadas parciais (`PBL3_<sigla>_2015-2025_parcial.xlsx`), 15 pacotes ZIP correspondentes (`*_pacote_parcial.zip`) e 1 consolidado (`PBL3_consolidado_2015-2025.csv`).
   - Subtotal: **6.152 artigos**, **14.742 autorias**, **44.606 palavras-chave**.
2. **Pasta `G:\Meu Drive\02_ACADEMICO\Mestrado_UFES\Disciplinas\PBL - Redes\`** (out–nov/2026):
   - **`Em Questão` (`emq`)**: `Em Questão/PBL3_EMQ_2015-2025/PBL3_EMQ_2015-2025/planilha/PBL3_Em_Questao_2015-2025.xlsx` (idêntica por SHA-256 `611176761e8f` a `Planilhas/Em Questao.xlsx`): **605 artigos**, **1.519 autorias**, **486 palavras-chave** (Dialnet 2015–2022 + SciELO 2023–2025; OAI UFRGS inacessível).
   - **`Perspectivas em Ciência da Informação` (`pci`)**: `Noteboook/PBL3_Perspectivas_em_CI_2015-2025.xlsx` (idêntica por SHA-256 `74383e32ea12` a `Planilhas/Perspectivas em Ciência da Informação.xlsx`): **450 artigos**, **1.059 autorias**, **2.285 palavras-chave**.
   - **Versão alternativa divergente de `Ciência da Informação`**: `Planilhas/Ciencia da Informacao_ChatGPT.xlsx` (**360 artigos**) vs `Planilhas/Ciencia da Informacao_Claude.xlsx` (**299 artigos**) vs `PBL3_ciinf_2015-2025_parcial.xlsx` (**310 artigos**).

---

## 2. Divergências Metodológicas Registradas

| Código | Divergência | Fontes em conflito | Tratamento no ScientiaGraph |
|---|---|---|---|
| **DIV-M1** | **Periodização analítica**: 5 biênios 2016–2025 (`P1..P5`) vs 4 períodos Qualis (`P0 2015–16, Q1 2017–20, Q2 2021–24, P3 2025`) vs 4 estratos do piloto (`2015–17, 2018–20, 2021–23, 2024–25`). | Especificação §9–10 + figuras vs Bloco I §5.1 / Bloco II / Status vs Bloco III Etapa 5 §5.1 | **Configurável** em `config/periodizations.yaml` e `esquema_periodizacao`. Padrão `bienal_2016_2025` para produtos obrigatórios §10; `qualis_2015_2025` disponível como preset. |
| **DIV-M2** | **Peso das arestas na movimentação direcionada**: contagem absoluta de autores distintos (`A -> B`, sem autolaços) vs razão `Observado ÷ Esperado ao acaso` separando circulação nova de permanência. | Especificação §10 + figura vs Bloco I §4–5.1 / Bloco II | Calcular e armazenar ambas as métricas na camada Gold, expondo-as separadamente na interface e na exportação Gephi. |
| **DIV-M3** | **Três versões de `Ciência da Informação` (`ciinf`)**: 360 artigos (`ChatGPT`, versões linguísticas separadas) vs 299 (`Claude`, 49 traduções unificadas) vs 310 (`Auditoria parcial`). | `Planilhas/Ciencia da Informacao_*.xlsx` vs `Auditoria dos 15 periódicos/PBL3_ciinf_*` | **Encerrada (2026-12-10, ver `docs/06_auditoria_previa_emq_pci_ciinf.md`):** Mantida `PBL3_ciinf_2015-2025_parcial.xlsx` (310 registros originais, 99,03% DOI, 100% afiliação), descartada `ChatGPT` (50 traduções paralelas) e marcados como inelegíveis de forma reversível os 11 registros (`10 Comunicação Oral` + `1 ERCIM FIERCI 2024`), totalizando **299 artigos elegíveis** com 296 DOIs preservados. |
| **DIV-M4** | **Pasta de auditoria contém 15 de 17 periódicos**: `Em Questão` e `PCI` não estão em `Auditoria dos 15 periódicos` e ainda não passaram pela mesma rodada de auditoria de 30/11/2026. | Pasta `Auditoria dos 15` vs corpus de 17 títulos do Bloco I | **Encerrada (2026-12-10, ver `docs/06_auditoria_previa_emq_pci_ciinf.md`):** Após auditoria determinística prévia (0 erros críticos, 0 duplicatas), incorporados **PCI (450)** e **Em Questão (605)** com marca automática de viés institucional (`27,39% < 50%`), fechando **17/17 periódicos** (7.207 artigos totais, 7.196 elegíveis) e **6/6 no subconjunto estrito Qualis**. |
| **DIV-M5** | **Contradição empírica sobre tolerância C5 (`MI` em 2016 e `I&S` em 2022)**: Bloco I (23/10) registra `MI` sem fascículo em 2016 e `I&S` sem DOI em 2022; nas planilhas reais, `mi` possui **35 artigos em 2016** e `ies` possui **9 artigos em 2022**. | Bloco I §1.1/§5 vs planilhas `PBL3_mi_*` e `PBL3_ies_*` | Registrada no catálogo `divergencia_metodologica` para atualização do relatório do Bloco I pelo pesquisador. |
| **DIV-M6** | **Cobertura real de afiliação difere do diagnóstico preliminar**: `PCI` (98,2%) e `I&S` (97,5%) superam o alerta de 50% do Bloco I, enquanto `Em Questão` (27,4%) fica abaixo de 50% (marca de viés institucional), `MI` tem 63,2% e `P2P` 82,8%. | Bloco I §2/§5 vs dados reais das planilhas | Calculado dinamicamente pelo validador determinístico em cada execução; marca de viés institucional aplicada automaticamente se `< 50%`. |
| **DIV-M7** | **Recorte C3 ampliado (17 títulos) vs estrito do enunciado (6 títulos)** + sobreposição da `AtoZ` com PBL 1. | Bloco I §1.1 (pendente aval do professor) | Cada periódico carrega `in_corpus_17` e `in_strict_6_subset` no banco, permitindo análise de sensibilidade 17 vs 6 com 1 clique. |
| **DIV-M8** | **Decisões metodológicas em aberto herdadas dos Blocos II e III**: peso da coautoria (inteiro vs fracionado), afiliação múltipla (1 vs 1/k), vínculo discente, precedência OJS/MARCXML vs PDF, elegibilidade de seções fronteiriças (ex.: `ERMIL`, `Short Papers`, `Comunicação Oral`, `Estudos de Caso`, `Melhores Trabalhos`), critério de termos de título e origem do vocabulário controlado. | Bloco II p.8, Bloco III Escopo p.9, Relatórios `RBBD`/`RDBCI`/`EMQ` | Mantidas como parâmetros explícitos / filas de revisão humana; nenhuma assumida silenciosamente. |
| **DIV-M9** | **Chave primária de Instituição**: `ins_id` (Bloco II) vs `inst_id` (Bloco III Escopo). | Bloco II p.3–6 vs Bloco III Escopo p.4 | Adotado `ins_id` (Bloco II, referência principal §6), com suporte a alias `inst_id` em exportadores/mapeamentos. |

---

## 3. Divergências Estruturais Detectadas nos Dados Reais

| Código | Divergência estrutural | Onde ocorre | Tratamento determinístico |
|---|---|---|---|
| **DIV-S1** | **Cabeçalhos heterogêneos** entre `AtoZ` (`Palavras-chave em português`, `Afiliação original`, `Nome no OAI`, `Termo original`, `Quantidade de artigos científicos selecionados`), demais 14 auditadas (`Palavras-chave (pt)`, `Afiliação (como na fonte)`...), `CIINF_Claude` (26 cols em `Artigos`, 5 em `Edições`) e CSVs `EMQ` (`snake_case`). | Planilhas XLSX e CSVs | `config/column_mappings.yaml` com aliases normalizados + preservação de colunas extras em `extras_json` + relatório de compatibilidade. |
| **DIV-S2** | **Layout heterogêneo das abas `Leia-me` e `Qualidade`**: 2 cols vs 1 col livre; `Qualidade` com cabeçalho na linha 1 (4 cols) vs título na linha 1 e cabeçalho na linha 2 (3 ou 4 cols), além de fórmulas sem cache em `CIINF_Claude`. | 15 auditadas vs `EMQ`/`PCI`/`CIINF_Claude` | Parser adaptativo para `Leia-me`/`Qualidade` (informativas); métricas oficiais sempre recalculadas diretamente das tabelas Silver. |
| **DIV-S3** | **ORCID em formatos mistos**: número puro (`0000-0002-...`) vs URL `http(s)://orcid.org/...`. | `logeion`, `p2p`, `racb`, `rici` (100% URL), `ciinf` (misto) | Preserva `orcid_original`; extrai `orcid_normalizado` (16 dígitos + hífens) e valida dígito verificador **ISO 7064 MOD 11-2** + unicidade intra-artigo. |
| **DIV-S4** | **DOI em formatos mistos**: URL `https://doi.org/10....` vs bare `10....`, e 0 DOIs em `racb`. | `atoz`, `logeion`, `p2p` (bare), `ciinf` (misto), demais (URL) | Preserva `doi_original`; deriva `doi_normalizado` (`10.xxxx/...` em minúsculas); valida sintaxe `^10\.\d{4,9}/\S+$`. |
| **DIV-S5** | **Múltiplas afiliações com delimitadores incompatíveis e falsos positivos**: `; ` (`atoz`, incluindo `Ufes; Brasil`), ` / ` (`logeion`), ` | ` (`rbbd`, `rici`, `transinfo`, incluindo hierarquia `UFF | SDC | BCG` e entidade HTML `&amp;`). | `atoz`, `logeion`, `rbbd`, `rici`, `transinfo`, `emq` | Preserva `afiliacao_original`; segmentação conservadora registrada em `ocorrencia_instituicao` com `metodo_segmentacao` + alerta para revisão quando `n_afiliacoes_informado > 1` ou delimitador ambíguo. |
| **DIV-S6** | **Idiomas heterogêneos e ausentes**: `por`/`eng`/`spa` (ISO 639-2), `pt`/`en`/`es`/`fr` (ISO 639-1), `pt-BR`/`en-US`/`es-ES` (BCP 47), compostos `por; eng` (`rdbci`: 294 regs), e nulos (`emq`: 539/605). | Todas as planilhas | Preserva `idioma_original`; deriva `idioma_iso639_1` sem imputar nulos. |
| **DIV-S7** | **Padrões de IDs editoriais heterogêneos**: `SIGLA-N`, siglas divergentes do arquivo (`LOG-`, `TINF-`), IDs compostos (`TINF-S9-9`, `EMQ-DN-6141977`) e hashes de 20 chars (`EMQ`). | Todas as planilhas | IDs internos estáveis (`ART-XXXXXX`, `OCO-XXXXXX`, `PAL-XXXXXX`, `FAS-XXXXXX`) desacoplados do `id_editorial_original`. |
| **DIV-S8** | **Ausência codificada por strings sentinela vs `NULL` e tipos numéricos inconsistentes**: `'ausente nas fontes estruturadas'`, `'ausente nas fontes'`, `'2023.0'` em `Ano` (`CIINF_ChatGPT`), `n_afiliacoes` nulo em `EMQ`. | `eb`, `bjis`, `ies`, `ii`, `mi`, `racb`, `rbbd`, `transinfo`, `emq`, `ciinf` | Lista configurável `absence_sentinels` distingue dado ausente de valor preenchido (Princípio 8). |
| **DIV-S9** | **Palavras-chave compostas em uma única célula** (separadas por `.` ou `;`). | `ies`, `rbbd`, `emq`, entre outros | Preserva `termo_original` integralmente; marca `flag_termo_composto = 1` para tratamento controlado no Sprint de normalização/OpenRefine. |
| **DIV-S10** | **Redundância XLSX solto + pacote ZIP na mesma pasta**: cada ZIP repete o XLSX auditado, os 4 CSVs, o `entrada/*.xlsx` pré-auditoria e os CSVs de controle. | `Auditoria dos 15 periódicos` | Scanner Bronze inventaria tudo com SHA-256, classifica papéis (`planilha_principal`, `pacote_zip`, `entrada_pre_auditoria`, `controle_auditoria`...), marca duplicatas exatas por hash e impede dupla carga na camada Silver. |
