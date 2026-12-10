# Relatório de Encerramento — Sprint 5 (Análises Complementares, Sensibilidade, Modelos Nulos e Interpretação Abdutiva)

**Data:** 2026-12-10  
**Run ID (corpus real — 15 periódicos auditados, esquema `bienal_2016_2025`):** `RUN-20261210T094856Z-5d4752e9` (19 s com 200 permutações, `PCG64`, `seed=42`)

---

## 1. Procedimentos e Módulos Implementados

- **`src/scientiagraph/gold/analytics.py`:**
  - `compute_author_trajectories`: classifica trajetórias autorais nas 5 categorias do Bloco I/II (`permanencia`, `expansao`, `migracao`, `entrada`, `saida`), calcula distribuição de mobilidade autoral e indicadores relativos por periódico (saídas, entradas, entradas novas, saldo líquido, taxa de retenção e razão entrada/saída).
  - `compute_editorial_endogeneity`: estima endogenia editorial (parcela de ocorrências vinculadas à instituição editora sobre o denominador de ocorrências com afiliação conhecida — Princípio 8: ausências reportadas à parte, nunca como não-endógenas), com parâmetro configurável `include_student_ties` (`DIV-M8`).
  - `compute_temporal_evolution`: série temporal anual 2015–2025 (artigos, autorias, média de autores e % em coautoria).
- **`src/scientiagraph/gold/networks_extra.py`:**
  - `build_coauthorship_and_circulation_correlation`: constrói rede de coautoria com opção de peso inteiro ou fracionado (`DIV-M8`), detecta comunidades (Louvain, `seed=42`) com modularidade $Q$ e calcula correlação de Spearman (`scipy.stats.spearmanr`) entre centralidade na coautoria (grau e força ponderada) e nº de periódicos em que o autor circula (Objetivo Específico 5).
  - `build_institutional_collaboration_network`: rede de colaboração interinstitucional (respeitando `include_student_ties`), densidade e comunidades Louvain.
  - `build_thematic_affinity_and_journal_communities`: similaridade cosseno entre perfis temáticos de periódicos (contando cada tema no máximo 1× por artigo, usando `categoria_tematica` quando curada ou `termo_autoridade` provisório) e comunidades Louvain na rede agregada de circulação entre periódicos.
- **`src/scientiagraph/gold/sensitivity_and_null.py`:**
  - `run_sensitivity_analysis`: compara 4 cenários sem alterar a Gold canônica (`corpus_atual_completo`, `corpus_atual_apenas_orcid`, `subconjunto_estrito_6_enunciado`, `subconjunto_estrito_6_apenas_orcid`).
  - `run_permutation_null_model`: modelo nulo por permutação com marginais fixadas por período (preserva nº de presenças de cada autor em $P_t$ e volume de cada periódico em $P_t$), PRNG `numpy.random.PCG64`, semente fixa, `z_score` e $p$-valor empírico corrigido de Phipson & Smyth (`(1 + extremos) / (N + 1)`), acompanhado das premissas estatísticas documentadas.
- **`src/scientiagraph/gold/abductive.py`:**
  - Persistência estruturada em `gold_hipotese_abdutiva` separando obrigatoriamente **evidências empíricas**, **hipótese explicativa**, **hipóteses concorrentes** e **testes complementares**, com exportação para `data/reports/quadro_abdutivo.md` e pré-registro das 4 hipóteses candidatas do Bloco I (`HIP-B1-01` a `HIP-B1-04`, todas com status `em_avaliacao`).
- **CLI (`src/scientiagraph/cli.py`):** novo subcomando `run-analytics`.

---

## 2. Resultados Reais Provisórios (15 Periódicos Auditados, `bienal_2016_2025`)

- **Trajetórias agregadas:** `permanencia = 268`, `expansao = 330`, `migracao = 763`, `entrada = 8.449`, `saida = 7.712`.
- **Coautoria × Circulação (2016–2025):** `9.900` nós, `13.137` arestas, maior componente `2.601` autores, modularidade Louvain $Q = 0,9582$. Correlação de Spearman: grau × nº periódicos $\rho = 0,3853$ ($p < 0,0001$); força ponderada × nº periódicos $\rho = 0,4305$ ($p < 0,0001$).
- **Endogenia editorial (destaques sobre afiliações conhecidas):** `bjis` 8,88% (81/912), `ciinf` 7,23% (59/816), `mi` 5,69% (29/510, com 297 ausências explícitas), `atoz` 5,22% (35/671), `ies` 3,92% (34/868), `eb` 2,63% (30/1.139), `ii` 1,76% (33/1.871), `rdbci` 0,98% (8/819), `transinfo` 0,39% (3/762).
- **Análise de sensibilidade:**
  - `corpus_atual_completo` (15 ativos): `5.811` artigos, `4.144` movimentações, Jaccard médio `0,03362`.
  - `corpus_atual_apenas_orcid` (15 ativos): `3.903` artigos, `4.144` movimentações, Jaccard médio `0,05591`.
  - `subconjunto_estrito_6_enunciado` (4 dos 6 ativos no snapshot): `1.737` artigos, `570` movimentações, Jaccard médio `0,06074` (`0,10156` apenas ORCID).
- **Modelo nulo por permutação (`200` iterações, `seed=42`):**
  - `P1→P2`: obs `275` vs nulo `285,70 ± 7,38` ($z = -1,449$, $p = 0,1791$).
  - `P2→P3`: obs `1.059` vs nulo `961,52 ± 19,92` ($z = +4,894$, $p = 0,00498$).
  - `P3→P4`: obs `1.542` vs nulo `1.445,14 ± 23,86` ($z = +4,060$, $p = 0,00498$).
  - `P4→P5`: obs `1.268` vs nulo `1.208,78 ± 21,07` ($z = +2,811$, $p = 0,00498$).
  - Maiores excessos direcionados agregados frente ao nulo: `rdbci → ii` (90 vs 26,42; **3,41×**, $z = +14,27$), `bjis → ii` (103 vs 31,54; **3,27×**, $z = +14,07$), `rdbci → eb` (57 vs 17,32; **3,29×**, $z = +10,34$).

---

## 3. Testes Automatizados (`pytest`)

- **19/19 testes aprovados**, incluindo `tests/test_sprint5_analytics_null_abductive.py` (validação das 5 categorias de trajetória, endogenia sem confundir ausência, coautoria/Spearman, 4 cenários de sensibilidade, reprodutibilidade exata do modelo nulo sob mesma semente e separação dos 4 blocos do módulo abdutivo).

---

## 4. Limitações e Próximo Passo

1. Todos os resultados analíticos acima têm caráter **provisório/reprodutível** até a incorporação da curadoria humana do Sprint 2, do vocabulário controlado de categorias temáticas e das auditorias pendentes de *Em Questão*, *PCI* e *Ciência da Informação*.
2. **Sprint 6 (final):** Interface local em **Streamlit** contemplando as 10 telas do §12 (Dashboard de qualidade, Importação e gestão do corpus, Explorador, Desambiguação de autores, Reconciliação institucional, Curadoria temática, Configuração temporal, Visualizações de redes e matrizes com Plotly/Matplotlib, Histórico de decisões com reversão e Exportação de dados/relatórios).
