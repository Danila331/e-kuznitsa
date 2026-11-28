"use client";

import {
  ArrowDown, ArrowLeft, ArrowUpRight, Box, Check, ChevronDown, Copy,
  Cloud, DatabaseBackup, FileText, LayoutGrid, Link2, LoaderCircle, Mail,
  Network, Package, PanelRight, RotateCcw, ShieldCheck, ShoppingBag, SlidersHorizontal, Sparkles, X,
} from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { BrowserFrame, Field, Panel, Segmented } from "@/components/studio-chrome";
import { PurchasePicker, type CatalogProduct as Product } from "@/components/purchase-picker";
import { StudioShell } from "@/components/studio-shell";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { BenchmarkView } from "@/components/benchmark-view";
import { ArchitectureView } from "@/components/architecture-view";
import { RunPanel, type ProtocolItem, type RunPhase } from "@/components/run-panel";
import { SoftlineDemo } from "@/components/softline-demo";
import { useMediaQuery } from "@/hooks/use-media-query";

type Audience = "b2b" | "b2c";
type Limit = "1" | "2" | "3";
type Scenario = { id: string; label: string; audience: Audience; history: string[] };
type Bootstrap = {
  mode: string;
  products: Product[];
  scenarios: Scenario[];
  topics: { id: string; label: string }[];
  liveSearch?: boolean; modelName?: string;
  multiHistory?: boolean;
};
type Item = Product & {
  reason: string; relation: string; sourceName: string; sourceUrl?: string;
  anchorName?: string; art?: string; license?: string; vendor?: string;
  productUrl?: string; evidence?: string;
  evidenceSources?: { item_id: string; name: string; later_buyers: number; shared_baskets: number; similar: boolean }[];
};
type Result = {
  items: Item[]; trace: string[]; status: "found" | "empty" | "error"; detail: string; searchId?: string;
  protocolTop3?: ProtocolItem[];
};
type Mailboxes = "" | "0" | "5" | "25";
type Settings = { audience: Audience; history: string[]; ages: Record<string, string>; limit: Limit; topic: string; mailboxes: Mailboxes; searchSku: string };
type Job = { status: string; trace: string[]; result: Result | null };

type WorkspaceView = "studio" | "architecture" | "benchmark";

function subscribeToView(listener: () => void) {
  window.addEventListener("hashchange", listener);
  return () => window.removeEventListener("hashchange", listener);
}

function readView(): WorkspaceView {
  const view = window.location.hash.slice(1);
  return view === "architecture" || view === "benchmark" ? view : "studio";
}

function initialView(): WorkspaceView {
  return "studio";
}

const artIcons = { backup: DatabaseBackup, security: ShieldCheck, mail: Mail, office: FileText, network: Network, storage: Cloud, other: Box };
type Art = keyof typeof artIcons;

function artFor(item: Item): Art {
  if (item.art && Object.hasOwn(artIcons, item.art)) return item.art as Art;
  const text = item.category?.toLowerCase() || "";
  if (/резерв|копир/.test(text)) return "backup";
  if (/безопас|защит|антивир/.test(text)) return "security";
  if (/почт/.test(text)) return "mail";
  if (/офис/.test(text)) return "office";
  if (/сет/.test(text)) return "network";
  return "other";
}

function safeLink(url?: string) {
  if (!url) return undefined;
  try {
    const link = new URL(url);
    return link.protocol === "https:" ? link.href : undefined;
  } catch {
    return undefined;
  }
}

async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    cache: "no-store",
    ...(body === undefined ? {} : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("Сервис подбора недоступен. Проверьте, запущен ли локальный сервер.");
  }
  if (!response.ok) throw new Error(typeof data.error === "string" ? data.error : "Не удалось получить ответ сервиса.");
  return data;
}

function defaults(bootstrap: Bootstrap): Settings {
  const scenario = bootstrap.scenarios[0];
  return {
    audience: scenario?.audience ?? "b2b",
    history: scenario?.history ?? (bootstrap.products[0] ? [bootstrap.products[0].id] : []),
    ages: {}, limit: "3", topic: "auto", mailboxes: "", searchSku: "",
  };
}

