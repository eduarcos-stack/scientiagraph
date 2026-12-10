# Relatório de Encerramento — Sprint 1 (Fundação: Ingestão Bronze e Validação Determinística Silver)

**Data:** 2026-12-09  
**Escopo cumprido:** Fase 0 (itens 1–7 da Estratégia de Implementação) + Sprint 1 (Ingestão Bronze imutável, Relatório de Compatibilidade, Carga Silver idempotente, Validação Determinística e Deduplicação Bibliográfica Conservadora).  
**Fora do escopo deste sprint (por diretriz §13):** Camada semântica (Ollama), desambiguação de autores/instituições (OpenRefine), camada Gold (redes/Jaccard/Gephi) e interface Streamlit.

---

## 1. Procedimentos Implementados

1. **Configuração declarativa em YAML (`config/`):**
   - Registro dos 20 periódicos do funil BRAPCI (`journals_registry.yaml`), marcando os 17 do corpus ampliado, os 6 do critério estrito do enunciado e a tolerância C5.
   - Mapeamento configurável de abas e colunas por aliases (`column_mappings.yaml`), cobrindo `AtoZ`, padrão das 14 auditadas, `Em Questão`, `PCI`, `CIINF_Claude` e CSVs.
   - Três perfis de periodização configuráveis (`periodizations.yaml`): `bienal_2016_2025` (padrão §9–10), `qualis_2015_2025` (Bloco I/II) e `piloto_2015_2025`.
   - Regras determinísticas de validação, sentinelas de ausência, taxonomia de seções e mapeamento de idiomas (`validation_rules.yaml`).
2. **Modelo Relacional Físico SQLite (`src/scientiagraph/db/schema.sql`):**
   - 28 tabelas cobrindo Governança, Camada Bronze, Camada Silver (9 entidades do Bloco II + `registro_editorial_original` + `ocorrencia_instituicao` + `termo_autoridade`), Validação/Curadoria Reversível/OpenRefine/Cache Semântico e Camada Gold, com `PRAGMA foreign_keys = ON` e modo WAL.
3. **Camada Bronze (`src/scientiagraph/bronze/`):**
   - Varredura somente-leitura de arquivos `.xlsx`, `.csv`, `.json` e pacotes `.zip` (incluindo membros internos), com cálculo de SHA-256, inferência de periódico, classificação de papel e deduplicação automática de cópias idênticas por hash.
   - Relatório de compatibilidade de esquemas por aba/tabela, apontando aliases resolvidos, colunas extras preservadas, campos obrigatórios ausentes e periódicos faltantes frente ao corpus de 17 títulos.
   - Persistência lossless de todas as linhas em `bronze_registro_bruto` (`payload_json` + `row_sha256`).
4. **Camada Silver (`src/scientiagraph/silver/`):**
   - Parser determinístico preservando valores originais (`_original`) separados de derivados (`orcid_normalizado`, `doi_normalizado`, `idioma_iso639_1`, `titulo_normalizado`, `nome_normalizado`).
   - Carga idempotente e incremental com IDs internos estáveis (`ART-`, `RED-`, `OCO-`, `OAF-`, `PAL-`, `FAS-`), preservando 100% dos registros originais em `registro_editorial_original`.
   - Validador determinístico com 14 regras (`VAL-001` a `VAL-014`), incluindo checksum **ORCID ISO 7064 (MOD 11-2)**, duplicidade de ORCID intra-artigo, sintaxe DOI, recorte temporal 2015–2025, integridade de contagem/ordem de autores, elegibilidade editorial, palavras-chave compostas, multi-afiliações ambíguas e cobertura por periódico (com marca de viés institucional `< 50%`).
   - Deduplicador bibliográfico conservador (`doi_exato`, `oai_exato`, `titulo_exato_interperiodico`, `titulo_similar_mesmo_periodico`), que encaminha candidatos para `candidato_reconciliacao` sem excluir ou fundir nenhum registro.

---

## 2. Arquivos Produzidos

