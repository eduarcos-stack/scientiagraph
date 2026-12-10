# Relatório de Auditoria Determinística Prévia — *Em Questão*, *PCI* e Comparativo das 3 Versões de *Ciência da Informação*

- **Data:** 2026-12-10
- **Escopo:** Auditoria isolada em bancos SQLite independentes (`data/auditoria_previa/dbs/*.db`), **sem qualquer alteração** no banco principal (`data/scientiagraph.db`) nem nas planilhas originais do Google Drive.
- **Motor utilizado:** Pipeline determinístico oficial do ScientiaGraph (`run_sprint1_pipeline`: compatibilidade de esquema, carga Silver, validadores `VAL-001`..`VAL-014` e deduplicação bibliográfica).
- **Artefatos de apoio gerados:**
  - JSON completo: `data/auditoria_previa/relatorio_auditoria_previa.json`
  - Planilha comparativa 3-way de `ciinf`: `data/auditoria_previa/comparativo_ciinf_3_versoes.xlsx`
  - Pacote de revisão humana de `Em Questão`: `data/auditoria_previa/revisao_emq/pacote_validacao_humana_sprint1.xlsx`
  - Pacote de revisão humana de `PCI`: `data/auditoria_previa/revisao_pci/pacote_validacao_humana_sprint1.xlsx`

---

## 1. Resumo Executivo e Veredictos

| Periódico / Versão | Arquivo (SHA-256 curto) | Compatibilidade | Artigos | Autorias | DOI (%) | Afiliação (%) | ORCID (%) | Erros Críticos | Duplicatas | Seções Fronteiriças (`VAL-011`) | Veredicto Técnico |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **PCI** (`pci`) | `PBL3_Perspectivas_em_CI_2015-2025.xlsx` (`74383e32…`) | 100% compatível | **450** | 1.059 | 90,22% | **98,21%** | **45,23%** | **0** | **0** | **0** | **Apto para incorporação imediata** |
| **Em Questão** (`emq`) | `PBL3_Em_Questao_2015-2025.xlsx` (`61117676…`) | 100% compatível | **605** | 1.519 | 52,89% | **27,39%** *(viés `<50%`)* | **5,46%** | **0** | **0** | **16** (2 eventos) | **Apto com ressalvas documentadas** |
| **CIINF — Parcial** *(no DB)* | `PBL3_ciinf_2015-2025_parcial.xlsx` (`e92f9e9f…`) | 100% compatível | **310** | 816 | **99,03%** | **100,00%** | **27,82%** | **0** | **0** | **12** | **Versão recomendada (mais íntegra)** |
| **CIINF — Claude** | `Ciencia da Informacao_Claude.xlsx` (`5dadefec…`) | 100% compatível | 299 | 784 | 73,24% | 99,87% | 25,51% | 0 | 0 | 2 | Perde **77 DOIs** nos 299 artigos comuns |
| **CIINF — ChatGPT** | `Ciencia da Informacao_ChatGPT.xlsx` (`a068e7fb…`) | 100% compatível | 360 | 943 | 99,72% | 98,73% | 38,18% | 0 | **1** | 14 | **Não recomendada**: mantém **50 traduções paralelas** (`25 en` + `25 es`) como artigos separados |

---

## 2. Auditoria Detalhada — *Perspectivas em Ciência da Informação* (`pci`)

- **Arquivo:** `PBL3_Perspectivas_em_CI_2015-2025.xlsx` (`308.574 bytes`, SHA-256: `74383e32ea12c9055d3bd54603ceb73add8dd702218fb023b972716c0b777d87`).
- **Compatibilidade estrutural:** todas as 4 abas analíticas (`Artigos` 450×23, `Autorias` 1.059×11, `Edições` 39×3, `Palavras-chave` 2.285×6) classificadas como `compativel`, com `0` colunas obrigatórias faltantes e `0` não mapeadas. *(Na tabela `palavra_chave`, 2 ocorrências exatas duplicadas dentro do mesmo artigo foram deduplicadas pela chave natural → `2.283` unidades únicas).*
- **Série anual (2015–2025 completa, 11 anos contínuos):**
  `2015: 50 | 2016: 44 | 2017: 57 | 2018: 41 | 2019: 57 | 2020: 56 | 2021: 31 | 2022: 37 | 2023: 25 | 2024: 24 | 2025: 28`
- **Seções:** `Artigos` (435), `Seção 1/2/3 — Competência em Informação` (7 + 4 + 3 = 14), `Revisões de Literatura` (1). Todas elegíveis (`0` seções fronteiriças).
- **Qualidade de metadados:**
  - DOI: **90,22%** (`406/450`)
  - Palavras-chave: **95,33%** (`429/450`)
  - Afiliação: **98,21%** (`1.040/1.059`; apenas 19 ausentes — contradiz o alerta preliminar `<50%` do Bloco I, confirmando `DIV-M6`)
  - ORCID: **45,23%** (`479/1.059`, **100% válidos ISO 7064**, `0` conflitos `VAL-008`)
  - Idioma: **100% `pt`** (`450/450`)