function requestBody(settings: Settings) {
  const { audience, history, ages, limit, topic, mailboxes, searchSku } = settings;
  const overrides = Object.fromEntries(history.flatMap((id) => {
    const text = ages[id];
    if (text === undefined || text === "26") return [];
    return [[id, text.trim() === "" ? null : Number(text)]];
  }));
  return { audience, history, algorithm: "sirius", limit: Number(limit), topic,
    ...(Object.keys(overrides).length ? { history_ages: overrides } : {}),
    ...(topic === "backup" && mailboxes ? { mailboxes } : {}), ...(searchSku ? { search_sku: searchSku } : {}) };
}

function CopyRequest({ settings }: { settings: Settings }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);

  async function copy() {
    try {
      const escaped = JSON.stringify(requestBody(settings)).replaceAll("'", "'\\''");
      await navigator.clipboard.writeText(`curl -sS --json '${escaped}' '${window.location.origin}/api/run'`);
      setState("copied");
    } catch {
      setState("failed");
    }
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => setState("idle"), 1800);
  }

  return <Tooltip>
    <TooltipTrigger render={<Button type="button" variant="ghost" size="icon-xs" className="text-muted-foreground"
      aria-label="Скопировать запрос подбора" onClick={() => void copy()} />}>
      {state === "copied" ? <Check /> : <Copy />}
    </TooltipTrigger>
    <TooltipContent>{state === "copied" ? "Запрос скопирован" : state === "failed" ? "Буфер обмена недоступен" : "Скопировать запрос curl"}</TooltipContent>
  </Tooltip>;
}

function Select({ id, value, onChange, children }: {
  id: string; value: string; onChange: (value: string) => void; children: ReactNode;
}) {
  return <span className="relative inline-flex min-w-0">
    <select id={id} value={value} onChange={(event) => onChange(event.target.value)}
      className="h-9 w-full min-w-0 appearance-none truncate rounded-lg border border-input bg-field pr-7 pl-2.5 text-[13px] outline-none transition-colors hover:border-ring/60 focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/30">
      {children}
    </select>
    <ChevronDown className="pointer-events-none absolute top-1/2 right-2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
  </span>;
}

function ProductCard({ item, onWhy }: { item: Item; onWhy: () => void }) {
  const art = artFor(item);
  const Icon = artIcons[art];
  const productUrl = safeLink(item.productUrl);
  return (
    <article className="offer">
      <div className={`offer-art art-${art}`} aria-hidden>
        <div className="art-grid" />
        <div className="art-square art-square-back" />
        <div className="art-square art-square-front"><Icon size={30} strokeWidth={1.65} /></div>
      </div>
      <div className="offer-body">
        <span className="offer-category">{item.category || "Программное обеспечение"}</span>
        <h4>{item.name}</h4>
        {item.license && <p className="offer-license">{item.license}</p>}
        <p className="offer-reason">{item.reason}</p>
        <div className="offer-actions">
          <button type="button" onClick={onWhy}>Почему это здесь <ArrowUpRight size={14} aria-hidden /></button>
          {productUrl && <a aria-label={`Открыть ${item.name} в каталоге`} href={productUrl} target="_blank" rel="noreferrer"><ShoppingBag size={15} /></a>}
        </div>
      </div>
    </article>
  );
}

