# Relatório de Encerramento — Sprint 3 (Camada Gold Obrigatória e Exportação Gephi)

**Data:** 2026-12-09  
**Runs (corpus real — 15 periódicos auditados):**  
- `bienal_2016_2025` (padrão §9–10): `RUN-20261210T022507Z-806ea5fe`  
- `qualis_2015_2025` (preset Bloco I/II): executado na mesma rodada com sucesso

---

## 1. Procedimentos e Módulos Implementados

- **`src/scientiagraph/gold/presence.py`:**
  - Carrega qualquer esquema de `esquema_periodizacao` (`bienal_2016_2025`, `qualis_2015_2025`, `piloto_2015_2025` ou customizado) sem periodização hardcoded.
  - Constrói e persiste `gold_presenca` (autores distintos por periódico e período, contando `n_artigos` distintos e `n_ocorrencias`), preservando registros fora da janela (ex.: 2015 no esquema bienal) intactos na camada Silver.
  - Calcula `distinct_articles_by_journal_period` diretamente da tabela `artigo` (base bibliográfica) para dimensionamento dos nós.
- **`src/scientiagraph/gold/movements.py`:**
  - Gera todas as transições consecutivas do esquema (`P1→P2`, `P2→P3`, `P3→P4`, `P4→P5` no padrão bienal).
  - Exclui autolaços (`per_origem_id != per_destino_id`, garantido em código e via `CHECK` no SQLite).
  - Contabiliza cada autor uma única vez por par de periódicos e transição (`gold_movimentacao`).
  - Classifica cada movimentação em **circulação nova** (`eh_circulacao_nova = 1`, autor não publicou no periódico de destino em períodos anteriores) vs **recorrente** (`0`), e calcula o valor esperado ao acaso $E(A \to B) = \text{out}(A) \cdot \text{in}(B) / \sum_{k \neq A} \text{in}(k)$ e a razão **Observado ÷ Esperado** (Bloco I/II).
  - Dimensiona os nós pelo número de artigos distintos publicados nos dois períodos da transição, calculado diretamente da base bibliográfica, com escala visual global comparável (`viz_size` proporcional à raiz quadrada dos artigos distintos).
  - Persiste coordenadas fixas `(x, y)` em `gold_layout_no` (`locked = 1`), garantindo posições idênticas dos 17 nós nas 4 redes.
- **`src/scientiagraph/gold/jaccard.py`:**
  - Constrói e persiste `gold_jaccard` (matriz 17 × 17 sobre conjuntos de autores distintos no intervalo `2016–2025`), preservando `n_a`, `n_b`, `intersecao`, `uniao`, `jaccard`, `jaccard_pct` e `coeficiente_sobreposicao` (Szymkiewicz–Simpson).
- **`src/scientiagraph/gold/gephi_exporter.py`:**
  - Exporta **GEXF 1.2 com namespace `viz`** (`viz:position`, `viz:size`, `viz:color` — pronto para abrir no Gephi com layout fixo e escala comparável nas 4 redes), **GraphML**, **CSVs de Nós e Arestas Gephi**, **tabelas CSV** (`presenca_autores_periodico_periodo.csv`, `movimentacoes_autores.csv`, `jaccard_17x17_pares.csv`, matrizes pivotadas 17 × 17 de Jaccard, interseção e união) e **Parquet** (`gold_presenca.parquet`, `gold_movimentacao.parquet`, `gold_jaccard.parquet`).
- **`src/scientiagraph/cli.py`:**
  - Novo subcomando `build-gold` com suporte a `--scheme`, `--only-orcid` e `--only-strict-6`.

---

## 2. Resultados Reais (Provisórios — 15 Periódicos Auditados, Pré-Curadoria de Autores sem ORCID)

