"use client";

import {
  Box, Database, GitFork, Globe, Maximize, Minus, Plus, ShieldCheck,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { cn } from "cn";
import { Button } from "@/components/ui/button";

type NodeId = "input" | "sirius" | "gate" | "web" | "verify" | "output";
type NodeInfo = { title: string; subtitle: string; detail: string; Icon: LucideIcon };
type Point = [number, number];
type NodeBox = [number, number, number, number];
type Edge = { points: Point[]; fallback?: boolean; label?: { text: string; at: Point } };
type Layout = { width: number; height: number; boxes: Record<NodeId, NodeBox>; edges: Edge[] };

const nodes: Record<NodeId, NodeInfo> = {
  input: {
    title: "Покупки клиента", subtitle: "SKU, B2B или B2C", Icon: Box,
    detail: "Стенд передаёт выбранный артикул, сегмент клиента, направление поиска и лимит выдачи. Для резервного копирования можно указать число почтовых ящиков.",
  },
  sirius: {
    title: "Ранжирование Sirius", subtitle: "История продаж", Icon: Database,
    detail: "Python API запрашивает кандидатов у Sirius. Оценки из исторического снимка учитывают товарные сигналы и сегмент клиента.",
  },
  gate: {
    title: "Проверка выдачи", subtitle: "Предложение и аудитория", Icon: GitFork,
    detail: "Sirius исключает купленные позиции, проверяет предложения и оставляет до трёх карточек. При нуле карточек стенд автоматически запускает проверку открытых источников.",
  },
  web: {
    title: "Открытые источники", subtitle: "Поиск товарной связи", Icon: Globe,
    detail: "Агент ищет подтверждение связи по публичному названию товара. Сведения о покупателе и его история покупок остаются в локальном контуре.",
  },
  verify: {
    title: "Проверка связи", subtitle: "Цитата и оффер Softline", Icon: ShieldCheck,
    detail: "Сервис сопоставляет источник с исходным товаром, проверяет смысл связи и ищет подходящее предложение в каталоге. Карточка получает ссылку и фрагмент источника.",
  },
  output: {
    title: "Личный кабинет", subtitle: "До трёх карточек с пояснениями", Icon: Box,
    detail: "Кабинет показывает товар и основание рекомендации. Если история и открытые источники не дали подходящих предложений, стенд показывает пустую выдачу.",
  },
};

const horizontal: Layout = {
  width: 992, height: 344,
  boxes: {
    input: [24, 54, 186, 96], sirius: [250, 54, 186, 96], gate: [476, 54, 196, 96],
    output: [756, 54, 212, 96], web: [470, 224, 191, 96], verify: [716, 224, 200, 96],
  },
  edges: [
    { points: [[210, 102], [250, 102]] }, { points: [[436, 102], [476, 102]] },
    { points: [[672, 102], [756, 102]], label: { text: "есть карточки", at: [714, 88] } },
    { points: [[574, 150], [574, 190], [566, 190], [566, 224]], fallback: true,
      label: { text: "0 карточек", at: [617, 182] } },
    { points: [[661, 272], [716, 272]], fallback: true },
    { points: [[816, 224], [816, 190], [862, 190], [862, 150]], fallback: true },
  ],
};

const vertical: Layout = {
  width: 352, height: 721,
  boxes: {
    input: [16, 20, 272, 78], sirius: [16, 124, 272, 78], gate: [16, 228, 272, 78],
    web: [16, 368, 272, 78], verify: [16, 480, 272, 78], output: [16, 620, 272, 78],
  },
  edges: [
    { points: [[152, 98], [152, 124]] }, { points: [[152, 202], [152, 228]] },
    { points: [[288, 267], [320, 267], [320, 659], [288, 659]], label: { text: "есть", at: [326, 258] } },
    { points: [[152, 306], [152, 368]], fallback: true, label: { text: "0 карточек", at: [207, 338] } },
    { points: [[152, 446], [152, 480]], fallback: true },
    { points: [[152, 558], [152, 620]], fallback: true },
  ],
};

const order: NodeId[] = ["input", "sirius", "gate", "web", "verify", "output"];

export function ArchitectureView({ navigation }: { navigation: ReactNode }) {
  const [selected, setSelected] = useState<NodeId>("gate");
  const [zoom, setZoom] = useState(100);
  const [viewportWidth, setViewportWidth] = useState(1024);
  const viewport = useRef<HTMLDivElement>(null);
  const markerId = useId().replaceAll(":", "");

  useEffect(() => {
    const element = viewport.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => setViewportWidth(entry.contentRect.width));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const graph = viewportWidth >= 750 ? horizontal : vertical;
  const scale = Math.max(0.6, Math.min(1, (viewportWidth - 16) / graph.width)) * zoom / 100;
  const active = nodes[selected];

  return <section className="flex h-full min-h-0 flex-col" aria-labelledby="architecture-title">
    <header className="flex min-h-12 shrink-0 flex-wrap items-center gap-2 border-b px-3 py-2 sm:px-4">
      {navigation}
      <h1 id="architecture-title" className="mr-auto text-[14px] font-medium">Архитектура рекомендаций</h1>
      <div className="flex items-center gap-1" aria-label="Масштаб диаграммы">
        <Button type="button" size="icon-xs" variant="ghost" disabled={zoom === 60} aria-label="Уменьшить масштаб" onClick={() => setZoom((value) => Math.max(60, value - 10))}><Minus /></Button>
        <span className="min-w-10 text-center font-mono text-[12px] text-muted-foreground" aria-live="polite">{zoom}%</span>
        <Button type="button" size="icon-xs" variant="ghost" disabled={zoom === 150} aria-label="Увеличить масштаб" onClick={() => setZoom((value) => Math.min(150, value + 10))}><Plus /></Button>
        <Button type="button" size="icon-xs" variant="ghost" aria-label="Вписать диаграмму" onClick={() => { setZoom(100); viewport.current?.scrollTo({ left: 0, top: 0 }); }}><Maximize /></Button>
      </div>
    </header>
    <div className="min-h-0 flex-1 overflow-y-auto p-3 sm:p-6">
      <div className="mx-auto grid max-w-[1120px] gap-4">
        <div ref={viewport} className="architecture-canvas overflow-auto rounded-xl border bg-surface" role="region" aria-label="Поток рекомендаций">
          <div className="relative mx-auto shrink-0" style={{ width: graph.width * scale, height: graph.height * scale }}>
            <div className="absolute origin-top-left" style={{ width: graph.width, height: graph.height, transform: `scale(${scale})` }}>
              <svg viewBox={`0 0 ${graph.width} ${graph.height}`} className="pointer-events-none absolute inset-0 size-full" aria-hidden>
                <defs>
                  {[false, true].map((fallback) => <marker key={String(fallback)} id={`${markerId}-${Number(fallback)}`} viewBox="0 0 9 9" refX="8" refY="4.5" markerWidth="7" markerHeight="7" orient="auto">
                    <path d="M1 1.2L7.8 4.5L1 7.8" fill="none" stroke={fallback ? "var(--brand)" : "var(--muted-foreground)"} strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round"/>
                  </marker>)}
                </defs>
                {graph.edges.map((edge, index) => <g key={index}>
                  <polyline points={edge.points.map((point) => point.join(",")).join(" ")} fill="none" strokeWidth="1.25"
                    stroke={edge.fallback ? "var(--brand)" : "var(--muted-foreground)"} strokeDasharray={edge.fallback ? "4 4" : undefined}
                    markerEnd={`url(#${markerId}-${Number(Boolean(edge.fallback))})`}/>
                  {edge.label && <text x={edge.label.at[0]} y={edge.label.at[1]} textAnchor="middle" fill={edge.fallback ? "var(--brand-text)" : "var(--muted-foreground)"} fontSize="11">{edge.label.text}</text>}
                </g>)}
              </svg>
              {order.map((id) => {
                const { Icon, title, subtitle } = nodes[id];
                const [left, top, width, height] = graph.boxes[id];
                const fallback = id === "web" || id === "verify";
                return <button key={id} type="button" style={{ left, top, width, height }}
                  aria-pressed={selected === id} onClick={() => setSelected(id)}
                  className="absolute flex min-w-0 flex-col justify-center gap-1 rounded-lg border bg-background px-3 text-left transition-colors hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring aria-pressed:border-ring">
                  <span className="flex items-center gap-2 text-[13px] leading-snug font-medium">
                    <Icon className={cn("size-4 shrink-0", fallback ? "text-brand-text" : "text-muted-foreground")} aria-hidden /> {title}
                  </span>
                  <span className="pl-6 text-[12px] leading-snug text-muted-foreground">{subtitle}</span>
                </button>;
              })}
            </div>
          </div>
        </div>
        <section className="grid gap-1 border-t px-1 pt-3" aria-label="Описание узла" aria-live="polite">
          <h2 className="text-[14px] font-medium">{active.title}</h2>
          <p className="max-w-[75ch] text-[13px] leading-relaxed text-muted-foreground">{active.detail}</p>
        </section>
      </div>
    </div>
  </section>;
}
