# Relatório de Encerramento — Sprint 4 (Camada Semântica Local — Ollama)

**Data:** 2026-12-09  
**Escopo cumprido:** Implementação completa da camada semântica local delimitada via Ollama, com configuração obrigatória (§8), guardião de memória física sem swap, prompts versionados, schemas JSON estritos (Pydantic), cache persistido por hash SHA-256 (`cache_semantico_llm`), garantia de imutabilidade das tabelas canônicas e modo de avaliação comparativa `q4_K_M` vs `q8_0`.

---

## 1. Procedimentos e Módulos Implementados

- **`config/ollama.yaml` e `scripts/start_ollama_scientiagraph.ps1`:**
  - Modelo principal: `qwen2.5:3b-instruct-q4_K_M`; modelo alternativo de avaliação: `qwen2.5:3b-instruct-q8_0`.
  - Variáveis obrigatórias configuradas: `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_CONTEXT_LENGTH=2048`.
  - Temperatura fixada em `0.0`, contexto em `2048`, saída restrita a `format: "json"`.
- **`src/scientiagraph/semantic/memory_guard.py`:**
  - Leitura direta de RAM física disponível e pressão de pagefile via `GlobalMemoryStatusEx` (Windows) / `/proc/meminfo` (POSIX), sem dependências externas.
  - Interrupção segura (`InsufficientMemoryError`) antes de qualquer chamada não cacheada se a RAM física livre ficar abaixo do piso do modelo (`2.800 MB` para `q4_K_M`; `4.400 MB` para `q8_0`), garantindo operação sem swap.
- **`src/scientiagraph/semantic/prompts.py`:**
  - Prompts curtos e versionados (`v1.0.0`) + schemas Pydantic rigorosos para as 4 tarefas delimitadas:
    1. `reconciliacao_institucional` (`sem_inst_v1.0.0`)
    2. `equivalencia_terminologica` (`sem_term_v1.0.0`)
    3. `classificacao_tematica` (`sem_tema_v1.0.0`)
    4. `organizacao_evidencias_revisao` (`sem_evid_v1.0.0`)
  - Todos os schemas impõem `requer_revisao_humana: Literal[True] = True`.
- **`src/scientiagraph/semantic/ollama_client.py`:**
  - Cache determinístico por SHA-256 `(tarefa, prompt_versao, modelo, temperatura, input_json)` em `cache_semantico_llm`.
  - Validação estrita da resposta JSON via Pydantic; respostas inválidas são rejeitadas e registradas com `valido_schema = 0` sem promoção.
- **`src/scientiagraph/semantic/assistant.py`:**
  - `assist_pending_candidates`: enriquece apenas `candidato_reconciliacao.sugestao_ia_json` — **zero escrita em tabelas canônicas** (`artigo`, `autor`, `instituicao`, `ocorrencia_autoria`, `ocorrencia_instituicao`, `palavra_chave`).
  - `evaluate_models_q4_vs_q8`: avalia concordância, validade de schema e latência média entre `qwen2.5:3b-instruct-q4_K_M` e `qwen2.5:3b-instruct-q8_0` sobre a mesma amostra.
- **Subcomandos CLI (`src/scientiagraph/cli.py`):** `semantic-check`, `semantic-assist`, `semantic-eval`.

---

## 2. Testes Realizados e Diagnóstico Real da Estação de Trabalho

### 2.1 Suíte Automatizada (`pytest`)
- **18/18 testes aprovados** (5,78 s), incluindo `tests/test_sprint4_semantic_ollama.py`:
  - Conformidade das 5 variáveis obrigatórias do Ollama, modelos `q4_K_M` / `q8_0`, temperatura `0.0` e `num_ctx=2048`.
  - Interrupção segura (`InsufficientMemoryError`) com RAM baixa.
  - 100% de aproveitamento do cache SHA-256 na segunda chamada (0 chamadas extras ao transporte).
  - Rejeição de resposta JSON malformada / com `requer_revisao_humana=false`.
  - Comprovação por snapshot completo de que **nenhuma tabela canônica é alterada** durante `assist_pending_candidates` ou `evaluate_models_q4_vs_q8`.

### 2.2 Diagnóstico Real via `semantic-check` nesta Máquina
- **RAM física total:** `5.828,5 MB` (~5,7 GB utilizáveis)
- **RAM física disponível no momento do teste:** `680,8 MB` (`ram_ready_primary_no_swap: false`, `ram_ready_eval_no_swap: false`)
- **Guardião sem swap atuou corretamente:** impediria o carregamento do modelo sob risco de swap.

---

## 3. Limitações Identificadas e Orientações Operacionais

1. **Restrição real de RAM nesta estação (~5,7 GB físicos):**
   - Para executar `qwen2.5:3b-instruct-q4_K_M` sem swap (piso `2.800 MB` livres), será necessário fechar aplicativos pesados (navegadores/Excel) e iniciar o servidor via `scripts/start_ollama_scientiagraph.ps1` com `ollama pull qwen2.5:3b-instruct-q4_K_M`.
   - O modelo alternativo `qwen2.5:3b-instruct-q8_0` (piso `4.400 MB` livres) dificilmente caberá sem swap em uma estação com `5,7 GB` de RAM física total; recomenda-se executar a avaliação comparativa (`semantic-eval`) em uma máquina com >= 8 GB de RAM ou ajustar o escopo de avaliação.
2. **Acesso local ao servidor Ollama no sandbox:** o teste de rede contra `127.0.0.1:11434` deve ser executado diretamente no terminal local do usuário ao iniciar `scripts/start_ollama_scientiagraph.ps1`.
