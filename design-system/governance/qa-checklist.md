# ScientiaGraph — Checklist de QA Visual, Acessibilidade & Maturidade (v1.0)

## Checklist de Aceite por Sprint
- [ ] **Contraste (WCAG 2.2 AA):** Texto normal `>= 4.5:1`, texto grande e componentes/foco `>= 3:1` em Light e Dark Mode.
- [ ] **Independência de Cor:** Nenhum estado epistêmico depende apenas de cor (validar em simulador de protanopia/deuteranopia).
- [ ] **Integridade de Ausência:** Nenhum campo `NULL` / ausente na fonte aparece como `0`, `0%` ou alerta de erro vermelho.
- [ ] **Isolamento de IA:** Toda sugestão de LLM/API exibe borda tracejada índigo + rótulo `Somente leitura` + nome do modelo.
- [ ] **Fricção Crítica:** Todas as operações de alto impacto (Telas 4, 7, 9, 11) passam pelo `ConfirmDecisionModal` com justificativa obrigatória.
- [ ] **Teclado e Foco:** Navegação completa por `Tab`, `Shift+Tab`, `Enter`, `Space` e `Esc` em tabelas, acordeões da Tela 11 e modais, com anel de foco `--sg-focus-ring` visível.
- [ ] **Casos Extremos:** Títulos extensos, Matriz Jaccard 17×17, clusters com 50+ variantes na Tela 11, latência WAN simulada e Modo A offline (`@fontsource`).
- [ ] **Coerência Multiplataforma:** Figuras 300 DPI (`matplotlib_theme.py`) e relatórios A4 (`Calibri` / `Carlito`) alinhados à paleta e tipografia canônicas.

## Nível de Maturidade Atual
- **Nível 4 (Sistêmico):** Estratégia, símbolo fechado aprovado, semiótica operacional, tokens CSS/JSON/Tailwind/Python e guia para agentes de IA completos.
- **Plano para Nível 5 (Estratégico e Canônico):**
  1. Implementar e testar a biblioteca de componentes React + shadcn/ui com o corpus real de 7.207 artigos;
  2. Executar auditoria real de teclado, leitor de tela e zoom 200% no navegador;
  3. Validar ergonomia em sessões reais de curadoria com a equipe do PBL 3 (PPGCI/UFES).
