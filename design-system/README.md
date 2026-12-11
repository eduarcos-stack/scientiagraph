# ScientiaGraph — Brand Book & Design System Canônico (v1.0)

**Produto:** ScientiaGraph (`v0.2` — Identidade Visual & Frontend Moderno)  
**Contexto Institucional:** PBL 3 — *Análise de Redes Sociais e de Informação* (ARSI) · PPGCI / Universidade Federal do Espírito Santo (UFES)  
**Território Criativo:** Híbrido **A + B** (*Cartografia Epistêmica* + *Arquivo & Instrumento*)  
**Tagline Institucional:** *"Do dado bruto à rede reprodutível"*  
**Data da Versão Canônica:** 11 de dezembro de 2026

---

## 1. Fundamentos Estratégicos da Marca
- **Propósito:** Oferecer um ambiente científico integrado onde ingestão imutável (Bronze), curadoria humana reversível (Silver) e análise longitudinal de redes científicas (Gold) operam com transparência total.
- **Tese Visual:** *A beleza na ciência não vem do ornamento, mas da transparência estrutural.*
- **Pilares Metafóricos:**
  1. **A Carta Científica:** coordenadas fixas, escalas perceptuais honestas e marcas de registro (`+`).
  2. **O Arquivo Diplomático:** estratificação visível (Bronze → Silver → Gold), preservação do original e carimbos de integridade (`SHA-256`, `DEC-xxxx`, UTC).
  3. **O Instrumento de Precisão:** bordas finas (`1px`), alinhamento tabular (`tabular-nums`) e fricção proporcional ao risco metodológico.
- **Personalidade:** Precisa, Transparente, Confiável, Rigorosa e Clara.
- **Anti-referências:** Estética "AI neon/cyberpunk", gradientes decorativos, clichês (cérebro, lupa, beca), interfaces legadas Java/OJS 2 e *Corporate Memphis*.

---

## 2. Identidade Verbal & Tom de Voz
- **Estilo:** Semiformal acadêmico contemporâneo (80% racional/analítico, 20% empático no alívio cognitivo; sem humor e sem hype).
- **Vocabulário-âncora:** *evidência, estrato, proveniência, adjudicação, rastreável, reversível, observado, normalizado, cobertura, ressalva, integridade, determinístico, reprodutível*.
- **Vocabulário proibido:** *mágico, turbinado, "ops!", limpeza automática (sem qualificar reversibilidade), erro do usuário*.

---

## 3. Sistema de Logotipo e Assinaturas
- **Símbolo Aprovado:** Topologia assimétrica fechada de **7 nós de tamanhos variados** (1 nó hub central-deslocado Navy `#1B365D`, 2 nós intermediários superiores Teal `#0F766E`, 2 nós periféricos inferiores-esquerdos Navy `#1B365D`, 2 nós periféricos inferiores-direitos Bronze `#9A5B25` e Gold `#A16207`) conectados exclusivamente por **arcos curvos contínuos, sem setas e sem arestas soltas**.
- **Wordmark:** `IBM Plex Sans`, *tracking* `-0.02em` — **Scientia** (`600 SemiBold`, `#1B365D`) + **Graph** (`400 Regular`, `#0F766E`).
- **Área de Proteção:** `1x` em todos os lados (`x` = diâmetro do nó hub principal).
- **Redução Mínima:** Símbolo isolado até `16×16px` (favicon) / `8mm` (A4); assinatura completa até `120px` / `32mm`.
- **Variações Oficiais:** Principal (`#F9F9F7`), Negativa (branco sobre `#1B365D`) e Monocromática (`#0F172A` sobre `#FFFFFF` para impressão A4).
- **Convivência Institucional:** Separar de `PPGCI · UFES` (ou CAPES/CNPq/ORCID/ROR) por fio vertical `1px` (`#CBD5E1`) com margem mínima `2x`.
- **Rótulos de Submódulos:** `SCIENTIAGRAPH · STUDIO`, `SCIENTIAGRAPH · GOLD`, `SCIENTIAGRAPH · AUDIT` em `JetBrains Mono 500`, `11px`, *uppercase*.

---

