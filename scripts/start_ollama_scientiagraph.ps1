# Inicia o servidor Ollama local com os parâmetros obrigatórios do Projeto ScientiaGraph (§8)
$env:OLLAMA_NUM_PARALLEL = "1"
$env:OLLAMA_MAX_LOADED_MODELS = "1"
$env:OLLAMA_FLASH_ATTENTION = "1"
$env:OLLAMA_KV_CACHE_TYPE = "q8_0"
$env:OLLAMA_CONTEXT_LENGTH = "2048"

Write-Host "Iniciando Ollama com configuração ScientiaGraph (sem paralelismo, KV cache q8_0, ctx 2048)..."
ollama serve
