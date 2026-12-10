# ScientiaGraph — Plataforma de Curadoria e Análise de Redes Científicas

Aplicação computacional local, modular, auditável e reprodutível desenvolvida para o **PBL 3** da disciplina *Análise de Redes Sociais e de Informação* (PPGCI / UFES), investigando a circulação longitudinal de autores, instituições e temas entre os 17 periódicos brasileiros da Ciência da Informação (2015–2025).

## Estrutura do Projeto

```text
scientiagraph/
├── config/                     # Configurações declarativas (YAML)
│   ├── journals_registry.yaml  # Funil dos 20 periódicos (17 corpus + 3 excluídos; flag subconjunto estrito 6)
│   ├── column_mappings.yaml    # Aliases configuráveis de abas e colunas (XLSX/CSV/JSON)
│   ├── periodizations.yaml     # Perfis configuráveis (bienal_2016_2025, qualis_2015_2025, piloto_2015_2025)
│   └── validation_rules.yaml   # Regras determinísticas de validação, elegibilidade e ausência
├── docs/                       # Documentação arquitetural e relatórios de sprint
│   ├── 01_auditoria_e_divergencias.md
│   ├── 02_plano_tecnico_e_sprints.md
│   ├── 03_modelo_relacional_fisico.sql
│   ├── 04_contratos_modulos.md
│   ├── 05_estrategia_testes_e_aceite.md
│   └── sprint_01_relatorio.md
├── src/scientiagraph/          # Código-fonte modular (Bronze, Silver, DB, CLI)
└── tests/                      # Suíte de testes automatizados (Pytest)
```

## Execução (Sprint 1 — Ingestão Bronze e Validação Determinística)

```powershell
# Executar testes automatizados
.\.venv\Scripts\pytest.exe

# Ingerir e validar uma ou mais pastas de entrada (idempotente)
$env:PYTHONPATH="src"
.\.venv\Scripts\python.exe -m scientiagraph.cli ingest-validate `
  --source "G:\Meu Drive\PBL3 — Auditoria dos 15 periódicos — 2015 a 2025" `
  --db "data/scientiagraph.db" `
  --reports "data/reports"
```

## Princípios de Reprodutibilidade

- Fontes originais nunca são alteradas (inventário + SHA-256 + payloads JSON brutos na camada Bronze).
- Valores observados (`_original`), normalizados (`_normalizado`), inferidos e derivados são mantidos separados.
- Divergências metodológicas e estruturais são registradas formalmente em `divergencia_metodologica` e em `docs/01_auditoria_e_divergencias.md`, sem resolução silenciosa.
- Reexecuções são idempotentes e preservam IDs internos estáveis (`ART-...`, `OCO-...`, `FAS-...`, `PAL-...`).