- **Configuração:** `config/journals_registry.yaml`, `config/column_mappings.yaml`, `config/periodizations.yaml`, `config/validation_rules.yaml`
- **Documentação Técnica:** `docs/01_auditoria_e_divergencias.md`, `docs/02_plano_tecnico_e_sprints.md`, `docs/03_modelo_relacional_fisico.sql`, `docs/04_contratos_modulos.md`, `docs/05_estrategia_testes_e_aceite.md`, `docs/sprint_01_relatorio.md`, `README.md`
- **Código-fonte:** `src/scientiagraph/{config.py,contracts.py,cli.py}`, `src/scientiagraph/db/{schema.sql,connection.py}`, `src/scientiagraph/bronze/{scanner.py,compatibility.py,ingestor.py}`, `src/scientiagraph/silver/{parser.py,loader.py,validators.py,deduplicator.py}`
- **Testes:** `tests/{conftest.py,test_db_schema.py,test_bronze_scanner.py,test_compatibility.py,test_validators.py,test_deduplicator.py,test_pipeline_idempotency.py}`
- **Saídas reais locais (gitignored em `data/`):** `data/scientiagraph.db`, `data/reports/{compatibilidade_relatorio.json,validacao_relatorio.json,sprint1_resumo.json}`, `data/scientiagraph_emq_check.db`, `data/reports_emq/`

---

## 3. Testes Realizados e Validação sobre o Corpus Real

### 3.1 Suíte Automatizada (`pytest`)
- **11/11 testes aprovados** em 2,82 s (esquema/FK/autolaços, scanner/ZIP/SHA-256/inferência de nomes com underscore, compatibilidade de aliases/extras/faltantes, ORCID ISO 7064, todas as anomalias determinísticas, deduplicação conservadora e idempotência/incrementalidade).

### 3.2 Execução Real 1 — Pasta `PBL3 — Auditoria dos 15 periódicos — 2015 a 2025`
- **Run ID:** `RUN-20261210T015253Z-cd1d83c7` (56 s)
- **Bronze:** `1.282` arquivos inventariados com SHA-256 (`107` duplicatas de conteúdo detectadas e ignoradas na carga Silver); `212` esquemas inspecionados (`137` arquivos compatíveis, `0` incompatíveis); `66.265` linhas brutas preservadas em JSON.
- **Silver:** `15` periódicos, `403` fascículos, **`6.152` artigos**, **`14.742` ocorrências de autoria**, `14.071` registros de afiliação, **`44.606` palavras-chave**, **`0` órfãos** (batimento exato com `PBL3_consolidado_2015-2025.csv`).
- **Validação Determinística (`2.801` achados):**
  - **2 erros reais (`VAL-008` — ORCID duplicado no mesmo artigo):**
    1. `TINF-5961` (*Transinformação*): `0000-0003-2257-1907` repetido em *Paula CABEZAS Del FIERRO* e *Valeria GONZÁLEZ HERRERA*.
    2. `P2P-6844` (*P2P & Inovação*): `0009-0004-1292-155X` repetido em *Teske , Kamyla Taysa* e *Sinhorin , Zimara Mariana*.
  - **122 alertas de seções fronteiriças para revisão humana (`VAL-011`)**: `rbbd` (32), `eb` (29), `atoz` (17), `liinc` (17), `bjis` (15), `ciinf` (12).
  - **1.966 alertas de palavras-chave compostas (`VAL-012`)** preservadas sem split destrutivo.
  - **65 alertas de múltiplas afiliações / delimitador pipe (`VAL-013`)** encaminhadas para a Etapa 7.
  - **5 alertas de cobertura (`VAL-014`)**: `bjis` (URL da edição 0,0%; kw-pt 86,45%), `ies` (kw-pt 65,32%), `p2p` (kw-pt 74,49%), `transinfo` (kw-pt 82,79%).
  - **641 informativos (`VAL-004`)**: data eletrônica em ano distinto do ano editorial do fascículo.
  - **0 erros** em ORCID ISO 7064 (`VAL-007`), sintaxe DOI (`VAL-009`), ano fora de 2015–2025 (`VAL-002`), contagem de autores (`VAL-005`) e continuidade da ordem (`VAL-006`).