- **Achados determinísticos (`VAL-001`..`VAL-014`):**
  - **0 erros críticos**, **0 duplicatas bibliográficas**, **0 conflitos de ORCID**, **0 seções fronteiriças**.
  - `VAL-012` (alerta): **146** palavras-chave compostas preservadas intactas para tratamento na Etapa 7 / OpenRefine.
  - `VAL-004` (info): **11** artigos com data eletrônica em `2021-03-16` pertencentes a fascículo editorial de `2020` (regra determinística aplicada: prevalece o ano do fascículo).
- **Parecer:** qualidade equivalente ou superior à média dos 15 periódicos já auditados; **pronto para incorporação imediata**.

---

## 3. Auditoria Detalhada — *Em Questão* (`emq`)

- **Arquivo:** `PBL3_Em_Questao_2015-2025.xlsx` (`311.112 bytes`, SHA-256: `611176761e8fd7369e10ba006196a23bf1a7a3c5ea478c749645eb5f445a32d3`).
- **Compatibilidade estrutural:** todas as 4 abas analíticas (`Artigos` 605×23, `Autorias` 1.519×11, `Edições` 37×3 → 34 fascículos distintos, `Palavras-chave` 486×6) classificadas como `compativel`, com `0` colunas obrigatórias faltantes e `0` não mapeadas.
- **Série anual (2015–2025 completa, 11 anos contínuos):**
  `2015: 40 | 2016: 31 | 2017: 46 | 2018: 49 | 2019: 57 | 2020: 57 | 2021: 70 | 2022: 64 | 2023: 68 | 2024: 66 | 2025: 57`
- **Seções:** `Artigo` (408), `Artigos` (157), `Article` (18), `Dossiê Patrimônio e Culturas Tradicionais` (4), `Patrimonio cultural...` (2) — elegíveis — mais **2 seções fronteiriças (`VAL-011`, 16 artigos)**:
  - `Encontro Brasileiro de Bibliometria e Cientometria` (**10 artigos**)
  - `Fórum Internacional A Arte da Bibliografia` (**6 artigos**)
- **Qualidade de metadados (limitações inerentes à coleta via Dialnet 2015–2022 + SciELO 2023–2025 devido à indisponibilidade do OAI UFRGS):**
  - DOI: **52,89%** (`320/605`)
  - Palavras-chave: **55,87%** (`338/605`), sendo **483 de 486 linhas (`99,4%`)** termos compostos concatenados numa mesma célula (`VAL-012`)
  - Afiliação: **27,39%** (`416/1.519`; **1.103 ausentes** → dispara automaticamente a **marca de viés institucional `< 50%`** em `VAL-014`)
  - ORCID: **5,46%** (`83/1.519`, **100% válidos ISO 7064**, `0` conflitos `VAL-008`)
  - Idioma: **89,09% ausente** (`539/605`, tratado como ausência explícita sem imputação; `60 pt`, `6 en`)
- **Achados determinísticos (`VAL-001`..`VAL-014`):**
  - **0 erros críticos**, **0 duplicatas bibliográficas**, **0 conflitos de ORCID**.
  - `VAL-011` (alerta): **16** artigos em 2 seções de eventos/fórum (exportados em `data/auditoria_previa/revisao_emq/pacote_validacao_humana_sprint1.xlsx`).
  - `VAL-012` (alerta): **483** unidades compostas de palavras-chave (exigem segmentação controlada na Etapa 7 / OpenRefine antes da análise temática, mas não afetam a rede de autores).
  - `VAL-013` (alerta): **2** afiliações múltiplas ambíguas para revisão na Etapa 7.
  - `VAL-014` (alerta): **3** alertas de cobertura (`kw_pt` 55,04% < 90%; afiliação 27,39% < 50% — viés institucional; idioma ausente 89,09%).
- **Parecer:** estruturalmente íntegro (**0 erros críticos e 0 duplicatas**) e indispensável para completar os **17 periódicos** e o **subconjunto estrito de 6 títulos Qualis** (`I&I`, `EB`, `PCI`, `Em Questão`, `Transinformação`, `I&S`). Deve ser incorporado **mantendo documentadas** as ressalvas de cobertura (marca de viés institucional automática, dependência da curadoria de autores sem ORCID na Tela 4 para captar plenamente a circulação autoral de `emq`, e decisão humana sobre as 2 seções de eventos).

---

## 4. Comparativo 3-Way — *Ciência da Informação* (`ciinf`): `ChatGPT (360)` vs `Claude (299)` vs `Parcial (310)`

### 4.1 Estrutura exata de aninhamento dos 3 conjuntos (pareamento por ID de artigo OJS)

A auditoria cruzada demonstrou que os três arquivos são **estritamente aninhados**, sem nenhum artigo exclusivo do `Claude` nem exclusivo do `Parcial`:

$$\text{Claude (299)} \subset \text{Parcial (310)} \subset \text{ChatGPT (360)}$$

