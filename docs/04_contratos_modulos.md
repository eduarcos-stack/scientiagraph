# Contratos de Entrada e Saída por Módulo

Todos os contratos são tipados e validados em tempo de execução via **Pydantic v2** (`src/scientiagraph/contracts.py`).

---

## 1. Módulo `bronze.scanner` (`scan_folder`)
- **Entrada:** `ScanRequest(source_folder: Path, inspect_zips: bool = True, include_extensions: tuple[str, ...] = (".xlsx", ".csv", ".json", ".zip"))`
- **Saída:** `ScanResult`
  - `source_folder: str`
  - `files: list[DiscoveredFile]` — cada item contém `arquivo_id`, `caminho_relativo`, `caminho_absoluto`, `nome_arquivo`, `extensao`, `tamanho_bytes`, `sha256`, `parent_zip_arquivo_id`, `caminho_no_zip`, `papel_detectado`, `periodico_inferido`, `eh_duplicata_conteudo`, `canonical_arquivo_id`.
  - `summary_by_role: dict[str, int]`
  - `duplicate_count: int`
  - `warnings: list[str]`
- **Garantias:** Somente leitura sobre a pasta de entrada; nunca modifica arquivos originais; determinístico (ordenação canônica por caminho).

## 2. Módulo `bronze.compatibility` (`inspect_compatibility`)
- **Entrada:** `files: list[DiscoveredFile]`, `mappings: ColumnMappingsConfig`
- **Saída:** `CompatibilityReport`
  - `generated_at: str`
  - `total_files_inspected: int`
  - `compatible_files: int`
  - `incompatible_files: int`
  - `sheets: list[SheetCompatibility]` — cada item informa `arquivo_id`, `nome_arquivo`, `aba_ou_tabela`, `papel_aba`, `n_linhas`, `n_colunas`, `colunas`, `mapeamento_resolvido`, `colunas_nao_mapeadas`, `colunas_obrigatorias_faltantes`, `status_compatibilidade`, `observacoes`.
  - `journal_coverage_detected: list[str]`
  - `missing_corpus_17_journals: list[str]`
  - `warnings: list[str]`

## 3. Módulo `bronze.ingestor` (`ingest_bronze`)
- **Entrada:** `conn: sqlite3.Connection`, `run_id: str`, `scan_result: ScanResult`, `compat_report: CompatibilityReport`, `ingest_raw_rows: bool = True`
- **Saída:** `BronzeIngestSummary`
  - `run_id: str`
  - `files_registered: int`
  - `files_skipped_duplicate: int`
  - `schemas_registered: int`
  - `raw_rows_inserted: int`
  - `raw_rows_already_present: int`
- **Garantias:** Idempotente por `(caminho_absoluto, caminho_no_zip)` e `(arquivo_id, aba_ou_tabela, numero_linha)`.

## 4. Módulo `silver.parser` (`parse_principal_workbook`)
- **Entrada:** `file: DiscoveredFile`, `mappings: ColumnMappingsConfig`, `rules: ValidationRulesConfig`
- **Saída:** `ParsedJournalDataset`
  - `per_sigla: str`
  - `arquivo_id: str`
  - `artigos: list[ParsedArticle]` (com `numero_linha`, campos originais + derivados determinísticos + `extras`)
  - `autorias: list[ParsedAuthorship]`
  - `palavras_chave: list[ParsedKeyword]`
  - `edicoes: list[ParsedIssue]`
  - `parse_warnings: list[str]`

## 5. Módulo `silver.loader` (`load_to_silver`)
- **Entrada:** `conn: sqlite3.Connection`, `run_id: str`, `datasets: list[ParsedJournalDataset]`
- **Saída:** `SilverLoadSummary`
  - `journals_loaded: int`
  - `issues_upserted: int`
  - `editorial_records_upserted: int`
  - `articles_upserted: int`
  - `authorships_upserted: int`
  - `affiliations_upserted: int`
  - `keywords_upserted: int`
- **Garantias:** IDs internos estáveis (`ART-...`, `OCO-...`, `FAS-...`, `PAL-...`) preservados em reprocessamento; `registro_editorial_original` nunca perde informação original.

## 6. Módulo `silver.validators` (`run_deterministic_validation`)
- **Entrada:** `conn: sqlite3.Connection`, `run_id: str`, `rules: ValidationRulesConfig`
- **Saída:** `ValidationReport`
  - `run_id: str`
  - `total_findings: int`
  - `by_severity: dict[str, int]` (`erro`, `alerta`, `info`)
  - `by_rule: dict[str, int]`
  - `journal_metrics: list[JournalQualityMetrics]` (artigos, autorias, kw, % DOI, % kw-pt, % URL edição, % afiliação, % ORCID, marca de viés institucional `< 50%`, anos fora do recorte, seções para revisão)
  - `findings_sample: list[ValidationFinding]`

## 7. Módulo `silver.deduplicator` (`detect_bibliographic_duplicates`)
- **Entrada:** `conn: sqlite3.Connection`, `run_id: str`, `rules: ValidationRulesConfig`
- **Saída:** `DeduplicationReport`
  - `run_id: str`
  - `exact_doi_candidates: int`
  - `exact_oai_candidates: int`
  - `similar_title_candidates: int`
  - `total_candidates_registered: int`
- **Garantias:** Nunca remove ou funde automaticamente artigos; apenas insere candidatos em `candidato_reconciliacao` e sinaliza `artigo.em_revisao_duplicata = 1`.

## 8. Contratos Reservados para Sprints Futuros (Interface Estável)
- `silver.disambiguator` (Sprint 2): recebe ocorrências Silver → gera clusters/candidatos (`candidato_reconciliacao`) com evidências combinadas (ORCID + nome + coautores + instituição + cronologia); proibido fundir só por nome.
- `silver.openrefine_bridge` (Sprint 2): exporta CSVs padronizados com IDs internos e importa decisões + JSON de histórico (`historico_openrefine`).
- `gold.networks` (Sprint 3): recebe `esquema_id` + corpus Silver curado → grava `gold_presenca`, `gold_movimentacao`, `gold_jaccard`, `gold_layout_no` e exporta GEXF/GraphML/CSV.
- `semantic.ollama_client` (Sprint 4): recebe tarefa delimitada + payload JSON + `prompt_versao` → consulta `cache_semantico_llm` → verifica RAM livre (sem swap) → chama Ollama (`temperature=0`) → valida schema Pydantic → retorna sugestão estruturada sem tocar tabelas canônicas.