- **Deduplicação Bibliográfica Conservadora (`13` pares candidatos registrados):**
  - **2 colisões exatas de DOI em *Transinformação*:** `TINF-10221` vs `TINF-10234` (2023) e `TINF-5994` vs `TINF-5999` (2017).
  - **10 pares de títulos idênticos/quase idênticos em *Logeion*** (ex.: `LOG-6190` / `LOG-6370` / `LOG-6467`, além de 6 pares entre 2022 e 2023).
  - **1 par quase idêntico em *Liinc em Revista*:** `LIINC-3601` (2015) vs `LIINC-3713` (2016).

### 3.3 Execução Real 2 — Validação da Planilha `Em Questão` (`PBL3_Em_Questao_2015-2025.xlsx`)
- **Run ID:** `RUN-20261210T015522Z-aae120e8`
- **Silver:** `605` artigos, `1.519` autorias, `416` afiliações (27,39% → **`marca_vies_institucional = true`**), `486` palavras-chave, `320` DOIs (52,89%), `83` ORCIDs (5,46%, `0` inválidos), `0` órfãos.
- **Validação:** `504` alertas (`483` palavras-chave compostas `VAL-012`, `16` seções fronteiriças `VAL-011`, `2` multi-afiliações `VAL-013`, `3` alertas de cobertura `VAL-014`: afiliação 27,39% < 50%, kw-pt 55,04% < 90% e idioma ausente 89,1%).

---

## 4. Limitações Identificadas

1. **Corpus incompleto na pasta de auditoria:** `Em Questão` (`emq`) e `Perspectivas em Ciência da Informação` (`pci`) residem em outra pasta (`PBL - Redes`) e ainda não passaram pela mesma auditoria de 30/11/2026.
2. **Qualidade heterogênea na fonte primária:** `Em Questão` (coleta via Dialnet + SciELO sem OAI UFRGS) possui 27,4% de afiliação, 5,5% de ORCID e 89,1% sem idioma; `bjis` tem 0% de URL de edição preenchida; `racb` tem 0% de DOI.
3. **Nomes invertidos residuais:** Em `P2P-6844` (e potencialmente outros registros de `p2p`), `Nome publicado` aparece no formato `"Sobrenome , Nome"` (com espaço antes da vírgula), o que exigirá tratamento específico no Sprint 2 (desambiguação de autores).
4. **Suporte a CSV/JSON na Silver:** O scanner e o relatório de compatibilidade já inspecionam XLSX, CSV, JSON e ZIP; o parser da camada Silver no Sprint 1 priorizou as planilhas XLSX principais (formato oficial de todos os 17 periódicos). Um parser tabular direto para CSVs standalone será adicionado se houver fontes exclusivamente CSV.

---

## 5. Decisões que Dependem do Pesquisador (Antes dos Sprints 2 e 3)

1. **Versão canônica de `Ciência da Informação` (`DIV-M3`):** confirmar uso de `PBL3_ciinf_2015-2025_parcial.xlsx` (310 artigos) vs `Ciencia da Informacao_Claude.xlsx` (299) vs `Ciencia da Informacao_ChatGPT.xlsx` (360).
2. **Consolidação dos 17 periódicos (`DIV-M4`):** autorizar a incorporação das planilhas atuais de `Em Questão` (605 art.) e `PCI` (450 art.) ao banco unificado ou aguardar nova rodada de auditoria para ambos.
3. **Adjudicação dos 2 erros `VAL-008` e dos 13 pares candidatos a duplicata:** confirmar a qual autor pertence o ORCID em `TINF-5961` e `P2P-6844`, e decidir se os 10 pares de `Logeion`, 2 de `Transinformação` e 1 de `Liinc` são duplicatas editoriais ou versões distintas.
4. **Seções fronteiriças (`VAL-011` — 122 artigos nos 15 auditados + 16 em `Em Questão`):** definir quais entram no recorte analítico (ex.: `Estudos de Caso`, `Short Papers`, `Comunicação Oral`, `Melhores Trabalhos`, `Trabalhos Selecionados`).
5. **Parâmetros analíticos em aberto (`DIV-M1`, `DIV-M2`, `DIV-M8`):** confirmar se o padrão de exportação principal será o perfil `bienal_2016_2025` (5 biênios, 4 redes `P1→P5`) mantendo `qualis_2015_2025` como secundário, e definir regras para peso de coautoria, afiliação múltipla (1 vs 1/k) e vínculo discente.