## 4. Sistema Cromático & Contraste WCAG 2.2 AA
| Papel | Token CSS | Hex (Light) | Contraste Verificado |
|---|---|---|---|
| Canvas (Papel Suave) | `--sg-bg-canvas` | `#F9F9F7` | 16.94:1 c/ `#0F172A` (AAA) |
| Superfície / Card | `--sg-bg-surface` | `#FFFFFF` | 17.85:1 c/ `#0F172A` (AAA) |
| Texto Primário | `--sg-fg-primary` | `#0F172A` | AAA |
| Texto Secundário | `--sg-fg-secondary` | `#475569` | 7.58:1 (AAA) |
| Ausente na Fonte (Muted) | `--sg-fg-muted` | `#64748B` | 4.76:1 (AA) |
| Primária Navy | `--sg-brand-primary` | `#1B365D` | 12.12:1 (AAA) |
| Acento Teal (Texto/Botão) | `--sg-brand-accent-text` | `#0F766E` | 5.47:1 (AA) |
| Acento Teal (Gráfico) | `--sg-brand-accent-graphic` | `#0D9488` | Uso gráfico/foco (`>= 3:1`) |
| Erro (`VAL-008`) | `--sg-status-error-fg` | `#B91C1C` / `#FEF2F2` | 5.91:1 (AA) |
| Alerta (`< 50%` cobertura) | `--sg-status-warn-fg` | `#92400E` / `#FFFBEB` | 6.84:1 (AA) |
| Validado por Humano | `--sg-status-ok-fg` | `#166534` / `#F0FDF4` | 6.81:1 (AA) |
| Sugestão IA / API | `--sg-status-ai-fg` | `#3730A3` / `#EEF2FF` | 8.88:1 (AAA) |
| Camada Bronze / Silver / Gold | `--sg-layer-*-fg` | `#7C3F14` / `#334155` / `#854D0E` | 7.60:1 / 9.45:1 / 6.62:1 |

---

## 5. Tipografia Multiplataforma
- **Webapp UI & Leitura:** `IBM Plex Sans` (400, 500, 600) com empacotamento local `@fontsource` (Modo A offline).
- **Forense, Códigos & Dados:** `JetBrains Mono` (400, 500) com `tabular-nums` obrigatório para IDs, ORCID, DOI, `SHA-256` e métricas.
- **Relatórios PDF/DOCX (A4):** `Calibri` (400, 700), com fallback métrico obrigatório **`Carlito`** em ambientes Linux/headless (`Calibri, 'Carlito', 'IBM Plex Sans', sans-serif`).

---

## 6. Semiótica Operacional & Gramática Epistêmica
- **Traço sólido (`1px`):** Dado observado, estrutura fixa ou relação validada.
- **Traço tracejado (`1px dashed`):** Sugestão de IA/API ou hipótese concorrente não adjudicada.
- **Hachura diagonal sutil + `—`:** Dado **ausente na fonte** (nunca `0`, nunca erro vermelho).
- **Barra de Estrato (`3px` esquerda):** Bronze (`#9A5B25`), Silver (`#475569`), Gold (`#A16207` / `#1B365D`), Teal (`#0F766E`).

---

## 7. Arquitetura UI & Componentes Críticos (11 Telas)
- **App Shell:** Sidebar colapsável (`240px`/`64px`) nas 4 Fases Científicas + TopBar fixa (`52px`) com **Pílula de Contexto Analítico Ativo** e **`Revisor ativo`**.
- **Componentes Canônicos:** `EpistemicBadge`, `ForensicDataTable`, `ClusterAccordionRow` (Tela 11), `ConfirmDecisionModal` (Telas 4, 7, 9, 11), `ProvenanceDrawer` (Telas 2, 3, 4), `NetworkPanel2x2` & `JaccardHeatmap17x17` (Tela 8) e `AbductiveBoard` (Tela 8 Aba 4).

---

## 8. Visualização de Dados (300 DPI) & Relatórios A4
- **Escala Jaccard 17×17:** Sequencial perceptual Teal-Navy (`SG_JACCARD_CMAP`), segura para daltonismo, com diagonal neutra `—`.
- **Marginalia de Proveniência:** Rodapé monoespaçado em toda figura exportada (`CORPUS · ESQUEMA · HASH · UTC`).
- **Relatórios A4 em `Calibri`:** Capa assimétrica `25% / 75%`, tabelas estilo editorial sem bordas verticais e caixas âmbar para ressalvas metodológicas.

---

## 9. Registro de Decisões Canônicas (ADRs)
- `DEC-DS-001`: Território híbrido A + B (`#F9F9F7` + `#FFFFFF`).
- `DEC-DS-002`: `IBM Plex Sans` + `JetBrains Mono` no webapp.
- `DEC-DS-003`: `Calibri` nos relatórios PDF/DOCX com fallback métrico `Carlito` em Linux.
- `DEC-DS-004`: Desdobramento do Teal em `#0F766E` (texto, AA `5.47:1`) e `#0D9488` (elementos gráficos).
- `DEC-DS-005`: Aprovação do símbolo assimétrico fechado de 7 nós com arcos curvos contínuos, sem setas e sem arestas soltas.