function ReasonDialog({ item, onClose }: { item: Item | null; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (item && !dialog.current?.open) dialog.current?.showModal();
  }, [item]);
  if (!item) return null;
  const sourceUrl = safeLink(item.sourceUrl);
  const nodes = [
    { label: "Сигнал", text: item.anchorName || "Выбранный сегмент", Icon: Package },
    { label: "Основание", text: item.relation, Icon: Link2 },
    { label: "Рекомендация", text: item.name, Icon: Sparkles },
  ];
  return <dialog className="reason-dialog" ref={dialog} onClose={onClose} aria-labelledby="reason-title"
    onClick={(event) => { if (event.target === event.currentTarget) dialog.current?.close(); }}>
    <div className="dialog-content">
      <button className="icon-action dialog-close" type="button" aria-label="Закрыть" onClick={() => dialog.current?.close()}><X size={19} /></button>
      <div className="dialog-symbol"><Sparkles size={20} /></div>
      <h2 id="reason-title">Почему это здесь</h2>
      <p>{item.reason}</p>
      <ol className="reason-graph">
        {nodes.map(({ label, text, Icon }, index) => <li key={label}>
          <Icon size={18} aria-hidden /><div><span>{label}</span><strong>{text}</strong></div>
          {index < nodes.length - 1 && <ArrowDown className="graph-arrow" size={15} aria-hidden />}
        </li>)}
      </ol>
      {item.evidence && <blockquote className="source-quote">{item.evidence}</blockquote>}
      {Boolean(item.evidenceSources?.length) && <details className="mt-3 text-sm">
        <summary className="cursor-pointer font-medium">Основания по покупкам</summary>
        <ul className="mt-2 grid gap-2">
          {item.evidenceSources?.map((source) => <li className="wrap-anywhere" key={source.item_id}>
            <strong>{source.name}</strong>
            <span className="block text-muted-foreground">{[
              source.later_buyers ? `Купили позже · ${source.later_buyers}` : "",
              source.shared_baskets ? `Совместные корзины · ${source.shared_baskets}` : "",
              source.similar ? "Сходное название" : "",
            ].filter(Boolean).join(" · ")}</span>
          </li>)}
        </ul>
      </details>}
      {item.sourceName && <div className="source-line"><Link2 size={15} aria-hidden />
        {sourceUrl ? <a href={sourceUrl} target="_blank" rel="noreferrer">{item.sourceName} <ArrowUpRight size={14} /></a> : <span>{item.sourceName}</span>}
      </div>}
    </div>
  </dialog>;
}

