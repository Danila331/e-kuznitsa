---
name: Sirius — студия рекомендаций Softline
description: Один инструмент на всех экранах — каркас Claude Code, точность Linear, графитовые кнопки Vercel; коралловый используется как акцент
colors:
  background: "#ffffff"
  foreground: "#1b1c1e"
  surface: "#f8f8f9"
  muted: "#f2f2f4"
  muted-foreground: "#66696f"
  accent: "#eeeef0"
  border: "#e7e7ea"
  input: "#dadbdf"
  ring: "#a4a6ac"
  primary: "#1b1c1e"
  primary-foreground: "#ffffff"
  brand: "#d0424a"
  brand-text: "#c23a41"
  brand-soft: "#fbeeee"
  destructive: "#c4362b"
  success: "#15803d"
  warning: "#b45309"
  info: "#2563eb"
  dim: "#d4d5d9"
  mark: "#ffe08a"
  chart-1: "#3b82f6"
  chart-2: "#f59e0b"
  chart-3: "#14b8a6"
  chart-4: "#a855f7"
  chart-5: "#ec4899"
  chart-6: "#84cc16"
  sidebar: "#f8f8f9"
  sidebar-accent: "#ececee"
  dark-background: "#151618"
  dark-surface: "#1b1c1f"
  dark-sidebar: "#111214"
  dark-popover: "#1e1f22"
  dark-foreground: "#ececee"
  dark-muted-foreground: "#9b9da4"
  dark-border: "#2a2b2f"
  dark-primary: "#ececee"
  dark-brand: "#e60030"
  dark-brand-text: "#ff6680"
typography:
  page-title:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.022em"
  section-title:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "18px"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.015em"
  chat-body:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.7
  panel-section:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 500
    lineHeight: 1.3
  ui:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  row:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.45
  secondary:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.4
  data:
    fontFamily: "Geist Mono, ui-monospace, monospace"
    fontSize: "11px"
    fontWeight: 400
    lineHeight: 1.3
  source-marker:
    fontFamily: "Geist Mono, ui-monospace, monospace"
    fontSize: "10px"
    fontWeight: 500
    lineHeight: 1
rounded:
  tag: "4px"
  sm: "6px"
  md: "8px"
  lg: "12px"
  composer: "20px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  2xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.primary-foreground}"
    rounded: "{rounded.md}"
    height: "32px"
    padding: "0 12px"
  button-ghost:
    textColor: "{colors.muted-foreground}"
    rounded: "{rounded.sm}"
    height: "32px"
  sidebar-item:
    textColor: "{colors.foreground}"
    rounded: "{rounded.sm}"
    height: "32px"
    padding: "0 8px"
  composer:
    backgroundColor: "{colors.background}"
    rounded: "{rounded.composer}"
    padding: "8px"
  send-button:
    backgroundColor: "{colors.brand}"
    textColor: "#ffffff"
    rounded: "{rounded.pill}"
    size: "32px"
  source-marker:
    backgroundColor: "{colors.brand-soft}"
    textColor: "{colors.brand-text}"
    rounded: "{rounded.tag}"
    height: "16px"
  user-message:
    backgroundColor: "{colors.muted}"
    textColor: "{colors.foreground}"
    rounded: "16px"
    padding: "8px 14px"
  panel-row:
    textColor: "{colors.foreground}"
    height: "28px"
  dialog:
    backgroundColor: "{colors.popover}"
    rounded: "16px"
    padding: "24px"
    width: "440px"
---

# Sirius

Внешняя оболочка использует токены и размеры [MTS AI Widget Studio](https://github.com/Danila331/mts-ai/blob/b50a260af8a54127da27f7bc0e5379c0d94d249b/web/DESIGN.md). За сайдбаром 256 px расположены настройки и предпросмотр. Настройки прокручиваются отдельно от сайта. Кнопка запуска находится сразу под переключателем лимита карточек. На узких экранах настройки открываются из строки предпросмотра.

Покупки выбираются поиском по названию, SKU и артикулу. Правая панель «Ход подбора» показывает этапы, сообщения проверки и итог. На узких экранах она выезжает справа. «Архитектура» переключает рабочую область на адаптивную диаграмму с масштабом и описанием выбранного узла.

Браузерная рамка использует оформление Widget Studio. Внутри — светлый макет кабинета Softline с вкладками «Обзор» и «Мои продукты». На широком экране рекомендации размещаются в ряд, в мобильной рамке — по одной на строку. Карточки показывают причину подбора и дают открыть её полностью.