### 2.1 Recorte Bienal Principal (`bienal_2016_2025`)
- **Presença:** `13.334` linhas `(autor, periódico, período)` cobrindo `9.900` autores distintos; `692` ocorrências de 2015 preservadas intactas na Silver.
- **Redes direcionadas (escala global: `max_node_articles = 355`, `max_edge_weight = 55`):**
  - `P1 → P2` (2016–2017 → 2018–2019): `275` movimentações (`249` novas), `76` arestas.
  - `P2 → P3` (2018–2019 → 2020–2021): `1.059` movimentações (`784` novas), `145` arestas.
  - `P3 → P4` (2020–2021 → 2022–2023): `1.542` movimentações (`943` novas), `168` arestas.
  - `P4 → P5` (2022–2023 → 2024–2025): `1.268` movimentações (`640` novas), `166` arestas.
- **Matriz Jaccard 17 × 17 (2016–2025):** `15` periódicos ativos + `2` aguardando auditoria (`emq`, `pci`, mantidos com `0` sem dados fictícios). Maiores similaridades observadas nesta rodada:
  1. `ii` ↔ `bjis`: `10,53%` (interseção `205`, união `1.946`, sobreposição `27,37%`)
  2. `rdbci` ↔ `bjis`: `10,42%` (interseção `126`, união `1.209`, sobreposição `21,50%`)
  3. `ii` ↔ `rdbci`: `10,26%` (interseção `185`, união `1.803`, sobreposição `31,57%`)
  4. `ii` ↔ `eb`: `9,98%` (interseção `209`, união `2.094`, sobreposição `23,20%`)
  5. `eb` ↔ `rdbci`: `9,26%` (interseção `126`, união `1.361`, sobreposição `21,50%`)

### 2.2 Arquivos Gerados (`data/gold/bienal_2016_2025/` e `data/gold/qualis_2015_2025/`)
- `gephi/rede_movimentacao_{P1_P2,P2_P3,P3_P4,P4_P5}.{gexf,graphml,_nodes.csv,_edges.csv}`
- `tabelas/{presenca_autores_periodico_periodo,movimentacoes_autores,jaccard_17x17_pares,jaccard_17x17_matriz,jaccard_17x17_intersecao,jaccard_17x17_uniao}.csv`
- `parquet/{gold_presenca,gold_movimentacao,gold_jaccard}.parquet`

---

## 3. Testes Automatizados (`pytest`)

- **15/15 testes aprovados** (incluindo `tests/test_sprint3_gold_and_gephi.py`):
  - Validação exata de contagem única por autor/par/transição e exclusão de autolaços.
  - Validação da distinção circulação nova vs recorrente.
  - Validação do dimensionamento de nós por artigos distintos diretamente da tabela `artigo` (excluindo 2015 no bienal).
  - Validação de coordenadas `(x, y)` 100% idênticas entre as 4 redes nos arquivos GEXF 1.2 e GraphML.
  - Validação de simetria exata, interseção, união e sobreposição na matriz Jaccard 17 × 17 em Parquet.
  - Validação da troca configurável de esquema (`bienal_2016_2025` ↔ `qualis_2015_2025`) sem alteração de código.

---

## 4. Limitações e Ressalvas Metodológicas Obrigatórias

1. **Resultados Gold são provisórios até a curadoria do Sprint 2 e auditorias pendentes:**
   - Os valores atuais usam `4.541` autores confirmados por ORCID + `6.014` ocorrências sem ORCID ainda não mescladas (em respeito estrito ao §7). Por isso, o salto de movimentações de `P1→P2` (`275`) para `P3→P4` (`1.542`) incorpora o aumento histórico de preenchimento de ORCID a partir de 2019–2021. Após a curadoria humana dos `2.608` candidatos multi-evidência do Sprint 2 e a entrada das auditorias de *Em Questão*, *PCI* e *Ciência da Informação*, basta reexecutar `build-gold` (100% idempotente) para atualizar todas as tabelas e arquivos Gephi.
2. **Periódicos ausentes (`emq`, `pci`):** permanecem como nós cinza (`presente_na_base = false`, `n_artigos = 0`) nos GEXFs e com `0` na matriz 17 × 17 para preservar o layout fixo de 17 periódicos sem gerar dados fictícios.