export default function Studio() {
  const view = useSyncExternalStore(subscribeToView, readView, initialView);
  const desktop = useMediaQuery("(min-width: 1024px)", true);
  const docked = useMediaQuery("(min-width: 1280px)");
  const [bootstrap, setBootstrap] = useState<Bootstrap>();
  const [settings, setSettings] = useState<Settings>();
  const [applied, setApplied] = useState<Settings>();
  const [scenarioId, setScenarioId] = useState("");
  const [result, setResult] = useState<Result>();
  const [error, setError] = useState("");
  const [phase, setPhase] = useState<RunPhase>("idle");
  const [catalogOpen, setCatalogOpen] = useState(false);
  const [selectedItem, setSelectedItem] = useState<Item | null>(null);
  const [tab, setTab] = useState<"overview" | "products">("overview");
  const [rankTrace, setRankTrace] = useState<string[]>([]);
  const [webTrace, setWebTrace] = useState<string[]>([]);
  const [searched, setSearched] = useState(false);
  const [mobileSettingsOpen, setMobileSettingsOpen] = useState(false);
  const [debugOpen, setDebugOpen] = useState(false);
  const purchaseInput = useRef<HTMLInputElement>(null);
  const activeRun = useRef<{ jobId?: string } | null>(null);
  const runNumber = useRef(0);

  useEffect(() => {
    let active = true;
    api<Bootstrap>("/api/bootstrap").then(async (data) => {
      if (!active) return;
      const starting = defaults(data);
      setBootstrap(data);
      setSettings(starting);
      setScenarioId(data.scenarios[0]?.id ?? "");
      setApplied(starting);
      const run = {};
      activeRun.current = run;
      setPhase("ranking");
      try {
        const initial = await api<Result>("/api/recommend", "POST", requestBody(starting));
        if (!active || activeRun.current !== run) return;
        setResult(initial);
        setRankTrace(initial.trace);
        setPhase("done");
      } catch (failure) {
        if (!active || activeRun.current !== run) return;
        setError(failure instanceof Error ? failure.message : "Не удалось загрузить начальную подборку.");
        setPhase("error");
      } finally {
        if (activeRun.current === run) activeRun.current = null;
      }
    }).catch((failure: Error) => {
      if (active) setError(failure.message);
    });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (view !== "studio" || !catalogOpen) return;
    const frame = requestAnimationFrame(() => {
      purchaseInput.current?.scrollIntoView({ block: "nearest" });
      purchaseInput.current?.focus({ preventScroll: true });
    });
    return () => cancelAnimationFrame(frame);
  }, [catalogOpen, view]);

  const pending = phase === "ranking" || phase === "searching";
  const local = bootstrap?.mode === "local-sirius";
  const single = local && !bootstrap.multiHistory;
  const products = bootstrap?.products ?? [];
  const scenarios = bootstrap?.scenarios ?? [];
  const productById = new Map(products.map((product) => [product.id, product]));
  const shown = applied ?? settings;
  const history = shown?.history.map((id) => productById.get(id)).filter((product): product is Product => Boolean(product)) ?? [];
  const items = result?.items ?? [];
  const dirty = Boolean(settings && applied && JSON.stringify(requestBody(settings)) !== JSON.stringify(requestBody(applied)));
  const account = shown?.audience === "b2c" ? "Частный покупатель" : "Покупатель для бизнеса";

  async function run(next: Settings) {
    if (activeRun.current || (local && !next.history.length)) return;
    runNumber.current += 1;
    const current: { jobId?: string } = {};
    activeRun.current = current;
    setPhase("ranking");
    setMobileSettingsOpen(false);
    setCatalogOpen(false);
    setTab("overview");
    setError("");
    setRankTrace([]);
    setWebTrace([]);
    setSearched(false);
    setResult(undefined);
    setApplied(next);
    if (docked) setDebugOpen(true);
    try {
      const initial = await api<Result>("/api/run", "POST", requestBody(next));
      setRankTrace(initial.trace);
      setResult(initial);
      if (!initial.searchId) {
        setError(initial.status === "error" ? initial.detail : "");
        setPhase(initial.status === "error" ? "error" : "done");
        return;
      }

      current.jobId = initial.searchId;
      setSearched(true);
      setPhase("searching");
      while (activeRun.current === current) {
        const update = await api<Job>(`/api/jobs/${encodeURIComponent(current.jobId)}`);
        if (activeRun.current !== current) return;
        setWebTrace(update.trace);
        if (update.status === "finished") {
          if (!update.result) throw new Error("Поиск завершился без ответа.");
          setResult({ ...update.result, protocolTop3: initial.protocolTop3 });
          setError(update.result.status === "error" ? update.result.detail : "");
          setPhase(update.result.status === "error" ? "error" : "done");
          return;
        }
        await new Promise((resolve) => setTimeout(resolve, 750));
      }
    } catch (failure) {
      if (activeRun.current !== current) return;
      setError(failure instanceof Error ? failure.message : "Не удалось завершить подбор.");
      setPhase("error");
    } finally {
      if (activeRun.current === current) activeRun.current = null;
    }
  }

  async function cancelSearch() {
    const id = activeRun.current?.jobId;
    if (!id) return;
    const cancelledRun = runNumber.current;
    activeRun.current = null;
    setPhase("cancelled");
    try {
      await api("/api/cancel", "POST", { id });
    } catch (failure) {
      if (runNumber.current === cancelledRun) {
        setError(failure instanceof Error ? failure.message : "Не удалось остановить поиск на сервере.");
        setPhase("error");
      }
    }
  }

  function chooseScenario(id: string) {
    const scenario = scenarios.find((entry) => entry.id === id);
    if (!scenario || !settings) return;
    setScenarioId(id);
    setCatalogOpen(false);
    setSettings({ ...settings, audience: scenario.audience, history: scenario.history, ages: {}, topic: "auto", mailboxes: "", searchSku: "" });
  }

  function editHistory(ids: string[]) {
    setScenarioId("");
    setSettings((previous) => previous && ({ ...previous, history: ids,
      ages: Object.fromEntries(Object.entries(previous.ages).filter(([id]) => ids.includes(id))),
      searchSku: ids.includes(previous.searchSku) ? previous.searchSku : "" }));
  }

  function reset() {
    if (!bootstrap || pending) return;
    setSettings(defaults(bootstrap));
    setScenarioId(scenarios[0]?.id ?? "");
    setCatalogOpen(false);
    if (view !== "studio") window.location.hash = "#studio";
    if (!desktop) setMobileSettingsOpen(true);
  }

  function findProduct() {
    if (view !== "studio") window.location.hash = "#studio";
    if (!desktop) setMobileSettingsOpen(true);
    setCatalogOpen(true);
  }

  const settingsPanel = <section className="flex h-full min-h-0 flex-col bg-background" aria-labelledby="settings-title">
    <div className="flex h-12 shrink-0 items-center gap-2 border-b px-4">
      <h2 id="settings-title" className="mr-auto text-[14px] font-medium">Параметры подбора</h2>
      {settings && <CopyRequest settings={settings} />}
      <Tooltip>
        <TooltipTrigger render={<Button type="button" variant="ghost" size="icon-xs" disabled={!settings || pending} className="text-muted-foreground"
          aria-label="Вернуть параметры по умолчанию" onClick={reset} />}><RotateCcw /></TooltipTrigger>
        <TooltipContent>Вернуть параметры по умолчанию</TooltipContent>
      </Tooltip>
      {!desktop && <Button type="button" variant="ghost" size="icon-xs" className="text-muted-foreground" aria-label="Закрыть параметры"
        onClick={() => { setMobileSettingsOpen(false); setCatalogOpen(false); }}><X /></Button>}
    </div>
    {!settings ? <div role={error ? "alert" : "status"} className="grid gap-2 p-4 text-muted-foreground">
      {error || "Загружаем каталог…"}
      {error && <Button type="button" variant="outline" size="sm" className="w-fit" onClick={() => window.location.reload()}>Повторить</Button>}
    </div> : <form onSubmit={(event) => { event.preventDefault(); void run(settings); }} className="flex min-h-0 flex-1 flex-col">
      <div className="min-h-0 flex-1 overflow-y-auto px-4">
        <Panel title="Профиль клиента">
          <Field label="Аудитория">
            <Segmented label="Аудитория" value={settings.audience}
              options={[{ value: "b2b", label: "B2B · Компания" }, { value: "b2c", label: "B2C · Частное лицо" }]}
              onChange={(audience) => {
                if (audience !== settings.audience) {
                  setSettings({ ...settings, audience });
                  setScenarioId("");
                }
              }} />
          </Field>
          {scenarios.some((entry) => entry.audience === settings.audience) && <Field label="Сценарий" htmlFor="scenario">
            <Select id="scenario" value={scenarioId} onChange={chooseScenario}>
              <option value="" disabled>Свои настройки</option>
              {scenarios.filter((entry) => entry.audience === settings.audience).map((entry) =>
                <option key={entry.id} value={entry.id}>{entry.label}</option>)}
            </Select>
          </Field>}
          <Field label="История покупок" htmlFor="purchase-search" aside={local && <span className="ml-auto text-[12px] text-muted-foreground">{settings.history.length} SKU</span>}>
            <PurchasePicker products={products} selected={settings.history} single={single}
              ages={local && !single ? settings.ages : undefined}
              onAgeChange={(id, value) => {
                setScenarioId("");
                setSettings({ ...settings, ages: { ...settings.ages, [id]: value } });
              }}
              inputRef={purchaseInput} open={catalogOpen} onOpenChange={setCatalogOpen} onChange={editHistory} />
          </Field>
        </Panel>
        <Panel title="Условия подбора">
          {local && bootstrap.liveSearch && settings.history.length > 1 && <Field label="Товар для веб-поиска" htmlFor="search-sku">
            <Select id="search-sku" value={settings.searchSku} onChange={(searchSku) => setSettings({ ...settings, searchSku })}>
              <option value="">Самая недавняя покупка</option>
              {settings.history.map((sku) => <option value={sku} key={sku}>{productById.get(sku)?.display || productById.get(sku)?.name || sku}</option>)}
            </Select>
          </Field>}
          {bootstrap && <Field label={local ? "Направление веб-поиска" : "Направление подбора"} htmlFor="topic">
            <Select id="topic" value={settings.topic} onChange={(topic) => setSettings({ ...settings, topic, mailboxes: "" })}>
              {bootstrap.topics.map((topic) => <option value={topic.id} key={topic.id}>{topic.label}</option>)}
            </Select>
          </Field>}
          {local && bootstrap?.liveSearch && settings.topic === "backup" && <Field label="Количество почтовых ящиков" htmlFor="mailboxes">
            <Select id="mailboxes" value={settings.mailboxes} onChange={(mailboxes) => setSettings({ ...settings, mailboxes: mailboxes as Mailboxes })}>
              <option value="">Неизвестно</option>
              <option value="5">5 ящиков</option>
              <option value="25">25 ящиков</option>
              <option value="0">Почта не используется</option>
            </Select>
          </Field>}
          <Field label="Лимит карточек">
            <Segmented label="Лимит карточек" value={settings.limit}
              options={[{ value: "1", label: "1" }, { value: "2", label: "2" }, { value: "3", label: "3" }]}
              onChange={(limit) => setSettings({ ...settings, limit })} />
          </Field>
          <div className="grid gap-2">
            <Button type="submit" className="w-full" disabled={pending || (local && !settings.history.length)}>
              {pending ? <LoaderCircle className="spin" /> : <Sparkles aria-hidden />}
              {pending ? "Подбор выполняется…" : "Запустить подбор"}
            </Button>
            {dirty && <p className="text-[12px] text-muted-foreground" role="status">Настройки применятся при запуске.</p>}
          </div>
        </Panel>
      </div>
    </form>}
  </section>;

  const debug = <RunPanel phase={phase} rankTrace={rankTrace} protocolTop3={result?.protocolTop3} webTrace={webTrace} searched={searched}
    cardCount={items.length} error={error} onClose={() => setDebugOpen(false)} onCancel={() => void cancelSearch()} />;

  return <StudioShell mode={bootstrap?.mode} count={products.length} liveSearch={bootstrap?.liveSearch} modelName={bootstrap?.modelName} unavailable={Boolean(error)}
    ready={Boolean(settings)} onReset={reset} onFind={findProduct} view={view}>
    {(navigation) => view === "benchmark" ? <BenchmarkView navigation={navigation} /> : view === "architecture" ? <ArchitectureView navigation={navigation} /> : <div className="flex h-full min-h-0 min-w-0">
      {desktop ? <aside className="w-[296px] shrink-0 border-r 2xl:w-[320px]" aria-label="Настройки стенда">{settingsPanel}</aside> :
        <Sheet open={mobileSettingsOpen} onOpenChange={(open) => { setMobileSettingsOpen(open); if (!open) setCatalogOpen(false); }}>
          <SheetContent side="left" showCloseButton={false} className="w-[min(360px,100vw)]! max-w-none gap-0 p-0">
            <SheetTitle className="sr-only">Параметры подбора</SheetTitle>
            {settingsPanel}
          </SheetContent>
        </Sheet>}

      <div className="min-h-0 min-w-0 flex-1 overflow-y-auto p-3 sm:p-4">
        <BrowserFrame title="Превью" address="store.softline.ru / Личный кабинет"
          onReload={() => { if (applied) void run(applied); }}
          leading={<>{navigation}{!desktop && <Button type="button" size="sm" variant="outline" onClick={() => setMobileSettingsOpen(true)}>
            <SlidersHorizontal /> Параметры
          </Button>}</>}
          action={<Button type="button" size="sm" variant={debugOpen ? "secondary" : "ghost"}
            onClick={() => setDebugOpen(!debugOpen)} aria-pressed={debugOpen}>
            {pending ? <LoaderCircle className="spin" /> : <PanelRight />} Ход подбора
          </Button>}>
            <div className="account">
              <header className="account-header">
                <div className="account-brand"><span className="account-logo"><Box size={19} strokeWidth={1.8} /></span><div><strong>Softline</strong><small>Личный кабинет</small></div></div>
                <span className="account-profile"><span className="account-avatar" aria-hidden>{shown?.audience === "b2c" ? "Ч" : "Б"}</span><span>{account}</span></span>
              </header>
              <div className="account-navigation" aria-label="Разделы кабинета">
                <button type="button" aria-pressed={tab === "overview"} onClick={() => setTab("overview")}><LayoutGrid size={15} /> Обзор</button>
                <button type="button" aria-pressed={tab === "products"} onClick={() => setTab("products")}><ShoppingBag size={15} /> Мои продукты {history.length > 0 && <span>{history.length}</span>}</button>
              </div>
              <div className="account-content">
                {tab === "overview" ? <>
                  <div className="account-hero">
                    <div className="account-hero-copy">
                      <span><span aria-hidden /> Демонстрационный кабинет</span>
                      <h2>Ваши IT-решения</h2>
                      <p>Продукты, лицензии и рекомендации по вашим покупкам.</p>
                    </div>
                  </div>
                  <section aria-labelledby="recommendations-title" className="recommendations">
                    <div className="rec-heading flex-wrap">
                      <span className="rec-symbol"><Sparkles size={19} strokeWidth={1.8} aria-hidden /></span>
                      <div><h3 id="recommendations-title">Вам может подойти</h3>
                        <p>Подборка с пояснением к каждому товару.</p>
                      </div>
                      <SoftlineDemo cards={items} />
                    </div>
                    <div className="rec-results" aria-busy={pending} aria-live="polite">
                      {items.length > 0 ? <div className="offers">{items.map((item) => <ProductCard key={item.id} item={item} onWhy={() => setSelectedItem(item)} />)}</div> :
                        <div className="rec-empty">
                          <span className="empty-icon">{pending ? <LoaderCircle className="spin" size={22} /> : <Package size={22} strokeWidth={1.6} />}</span>
                          <strong>{phase === "searching" ? "Проверяем открытые источники"
                            : phase === "ranking" ? "Подбираем предложения"
                            : phase === "cancelled" ? "Веб-поиск остановлен"
                            : phase === "error" ? "Подбор не завершился"
                            : result ? "Подходящих рекомендаций пока нет" : "Подборка появится здесь"}</strong>
                          <p>{phase === "searching" ? "Ищем подтверждение товарной связи и подходящее предложение."
                            : phase === "ranking" ? "Sirius проверяет историю покупок."
                            : phase === "cancelled" ? "Можно изменить параметры и запустить подбор снова."
                            : error || result?.detail || "Выберите покупку и запустите подбор."}</p>
                        </div>}
                    </div>
                  </section>
                </> : <section className="purchased" aria-labelledby="purchased-title">
                  <button type="button" className="back-link" onClick={() => setTab("overview")}><ArrowLeft size={15} /> К обзору</button>
                  <h2 id="purchased-title">Мои продукты</h2>
                  {history.length ? <ul>{history.map((product) => <li key={product.id}>
                    <span className="rec-symbol"><Package size={18} /></span><div><strong>{product.name}</strong><span>{product.category}</span></div>
                  </li>)}</ul> : <p>В этом сценарии у покупателя нет истории.</p>}
                </section>}
              </div>
              <footer className="account-footer"><span>Предпросмотр личного кабинета</span><span>Sirius · {shown?.audience?.toUpperCase() ?? "B2B"}</span></footer>
            </div>
        </BrowserFrame>
      </div>
      {docked ? debugOpen && <aside className="w-[288px] shrink-0 border-l 2xl:w-[320px]" aria-label="Журнал подбора">{debug}</aside> :
        <Sheet open={debugOpen} onOpenChange={setDebugOpen}>
          <SheetContent side="right" showCloseButton={false} className="w-[min(420px,100vw)]! max-w-none gap-0 p-0 sm:max-w-none">
            <SheetTitle className="sr-only">Ход подбора</SheetTitle>
            {debug}
          </SheetContent>
        </Sheet>}
      <ReasonDialog item={selectedItem} onClose={() => setSelectedItem(null)} />
    </div>}
  </StudioShell>;
}
