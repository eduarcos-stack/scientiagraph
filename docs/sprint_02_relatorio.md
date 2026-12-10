# Relatório de Encerramento — Sprint 2 (Curadoria Reversível, Reconciliação Determinística e OpenRefine)

**Data:** 2026-12-09  
**Run ID (corpus real):** `RUN-20261210T020631Z-0111ff8a` (30 s sobre 15 periódicos auditados)  
**Escopo cumprido:** Registro formal das decisões do pesquisador (`DIV-M3`, `DIV-M4`), geração do pacote de validação humana das anomalias do Sprint 1, motor de curadoria reversível (`decisao_curadoria`), desambiguação determinística multi-evidência de autores, normalização determinística de instituições e palavras-chave e ponte bidirecional com o OpenRefine.

---

## 1. Decisões do Pesquisador Registradas Formalmente

Gravadas em `divergencia_metodologica` (`data/scientiagraph.db`) e espelhadas em `docs/01_auditoria_e_divergencias.md`:
1. **`DIV-M4` (`decidida_pesquisador`):** Aguardar auditoria prévia de *Em Questão* e *Perspectivas em Ciência da Informação* antes da incorporação ao corpus canônico. O banco de teste diagnóstico temporário de *Em Questão* foi removido para manter `data/scientiagraph.db` estritamente alinhado aos 15 periódicos auditados.
2. **`DIV-M3` (`decidida_pesquisador`):** Submeter *Ciência da Informação* a nova auditoria antes de congelar a versão canônica.
3. **Anomalias do Sprint 1:** Submetidas integralmente à validação humana (zero alteração automática) via `data/revisao_humana/pacote_validacao_humana_sprint1.xlsx` e seus 3 CSVs correspondentes.

---

## 2. Procedimentos e Módulos Implementados

- **`src/scientiagraph/silver/curation.py`:**
  - `record_methodological_decision`, `record_curation_decision`, `apply_candidate_decision`, `revert_curation_decision` (reversão completa com restauração de `estado_anterior_json` e evento compensatório encadeado — Princípio 9).
  - `export_sprint1_human_review_package`: gera `pacote_validacao_humana_sprint1.xlsx` (4 abas: `Instrucoes`, `ORCID_Duplicado`, `Duplicatas_Artigos`, `Secoes_Fronteiricas`) + 3 CSVs UTF-8-SIG.
- **`src/scientiagraph/silver/author_disambiguator.py`:**
  - Normaliza nomes invertidos (`"Sobrenome , Nome"`) apenas em `nome_normalizado`, mantendo `nome_original` intacto.
  - Quarentena automaticamente ORCIDs com colisão `VAL-008`.
  - Vincula deterministicamente apenas ocorrências com ORCID válido não quarentenado e compatibilidade nominal (`desambiguacao_metodo = 'orcid'`). Casos de mesmo ORCID com grafia incompatível são separados e enviados à revisão (`orcid_igual_nome_divergente`).
  - **Nunca funde autores apenas por coincidência nominal:** ocorrências sem ORCID confirmado permanecem com `aut_id` provisório individual e geram candidatos multi-evidência (`nome + coautores + afiliação + cronologia`) em `candidato_reconciliacao`, com bloqueio rígido contra fusão quando os ORCIDs válidos são distintos.
- **`src/scientiagraph/silver/normalizers.py`:**
  - Instituições: vincula `periodico.ins_editora_id` às editoras, extrai siglas ignorando UFs, sinaliza `eh_vinculo_discente = 1` sem descartar registros e gera candidatos de reconciliação institucional (sigla compartilhada + RapidFuzz).
  - Palavras-chave: limpa pontuação apenas nas extremidades em `termo_normalizado`, preserva integralmente `termo_original` e os `1.966` termos compostos sem split destrutivo, popula `termo_autoridade` e gera candidatos `equivalencia_termo` (grafia/hífen/plural).
- **`src/scientiagraph/silver/openrefine_bridge.py`:**
  - Exporta CSVs UTF-8-SIG com IDs internos estáveis (`openrefine_autores.csv`, `openrefine_instituicoes.csv`, `openrefine_palavras_chave.csv`).
  - Importa histórico JSON de operações (`historico_openrefine`, idempotente por SHA-256) e reconciliações institucionais curadas (incluindo ROR) gravando cada mudança em `decisao_curadoria(origem='openrefine')`.

---

## 3. Resultados Reais no Corpus (15 Periódicos Auditados)

| Dimensão | Indicador | Resultado real |
|---|---|---:|
| **Autores** (`14.742` ocorrências) | ORCIDs quarentenados (`VAL-008`) | 2 |
| | Autores confirmados por ORCID válido | 4.541 |
| | Ocorrências sem ORCID (provisórios, sem fusão cega) | 5.977 |
| | Candidatos `orcid_igual_nome_divergente` (revisão) | 37 |
| | Candidatos multi-evidência (nome + coautor/afiliação) | 2.608 |
| | Candidatos apenas nominais (alerta: não fundir sem Lattes/ORCID) | 650 |
| | Pares bloqueados por ORCIDs válidos distintos | 5.148 |
| **Instituições** (`14.071` segmentos) | Vínculos discentes sinalizados (`eh_vinculo_discente=1`) | 154 |
| | Formas institucionais provisórias distintas | 4.203 |
| | Candidatos de reconciliação institucional | 1.128 |
| **Palavras-chave** (`44.606` unidades) | Termos compostos preservados sem split | 1.966 |
| | Termos de autoridade distintos | 17.851 |
| | Candidatos de equivalência terminológica | 463 |
| **Pacote Validação Humana** | Conflitos ORCID (`ORCID_Duplicado`) | 4 linhas (2 artigos) |
| | Pares candidatos a duplicata (`Duplicatas_Artigos`) | 13 pares |
| | Grupos de seções fronteiriças (`Secoes_Fronteiricas`) | 12 grupos (122 artigos) |

---

## 4. Testes Realizados

- **Suíte `pytest`:** `14/14` testes aprovados em 5,05 s (incluindo `tests/test_sprint2_curation_and_reconciliation.py`: tratamento de nomes invertidos, proibição de fusão apenas nominal, bloqueio por ORCIDs distintos, curadoria e reversão completa `revert_curation_decision`, normalização de instituições/discentes/palavras-chave e round-trip OpenRefine).

---

## 5. Limitações e Próximas Decisões do Pesquisador

1. **Revisão humana do pacote Sprint 1:** preencher `data/revisao_humana/pacote_validacao_humana_sprint1.xlsx` (especialmente os 2 erros `VAL-008`, os 13 pares candidatos a duplicata e os 12 grupos de seções fronteiriças) e inspecionar os 37 casos de `orcid_igual_nome_divergente`.
2. **Curadoria no OpenRefine:** os 3 CSVs em `data/openrefine/` estão prontos para abertura no OpenRefine; após curadoria, exportar tanto o CSV reconciliado quanto o JSON de histórico de operações para importação rastreável.
3. **Decisões pendentes para o Sprint 3 (Camada Gold — Redes e Jaccard):** confirmar regra de vínculo discente (conta ou não como instituição na rede), peso de afiliação múltipla (`1` vs `1/k`) e se o Sprint 3 pode ser desenvolvido e testado desde já sobre os 15 periódicos atuais (sendo reexecutado de forma idempotente assim que *Em Questão*, *PCI* e a nova auditoria de *Ciência da Informação* forem entregues).
