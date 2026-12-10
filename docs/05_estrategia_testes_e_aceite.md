# Estratégia de Testes Automatizados e Critérios de Aceite

## 1. Pirâmide de Testes (`pytest`)

| Suíte | Arquivo | O que valida |
|---|---|---|
| Esquema físico e integridade | `tests/test_db_schema.py` | Criação idempotente de todas as 28 tabelas, ativação de `PRAGMA foreign_keys = ON`, rejeição de autolaço em `gold_movimentacao`, rejeição de severidade/camada inválida, integridade referencial. |
| Scanner Bronze e SHA-256 | `tests/test_bronze_scanner.py` | Varredura de XLSX, CSV, JSON e pacotes ZIP; detecção de duplicata exata por SHA-256 (XLSX solto vs cópia no ZIP); classificação de papéis (`planilha_principal`, `entrada_pre_auditoria`, `controle_auditoria`, `csv_consolidado`, `config_json`); inferência de periódico. |
| Compatibilidade de esquemas | `tests/test_compatibility.py` | Resolução de aliases de colunas (`AtoZ` vs padrão das 14 auditadas vs `CIINF_Claude` com colunas extras vs `EMQ`); detecção de colunas obrigatórias faltantes (`incompativel`) e cobertura dos 17 periódicos. |
| Validação determinística | `tests/test_validators.py` | Checksum **ORCID ISO 7064 (MOD 11-2)** (válido, inválido com X, formato URL vs bare), duplicidade de ORCID no mesmo artigo, sintaxe e normalização de DOI, ano fora de 2015–2025 vs data eletrônica, discrepância `n_autores_informado != count(autorias)`, descontinuidade na ordem de autoria, elegibilidade de seções (inelegível vs revisão humana), sentinelas de ausência (ausência ≠ preenchido), viés institucional `< 50%`. |
| Deduplicação bibliográfica | `tests/test_deduplicator.py` | Detecção por DOI idêntico, OAI idêntico e título com alta similaridade (`RapidFuzz`); preservação integral de ambos os registros originais; criação idempotente em `candidato_reconciliacao` sem exclusão silenciosa. |
| Idempotência e incrementalidade | `tests/test_pipeline_idempotency.py` | Execução completa do pipeline Sprint 1 duas vezes seguidas sobre a mesma pasta: contagens idênticas, 0 duplicações, mesmos `art_id`/`oco_id`/`pal_id` estáveis, adição incremental de novo periódico preservando anteriores. |

## 2. Critérios de Aceite do Sprint 1

1. **Integridade de ingestão:** 100% dos artigos, autorias e palavras-chave das planilhas principais são preservados tanto na camada Bronze (`bronze_registro_bruto`) quanto na camada Silver (`registro_editorial_original`, `artigo`, `ocorrencia_autoria`, `palavra_chave`), sem truncamento nem sobrescrita dos valores originais.
2. **Não-duplicação de pacotes redundantes:** ao apontar para a pasta `Auditoria dos 15 periódicos` (que contém simultaneamente os 15 XLSX soltos e os 15 pacotes ZIP), o sistema inventaria todos os arquivos na Bronze, marca as cópias idênticas por SHA-256 e carrega exatamente os **6.152 artigos**, **14.742 autorias** e **44.606 palavras-chave** na Silver (sem triplicação).
3. **Validação determinística abrangente:** todas as 14 regras determinísticas (`VAL-001` a `VAL-014`) executam e gravam achados rastreáveis em `achado_validacao` com severidade, regra, campo e valor observado.
4. **Deduplicação conservadora:** conflitos bibliográficos geram registros em `candidato_reconciliacao` mantendo intactos os registros originais.
5. **Reprodutibilidade:** todos os testes `pytest` passam sem falhas e o comando CLI reproduz o banco SQLite e o relatório de compatibilidade/qualidade do zero.
