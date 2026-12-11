# ScientiaGraph — Instruções Canônicas de Design System para Agentes de IA (v1.0)

**Destinatários:** Google AI Studio (prototipação/frontend React) e Antigravity (engenharia, integração FastAPI `/api/v1/...` e testes).
**Stack:** React 19 + TypeScript + Vite + Tailwind CSS + shadcn/ui (Radix Primitives) + Lucide Icons + Recharts / Plotly.js.

## 1. Regras Invioláveis (Hard Constraints)
1. **Tokens Exclusivos:** Utilize exclusivamente os design tokens definidos em `tokens/light-theme.css`, `tokens/dark-theme.css` e `tokens/tailwind.tokens.ts`. Nunca introduza cores hex avulsas, gradientes decorativos ou estética "AI neon / cyberpunk".
2. **Light Mode Editorial como Padrão:** Canvas `#F9F9F7`, superfícies/cards `#FFFFFF`, bordas `1px solid var(--sg-border-default)` e cantos `6px–8px`. Dark Mode (`[data-theme="dark"]`) é opcional e suave.
3. **Tipografia Multiplataforma:**
   - UI e corpo: `IBM Plex Sans` (empacotada via `@fontsource/ibm-plex-sans` para funcionamento offline no Modo A).
   - IDs (`ART-`, `AUT-`, `DEC-`), ORCIDs, DOIs, hashes `SHA-256`, escores e colunas numéricas: `JetBrains Mono` com `font-variant-numeric: tabular-nums`.
   - Relatórios A4 (PDF/DOCX): `Calibri` (com fallback métrico `Carlito` em ambientes Linux/headless).
4. **Logotipo Oficial:** Usar exclusivamente o símbolo assimétrico fechado de 7 nós com curvas contínuas (sem setas e sem arestas soltas) em `assets/logos/scientiagraph-symbol*.svg` + wordmark `Scientia` (SemiBold `#1B365D`) + `Graph` (Regular `#0F766E`).
5. **Semiótica Epistêmica Obrigatória (nunca depender apenas de cor):**
   - **Ausente na fonte:** renderizar `—` ou `Ausente na fonte` com classe `.sg-missing-in-source` (itálico `#64748B`, hachura sutil). **NUNCA** exibir `0`, `0%` ou badge vermelho de erro.
   - **Sugestão de IA / API externa:** usar `.sg-ai-suggestion` (`#EEF2FF`, texto `#3730A3`, **borda tracejada `1px`**), rótulo explícito `Sugestão IA · Somente leitura` e nome do modelo. Jamais auto-aplicar ao corpus.
   - **Validado por humano:** badge esmeralda com ícone de check + tooltip contendo `Revisor`, timestamp UTC e `DEC-xxxx`.
   - **Ressalvas de cobertura (`< 50%`):** exibir alerta âmbar acoplado ao indicador de endogenia (ex.: *Em Questão — 27,39%*).
6. **Fricção Proporcional ao Risco Científico:** Fusão de autores (Tela 4), inelegibilidade/fusão em lote (Tela 11), resolução `VAL-008`, recálculo Gold (Tela 7) e reversão (Tela 9) **devem** abrir `ConfirmDecisionModal` com resumo do impacto, diff antes/depois, `Revisor ativo` pré-preenchido e campo obrigatório de justificativa metodológica.
7. **Preservação Funcional das 11 Telas:**
   - Sidebar esquerda colapsável agrupada nas 4 Fases Científicas;
   - Pílula de Contexto Analítico Ativo na TopBar nas Telas 7 e 8;
   - Acordeões expansíveis com checkboxes variante a variante na Tela 11;
   - Auditoria ao vivo OJS `/issue/archive` e OAI-PMH nas Telas 2 e 3;
   - 4 Redes Direcionadas com coordenadas fixas `(x, y)` + Matriz Jaccard 17×17 com diagonal neutra `—` na Tela 8;
   - Reversão integral em 1 clique na Tela 9 e exportações 300 DPI / Gephi / PDF / DOCX na Tela 10.
8. **Segurança e Desempenho:** Paginação no servidor para tabelas grandes, *skeleton loaders* em chamadas WAN/Supabase, zero segredos/chaves no bundle frontend e mensagens de erro diagnósticas sem stacktraces crus.
9. **Governança de Mudanças:** Não crie novos padrões visuais ou cores sem registrar uma decisão ADR em `design-system/README.md`.
