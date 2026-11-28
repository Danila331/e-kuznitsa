"use client";

import { ChartColumn, Check, ChevronsUpDown, Code2, Menu, Monitor, Moon, Network, PanelLeft, Search, Sparkles, SquarePen, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useState, type ReactNode } from "react";
import { cn } from "cn";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useMediaQuery } from "@/hooks/use-media-query";
import { Shortcut } from "@/components/shortcut";

const COLLAPSE_KEY = "sirius.sidebar.collapsed";
const WIDTH = 256;
const ITEM = "group/item flex h-8 w-full items-center gap-2.5 rounded-md px-2 text-[13px] text-sidebar-foreground/90 outline-none transition-colors hover:bg-sidebar-accent hover:text-sidebar-foreground focus-visible:ring-2 focus-visible:ring-ring/50 aria-[current=page]:bg-sidebar-accent aria-[current=page]:font-medium aria-[current=page]:text-sidebar-foreground";
const ICON = "size-4 shrink-0 text-muted-foreground group-hover/item:text-sidebar-foreground";
const themes = [
  { value: "system", label: "Системная тема", Icon: Monitor },
  { value: "light", label: "Светлая тема", Icon: Sun },
  { value: "dark", label: "Тёмная тема", Icon: Moon },
];

function StandStatus({ mode, count, liveSearch, modelName, unavailable }: {
  mode?: string; count: number; liveSearch?: boolean; modelName?: string; unavailable: boolean;
}) {
  const { theme, setTheme } = useTheme();
  const label = mode === "local-sirius" ? "Локальный Sirius" : mode ? "Синтетический каталог" : unavailable ? "Сервис недоступен" : "Проверяю API…";
  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={
        <button type="button" className="flex h-10 w-full items-center gap-2.5 rounded-md px-2 text-left outline-none transition-colors hover:bg-sidebar-accent focus-visible:ring-2 focus-visible:ring-ring/50 aria-expanded:bg-sidebar-accent" />
      }>
        <span className={cn("size-2 shrink-0 rounded-full", mode ? "bg-success" : unavailable ? "bg-destructive" : "bg-dim")} aria-hidden />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[13px] leading-tight font-medium">Стенд Sirius</span>
          <span className="mt-0.5 block truncate font-mono text-[11px] leading-tight text-muted-foreground">{label}</span>
        </span>
        <ChevronsUpDown className="size-3.5 shrink-0 text-muted-foreground" />
      </DropdownMenuTrigger>
      <DropdownMenuContent side="top" align="start" sideOffset={6} className="w-[240px]">
        {mode && <dl className="grid gap-1 px-2 pt-1.5 pb-2 text-[12px]">
          <div className="flex justify-between gap-2"><dt className="text-muted-foreground">Каталог</dt><dd className="font-mono">{count} товаров</dd></div>
          <div className="flex justify-between gap-2"><dt className="text-muted-foreground">Веб-поиск</dt><dd>{liveSearch ? "Доступен" : "Выключен"}</dd></div>
          {modelName && <div className="flex justify-between gap-2"><dt className="text-muted-foreground">Языковая модель</dt><dd className="text-right">{modelName}</dd></div>}
        </dl>}
        {mode && <DropdownMenuSeparator />}
        {themes.map(({ value, label: text, Icon }) => <DropdownMenuItem key={value} onClick={() => setTheme(value)}>
          <Icon /> {text}{theme === value && <Check className="ml-auto" />}
        </DropdownMenuItem>)}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

// SidebarBody and PageBar use the Widget Studio AppShell spacing and interaction states.
export function StudioShell({ children, onReset, onFind, mode, count, liveSearch, modelName, unavailable, ready, view }: {
  children: (navigation: ReactNode) => ReactNode; onReset: () => void; onFind: () => void; mode?: string; count: number;
  liveSearch?: boolean; modelName?: string; unavailable: boolean; ready: boolean; view: "studio" | "architecture" | "benchmark";
}) {
  const desktop = useMediaQuery("(min-width: 1024px)", true);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    setCollapsed(localStorage.getItem(COLLAPSE_KEY) === "1");
  }, []);

  function toggleSidebar(open: boolean) {
    if (desktop) {
      setCollapsed(!open);
      localStorage.setItem(COLLAPSE_KEY, open ? "0" : "1");
    } else {
      setMobileOpen(open);
    }
  }
  const sidebarOpen = desktop ? !collapsed : mobileOpen;
  function runSidebarAction(action: () => void) {
    if (!desktop) setMobileOpen(false);
    action();
  }

  useEffect(() => {
    const keydown = (event: KeyboardEvent) => {
      if (!(event.metaKey || event.ctrlKey) || event.altKey) return;
      const key = event.key.toLowerCase();
      if (key === "b" && !event.shiftKey) {
        event.preventDefault();
        toggleSidebar(!sidebarOpen);
      } else if (key === "k" && !event.shiftKey && ready) {
        event.preventDefault();
        runSidebarAction(onFind);
      } else if (key === "o" && event.shiftKey && ready) {
        event.preventDefault();
        runSidebarAction(onReset);
      }
    };
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  });

  const sidebar = <div className="flex h-full min-h-0 flex-col">
    <div className="flex h-12 shrink-0 items-center gap-2 pr-2 pl-3">
      <a href="#studio" onClick={() => { if (!desktop) setMobileOpen(false); }} className="min-w-0 rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring/50">
        <span className="flex min-w-0 items-center gap-2">
          <span className="flex size-[22px] shrink-0 items-center justify-center rounded-[6px] bg-brand text-white"><Sparkles className="size-3.5" aria-hidden /></span>
          <span className="truncate text-[14px] leading-none font-semibold tracking-[-0.01em]">Sirius <span className="ml-0.5 font-normal text-muted-foreground">AI</span></span>
        </span>
      </a>
      {desktop && <Tooltip>
        <TooltipTrigger render={<Button variant="ghost" size="icon-sm" className="ml-auto size-7 text-muted-foreground hover:bg-sidebar-accent hover:text-foreground" onClick={() => toggleSidebar(false)} aria-label="Скрыть боковую панель" />}>
          <PanelLeft />
        </TooltipTrigger>
        <TooltipContent>Скрыть панель</TooltipContent>
      </Tooltip>}
    </div>
    <div className="shrink-0 space-y-px px-2 pt-1">
      <button type="button" className={cn(ITEM, "disabled:opacity-50")} disabled={!ready} onClick={() => runSidebarAction(onReset)}>
        <SquarePen className={ICON} /><span className="flex-1 text-left">Новый сценарий</span><Shortcut keys={["mod", "shift", "O"]} className="ml-auto" />
      </button>
      <button type="button" className={cn(ITEM, "disabled:opacity-50")} disabled={!ready} onClick={() => runSidebarAction(onFind)}>
        <Search className={ICON} /><span className="flex-1 text-left">Поиск товаров</span><Shortcut keys={["mod", "K"]} className="ml-auto" />
      </button>
    </div>
    <nav className="mt-4 shrink-0 space-y-px px-2" aria-label="Разделы стенда">
      <div className="flex h-7 items-center px-2 text-[12px] font-medium text-muted-foreground">Стенд</div>
      <a className={ITEM} href="#studio" aria-current={view === "studio" ? "page" : undefined} onClick={() => { if (!desktop) setMobileOpen(false); }}>
        <Code2 className={ICON} /> Рекомендации на сайте
      </a>
      <a className={ITEM} href="#architecture" aria-current={view === "architecture" ? "page" : undefined} onClick={() => { if (!desktop) setMobileOpen(false); }}>
        <Network className={ICON} /> Архитектура
      </a>
      <a className={ITEM} href="#benchmark" aria-current={view === "benchmark" ? "page" : undefined} onClick={() => { if (!desktop) setMobileOpen(false); }}>
        <ChartColumn className={ICON} /> Проверка на истории
      </a>
    </nav>
    <div className="min-h-0 flex-1" />
    <div className="shrink-0 border-t border-sidebar-border p-2">
      <StandStatus mode={mode} count={count} liveSearch={liveSearch} modelName={modelName} unavailable={unavailable} />
    </div>
  </div>;

  return <div className="flex h-dvh min-h-0 w-full overflow-hidden">
    {desktop ? (
      <aside className={cn("h-full shrink-0 overflow-hidden border-r border-sidebar-border bg-sidebar text-sidebar-foreground transition-[width] duration-200 ease-[cubic-bezier(0.2,0,0,1)] max-lg:hidden", !sidebarOpen && "border-r-0")}
        style={{ width: sidebarOpen ? WIDTH : 0 }} inert={!sidebarOpen}>
        <div className="h-full" style={{ width: WIDTH }}>{sidebar}</div>
      </aside>
    ) : <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
      <SheetContent side="left" showCloseButton={false} className="w-[288px]! max-w-[85vw] gap-0 border-sidebar-border bg-sidebar p-0 text-sidebar-foreground">
        <SheetTitle className="sr-only">Навигация</SheetTitle>
        {sidebar}
      </SheetContent>
    </Sheet>}
    <main className="relative flex min-w-0 flex-1 flex-col bg-background">
      {children(!sidebarOpen && (
        <Tooltip>
          <TooltipTrigger render={<Button variant="ghost" size="icon-sm" className="text-muted-foreground" onClick={() => toggleSidebar(true)} aria-label="Показать боковую панель" />}>
            {desktop ? <PanelLeft /> : <Menu />}
          </TooltipTrigger>
          <TooltipContent>Показать панель</TooltipContent>
        </Tooltip>
      ))}
    </main>
  </div>;
}