| Combinação de Presença (ChatGPT / Claude / Parcial) | Qtd. Artigos | Composição Exata |
|---|---:|---|
| **`ChatGPT / Claude / Parcial`** (núcleo comum) | **299** | Presentes nas 3 versões (2015–2025) |
| **`ChatGPT / - / Parcial`** (em Parcial e ChatGPT, fora do Claude) | **11** | **10** artigos de `Comunicação Oral` (2019) + **1** de `ERCIM FIERCI 2024` (2024) — todos em `pt` com DOI válido |
| **`ChatGPT / - / -`** (exclusivos do ChatGPT) | **50** | **100% traduções paralelas estrangeiras (`25 en` + `25 es`)** em 2023 (26), 2024 (5) e 2025 (19) |
| Demais combinações (`-/Claude/-`, `-/-/Parcial`, `-/Claude/Parcial`, `ChatGPT/Claude/-`) | **0** | Nenhuma divergência oculta |

### 4.2 Quadro comparativo de qualidade de metadados

| Indicador | `Parcial (310)` *(no DB atual)* | `Claude (299)` | `ChatGPT (360)` |
|---|---:|---:|---:|
| Artigos | **310** | 299 | 360 *(+50 traduções paralelas)* |
| Autorias | **816** | 784 | 943 *(inflado pelas traduções)* |
| Artigos com DOI | **307 (99,03%)** | **219 (73,24%)** | 359 (99,72%) |
| DOIs nos **299 artigos comuns** | **296 / 299 (99,0%)** | **219 / 299 (73,2%)** *(perdeu 77 DOIs!)* | 296 / 299 (99,0%) |
| Cobertura de afiliação | **100,00%** (`816/816`, 0 ausentes) | 99,87% (`783/784`) | 98,73% (`931/943`, 12 ausentes) |
| Autorias com ORCID válido | **227 (27,82%)** | 200 (25,51%) | 360 (38,18% — inclui triplicatas) |
| Duplicatas bibliográficas | **0** | 0 | **1** (`CIINF-5298` × `CIINF-7077`, título 100% idêntico) |
| Alertas `VAL-013` (afiliação ambígua) | **5** | 5 | 22 |
| Distribuição de idiomas | `294 pt, 8 es, 8 en` | `283 pt, 8 es, 8 en` | `294 pt, 33 es, 33 en` |

### 4.3 Diagnóstico conclusivo para `DIV-M3` (`Ciência da Informação`)
1. **Descartar `ChatGPT (360)` como versão canônica:** os 50 registros adicionais são **25 versões em inglês + 25 em espanhol** de artigos de 2023–2025 já presentes em português (ex.: `OJS:7077` `en` e `OJS:7078` `es` duplicando `CIINF-5298`). Usá-la distorceria artificialmente a contagem de artigos (tamanho dos nós), a produtividade dos autores e o peso das arestas em `P4`/`P5`.
2. **Não substituir `Parcial (310)` por `Claude (299)`:** embora o `Claude` tenha corretamente removido as 50 traduções, ele **perdeu 77 DOIs válidos nos 299 artigos idênticos** (`73,24%` vs `99,03%` no `Parcial`), além de apresentar menos ORCIDs nos registros comuns.
3. **Manter `PBL3_ciinf_2015-2025_parcial.xlsx` (310 artigos — já ingerida)** como versão canônica de `ciinf`. A única decisão editorial pendente — se o pesquisador desejar exatamente os 299 artigos do critério do `Claude` — é **decidir a elegibilidade dos 11 artigos listados na aba `Artigos_Divergentes` de `comparativo_ciinf_3_versoes.xlsx`** (`10 Comunicação Oral` de 2019 + `1 ERCIM FIERCI 2024` de 2024), marcando-os como elegíveis ou inelegíveis de forma reversível sem perder nenhum dos 77 DOIs!

---

## 5. Decisões Prontas para Aprovação do Pesquisador

1. **`DIV-M4` (Incorporação dos 2 periódicos faltantes para fechar os 17 totais):**
   - Aprova incorporar **`Perspectivas em Ciência da Informação` (450 artigos)** e **`Em Questão` (605 artigos)** ao `data/scientiagraph.db` (elevando o corpus para **17/17 periódicos**, **7.207 artigos**, **17.320 autorias**), recalculando Sprints 2, 3, 5, Gephi e figuras 300 DPI?
   - Em `Em Questão`, deseja manter elegíveis ou excluir as 2 seções fronteiriças (`10` artigos do *Encontro Brasileiro de Bibliometria e Cientometria* e `6` do *Fórum Internacional A Arte da Bibliografia*)?
2. **`DIV-M3` (`Ciência da Informação`):**
   - Aprova encerrar `DIV-M3` mantendo **`PBL3_ciinf_2015-2025_parcial.xlsx` (310 artigos)** como versão canônica?
   - Sobre os **11 artigos** que diferenciam `Parcial (310)` de `Claude (299)` (`10 Comunicação Oral` de 2019 + `1 ERCIM FIERCI 2024` de 2024): manter os 310 ou marcar esses 11 como inelegíveis (ficando com 299 + os 77 DOIs preservados)?
