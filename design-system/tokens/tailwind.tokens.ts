// design-system/tokens/tailwind.tokens.ts
// Importar e estender em tailwind.config.ts (React 19 + Vite + shadcn/ui)
export const scientiaGraphTheme = {
  colors: {
    canvas: "var(--sg-bg-canvas)",
    surface: "var(--sg-bg-surface)",
    subtle: "var(--sg-bg-subtle)",
    hover: "var(--sg-bg-hover)",
    selected: "var(--sg-bg-selected)",
    borderDefault: "var(--sg-border-default)",
    borderStrong: "var(--sg-border-strong)",
    brand: {
      navy: "var(--sg-brand-primary)",
      navyHover: "var(--sg-brand-primary-hover)",
      teal: "var(--sg-brand-accent-text)",
      tealGraphic: "var(--sg-brand-accent-graphic)",
    },
    layer: {
      bronzeBg: "var(--sg-layer-bronze-bg)",
      bronzeFg: "var(--sg-layer-bronze-fg)",
      bronzeEdge: "var(--sg-layer-bronze-edge)",
      silverBg: "var(--sg-layer-silver-bg)",
      silverFg: "var(--sg-layer-silver-fg)",
      silverEdge: "var(--sg-layer-silver-edge)",
      goldBg: "var(--sg-layer-gold-bg)",
      goldFg: "var(--sg-layer-gold-fg)",
      goldEdge: "var(--sg-layer-gold-edge)",
    },
    epistemic: {
      errorBg: "var(--sg-status-error-bg)",
      errorFg: "var(--sg-status-error-fg)",
      warnBg: "var(--sg-status-warn-bg)",
      warnFg: "var(--sg-status-warn-fg)",
      okBg: "var(--sg-status-ok-bg)",
      okFg: "var(--sg-status-ok-fg)",
      aiBg: "var(--sg-status-ai-bg)",
      aiFg: "var(--sg-status-ai-fg)",
    },
  },
  fontFamily: {
    sans: ["var(--sg-font-sans)"],
    mono: ["var(--sg-font-mono)"],
  },
  borderRadius: {
    xs: "var(--sg-radius-xs)",
    sm: "var(--sg-radius-sm)",
    md: "var(--sg-radius-md)",
    lg: "var(--sg-radius-lg)",
  },
};
