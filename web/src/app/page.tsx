"use client";

import {
  ArrowDown, ArrowLeft, ArrowUpRight, Box, Check, ChevronDown, Code2, Copy, Database,
  Cloud, DatabaseBackup, FileText, Globe, LayoutGrid, Link2, LoaderCircle, Mail,
  Network, Package, RotateCcw, Search, ShieldCheck, ShoppingBag, SlidersHorizontal, Sparkles, Terminal, X,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { BrowserFrame, Field, Panel, Segmented } from "@/components/studio-chrome";
import { PurchasePicker, type CatalogProduct as Product } from "@/components/purchase-picker";
import { StudioShell } from "@/components/studio-shell";
import { Button } from "@/components/ui/button";

type Audience = "b2b" | "b2c";
type Algorithm = "sirius" | "copurchase" | "popularity";
type Limit = "1" | "2" | "3";
type Scenario = { id: string; label: string; audience: Audience; history: string[] };
type Bootstrap = {
  mode: string;
  products: Product[];
  scenarios: Scenario[];
  topics: { id: string; label: string }[];
  algorithms?: Algorithm[];
  liveSearch?: boolean;
};
type Item = Product & {
  reason: string; relation: string; sourceName: string; sourceUrl?: string;
  anchorName?: string; art?: string; license?: string; vendor?: string;
  productUrl?: string; evidence?: string;
};
type Result = {
  items: Item[]; trace: string[]; algorithm: Algorithm; mode: string; status?: string; detail?: string;
};
type Mailboxes = "" | "0" | "5" | "25";
type Settings = { audience: Audience; history: string[]; algorithm: Algorithm; limit: Limit; topic: string; mailboxes: Mailboxes };
type Job = { status: string; trace: string[]; result: Result | null };

const methods: Record<Algorithm, { label: string; description: string }> = {
  sirius: { label: "Sirius", description: "Предлагает товары с объяснимой связью с покупкой." },
  copurchase: { label: "Совместные покупки", description: "Считает частоту появления товаров в одной корзине." },
  popularity: { label: "Популярность", description: "Сортирует доступные товары по частоте покупок." },
};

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
    algorithm: "sirius", limit: "3", topic: "auto", mailboxes: "",
  };
}

function requestBody(settings: Settings, webSearch = false) {
  const { audience, history, algorithm, limit, topic, mailboxes } = settings;
  return {
    audience, history, algorithm, limit: Number(limit), topic,
    ...(webSearch && topic === "backup" ? { mailboxes } : {}),
  };
}

function RequestLine({ settings, webSearch }: { settings?: Settings; webSearch: boolean }) {
  const [copied, setCopied] = useState(false);
  const [failed, setFailed] = useState(false);
  const endpoint = webSearch ? "/api/search" : "/api/recommend";
  const payload = settings && JSON.stringify(requestBody(settings, webSearch));
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);
  useEffect(() => {
    setCopied(false);
    setFailed(false);
  }, [payload, endpoint]);

  async function copy() {
    if (!payload) return;
    const escaped = payload.replaceAll("'", "'\\''");
    try {
      await navigator.clipboard.writeText(`curl -sS --json '${escaped}' '${window.location.origin}${endpoint}'`);
      setCopied(true);
      setFailed(false);
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => setCopied(false), 1750);
    } catch {
      setFailed(true);
    }
  }

  return <div className="min-w-0">
    <div className="flex h-11 w-fit max-w-full items-center gap-4 rounded-lg bg-[#141517] pr-1.5 pl-3.5 ring-1 ring-border dark:ring-white/8">
      <code className="min-w-0 truncate font-mono text-[12px] text-white/90" title={payload}>
        <span className="text-[#ff7a8f]">curl</span> <span className="text-[#9cc4ff]">--json</span>{" "}
        <span className="text-[#a8e1b8]">{"'"}{payload ?? "{}"}{"'"}</span>{" "}
        <span className="text-white/70">{endpoint}</span>
      </code>
      <button type="button" disabled={!payload} onClick={() => void copy()}
        className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-md bg-white/10 px-2.5 text-[12px] font-medium text-white transition-colors hover:bg-white/16 disabled:opacity-50">
        {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
        {copied ? "Скопировано" : "Скопировать запрос"}
      </button>
    </div>
    {failed && <p className="mt-2 text-[12px] text-destructive" role="status">Буфер обмена недоступен.</p>}
  </div>;
}

function Summary({ bootstrap, settings }: { bootstrap?: Bootstrap; settings?: Settings }) {
  const rows = [
    { Icon: Database, label: "Каталог", value: bootstrap ? `${bootstrap.products.length} товаров` : "Загрузка…" },
    { Icon: Code2, label: "Алгоритм", value: settings ? methods[settings.algorithm].label : "—" },
    { Icon: Package, label: "Максимум карточек", value: settings?.limit ?? "—" },
    { Icon: Globe, label: "Веб-поиск", value: bootstrap ? bootstrap.liveSearch ? "Доступен" : "Выключен" : "—" },
  ];
  return <section aria-label="Как устроено" className="grid content-start self-start border-y py-2 lg:border-y-0 lg:border-l lg:py-0 lg:pl-6">
    <h2 className="flex h-8 items-center text-[12px] font-medium text-muted-foreground">Как устроено</h2>
    <dl>
      {rows.map(({ Icon, label, value }) => <div key={label} className="flex h-9 items-center gap-2.5 text-[13px]">
        <Icon className="size-4 shrink-0 text-muted-foreground" aria-hidden />
        <dt className="min-w-0 truncate">{label}</dt>
        <dd className="tnum ml-auto shrink-0 text-right text-[13px] text-muted-foreground">{value}</dd>
      </div>)}
    </dl>
  </section>;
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
      {item.sourceName && <div className="source-line"><Link2 size={15} aria-hidden />
        {sourceUrl ? <a href={sourceUrl} target="_blank" rel="noreferrer">{item.sourceName} <ArrowUpRight size={14} /></a> : <span>{item.sourceName}</span>}
      </div>}
    </div>
  </dialog>;
}

export default function Studio() {
  const [bootstrap, setBootstrap] = useState<Bootstrap>();
  const [settings, setSettings] = useState<Settings>();
  const [applied, setApplied] = useState<Settings>();
  const [scenarioId, setScenarioId] = useState("");
  const [result, setResult] = useState<Result>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [searching, setSearching] = useState(false);
  const [searchNotice, setSearchNotice] = useState("");
  const [catalogOpen, setCatalogOpen] = useState(false);
  const [selectedItem, setSelectedItem] = useState<Item | null>(null);
  const [tab, setTab] = useState<"overview" | "products">("overview");
  const [saved, setSaved] = useState(false);
  const [trace, setTrace] = useState<string[]>([]);
  const [mobileSettingsOpen, setMobileSettingsOpen] = useState(false);
  const purchaseInput = useRef<HTMLInputElement>(null);
  const jobId = useRef("");
  const searchAttempt = useRef(0);

  useEffect(() => {
    let active = true;
    api<Bootstrap>("/api/bootstrap").then(async (data) => {
      if (!active) return;
      const starting = defaults(data);
      setBootstrap(data);
      setSettings(starting);
      setScenarioId(data.scenarios[0]?.id ?? "");
      setApplied(starting);
      setBusy(true);
      const initial = await api<Result>("/api/recommend", "POST", requestBody(starting));
      if (!active) return;
      setResult(initial);
      setTrace(initial.trace);
    }).catch((failure: Error) => {
      if (active) setError(failure.message);
    }).finally(() => {
      if (active) setBusy(false);
    });
    return () => { active = false; };
  }, []);

  async function run(next: Settings) {
    if (busy || searching || (bootstrap?.mode === "local-sirius" && next.history.length !== 1)) return;
    setBusy(true);
    setMobileSettingsOpen(false);
    setTab("overview");
    setError("");
    setTrace([]);
    setSearchNotice("");
    setResult(undefined);
    setApplied(next);
    try {
      const data = await api<Result>("/api/recommend", "POST", requestBody(next));
      setResult(data);
      setTrace(data.trace);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Не удалось запустить подбор.");
    } finally {
      setBusy(false);
    }
  }

  async function search() {
    if (!settings || !canSearch || searching) return;
    const attempt = ++searchAttempt.current;
    setSearching(true);
    setSearchNotice("");
    setError("");
    try {
      const job = await api<{ id: string }>("/api/search", "POST", requestBody(settings, true));
      if (attempt !== searchAttempt.current) {
        await api("/api/cancel", "POST", job);
        return;
      }
      jobId.current = job.id;
      for (;;) {
        const update = await api<Job>(`/api/jobs/${encodeURIComponent(job.id)}`);
        if (attempt !== searchAttempt.current) return;
        setTrace(update.trace);
        if (update.status !== "running") {
          if (!update.result) throw new Error("Поиск завершился без результата.");
          setResult(update.result);
          return;
        }
        await new Promise((resolve) => setTimeout(resolve, 800));
        if (attempt !== searchAttempt.current) return;
      }
    } catch (failure) {
      if (attempt === searchAttempt.current) setError(failure instanceof Error ? failure.message : "Не удалось выполнить поиск.");
    } finally {
      if (attempt === searchAttempt.current) {
        jobId.current = "";
        setSearching(false);
      }
    }
  }

  async function cancelSearch() {
    searchAttempt.current += 1;
    setSearching(false);
    setSearchNotice("Поиск остановлен.");
    const id = jobId.current;
    jobId.current = "";
    if (id) {
      try { await api("/api/cancel", "POST", { id }); }
      catch (failure) { setError(failure instanceof Error ? failure.message : "Не удалось отменить поиск на сервере."); }
    }
  }

  const local = bootstrap?.mode === "local-sirius";
  const products = bootstrap?.products ?? [];
  const scenarios = bootstrap?.scenarios ?? [];
  const productById = new Map(products.map((product) => [product.id, product]));
  const shown = applied ?? settings;
  const history = shown?.history.map((id) => productById.get(id)).filter((product): product is Product => Boolean(product)) ?? [];
  const items = result?.items ?? [];
  const dirty = Boolean(settings && applied && JSON.stringify(requestBody(local ? { ...settings, topic: "auto" } : settings)) !==
    JSON.stringify(requestBody(local ? { ...applied, topic: "auto" } : applied)));
  const algorithms = bootstrap?.algorithms ?? ["sirius", "copurchase", "popularity"] as Algorithm[];
  const account = shown?.audience === "b2c" ? "Частный покупатель" : "Покупатель для бизнеса";
  const canSearch = Boolean(local && bootstrap?.liveSearch && result && !items.length && result.status !== "error" && !dirty);
  const pending = busy || searching;

  function chooseScenario(id: string) {
    const scenario = scenarios.find((entry) => entry.id === id);
    setScenarioId(scenario?.id ?? "");
    setCatalogOpen(false);
    setSettings((previous) => previous && ({
      ...previous,
      audience: scenario?.audience ?? previous.audience,
      history: scenario?.history ?? previous.history,
      topic: "auto",
      mailboxes: "",
    }));
  }

  function editHistory(ids: string[]) {
    setScenarioId("");
    setSettings((previous) => previous && ({ ...previous, history: ids }));
  }

  function reset() {
    if (!bootstrap || pending) return;
    const next = defaults(bootstrap);
    setSettings(next);
    setScenarioId(scenarios[0]?.id ?? "");
    setCatalogOpen(false);
    void run(next);
  }

  function findProduct() {
    setMobileSettingsOpen(true);
    setCatalogOpen(true);
    requestAnimationFrame(() => {
      purchaseInput.current?.scrollIntoView({ block: "center" });
      purchaseInput.current?.focus({ preventScroll: true });
    });
  }

  return <StudioShell mode={bootstrap?.mode} count={products.length} liveSearch={bootstrap?.liveSearch} unavailable={Boolean(error)}
    ready={Boolean(settings)} onReset={reset} onFind={findProduct}
    action={<Button size="sm" type="submit" form="studio-form" disabled={!settings || pending || (local && settings.history.length !== 1)}>
      {busy ? <LoaderCircle className="spin" /> : <Sparkles aria-hidden />}
      {busy ? "Подбираю товары…" : "Запустить подбор"}
    </Button>}>
    <div id="studio-top" className="mx-auto max-w-[1180px] px-5 pt-6 pb-24 sm:px-8">
      <header className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_360px] lg:gap-12">
        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-5">
          <h1 className="text-[34px] leading-[1.08] font-semibold tracking-[-0.03em] sm:text-[40px]">
            Рекомендации в кабинете
            <br />
            <span className="text-muted-foreground">Softline.</span>
          </h1>
          <p className="max-w-[560px] text-[15px] leading-relaxed text-pretty text-muted-foreground">
            Выберите покупки и настройте подбор. Справа появится тот же блок рекомендаций, который увидит покупатель в макете кабинета.
          </p>
          <RequestLine settings={settings} webSearch={canSearch} />
        </div>
        <Summary bootstrap={bootstrap} settings={settings} />
      </header>

      <button type="button" className="mt-8 flex h-9 w-full items-center gap-2 rounded-lg border px-2.5 text-[13px] font-medium lg:hidden"
        aria-expanded={mobileSettingsOpen} aria-controls="studio-settings" onClick={() => { setCatalogOpen(false); setMobileSettingsOpen((open) => !open); }}>
        <SlidersHorizontal className="size-4" aria-hidden /><span className="flex-1 text-left">Параметры подбора</span><ChevronDown className="size-4" aria-hidden />
      </button>
      <div className="grid gap-8 max-lg:mt-3 lg:mt-8 lg:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
        <aside id="studio-settings" className={`min-w-0 ${mobileSettingsOpen ? "block" : "hidden lg:block"}`} aria-label="Параметры подбора">
          {!settings ? <div role={error ? "alert" : "status"} className="grid gap-2 border-y py-4 text-muted-foreground">
            {error || "Загружаю сценарии…"}
            {error && <Button type="button" variant="outline" size="sm" className="w-fit" onClick={() => window.location.reload()}>Повторить</Button>}
          </div> : <form id="studio-form" onSubmit={(event) => { event.preventDefault(); void run(settings); }} className="grid min-w-0 content-start gap-3">
            <div className="border-y">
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
                <Field label="История покупок" htmlFor="purchase-search" aside={<span className="tnum ml-auto text-xs text-muted-foreground">{settings.history.length} выбрано</span>}>
                  <PurchasePicker products={products} selected={settings.history} local={local}
                    inputRef={purchaseInput} open={catalogOpen} onOpenChange={setCatalogOpen} onChange={editHistory} />
                </Field>
              </Panel>
              <Panel title="Параметры скрипта">
                <Field label="Алгоритм" htmlFor="algorithm">
                  <Select id="algorithm" value={settings.algorithm}
                    onChange={(algorithm) => setSettings({ ...settings, algorithm: algorithm as Algorithm, topic: "auto", mailboxes: "" })}>
                    {algorithms.map((key) => <option value={key} key={key}>{methods[key].label}</option>)}
                  </Select>
                  <p className="text-xs leading-snug text-muted-foreground">{methods[settings.algorithm].description}</p>
                </Field>
                {settings.algorithm === "sirius" && bootstrap && <Field label={local ? "Направление веб-поиска" : "Направление подбора"} htmlFor="topic">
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
              </Panel>
            </div>
            {dirty && <p className="px-1 text-xs text-muted-foreground" role="status">Запустите подбор, чтобы применить новые параметры.</p>}
            <button type="button" onClick={reset} disabled={pending}
              className="inline-flex w-fit items-center gap-1.5 px-1 text-[13px] text-muted-foreground transition-colors hover:text-foreground">
              <RotateCcw className="size-3.5" aria-hidden /> Вернуть настройки по умолчанию
            </button>
          </form>}
        </aside>

        <div id="preview" className="min-w-0 lg:sticky lg:top-4 lg:self-start">
          <BrowserFrame title="Превью" address="store.softline.ru / Личный кабинет" onReload={() => { if (settings) void run(settings); }}>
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
                    <div className="rec-heading">
                      <span className="rec-symbol"><Sparkles size={19} strokeWidth={1.8} aria-hidden /></span>
                      <div><h3 id="recommendations-title">Вам может подойти</h3>
                        <p>{applied?.algorithm === "popularity" ? "Популярные предложения для вашей аудитории." : "Подборка с пояснением к каждому товару."}</p>
                      </div>
                    </div>
                    {error && <p className="feedback feedback-error" role="alert">{error}</p>}
                    <div className="rec-results" aria-busy={pending} aria-live="polite">
                      {items.length > 0 ? <div className="offers">{items.map((item) => <ProductCard key={item.id} item={item} onWhy={() => setSelectedItem(item)} />)}</div> :
                        <div className="rec-empty">
                          <span className="empty-icon">{pending ? <LoaderCircle className="spin" size={22} /> : <Package size={22} strokeWidth={1.6} />}</span>
                          <strong>{searching ? "Ищем подтверждение в открытых источниках" : busy ? "Подбираем предложения" : result?.status === "error" ? "Поиск не завершился" : result ? "Подходящих рекомендаций пока нет" : "Подборка появится здесь"}</strong>
                          <p>{pending ? "Ход подбора можно открыть под превью." : result?.detail || (result ? "Измените направление или сравните результат с другим алгоритмом." : "Выберите сценарий и запустите подбор.")}</p>
                          {searching ? <button type="button" className="secondary-button" onClick={() => void cancelSearch()}><X size={15} /> Остановить поиск</button> :
                            canSearch && <button type="button" className="secondary-button" onClick={() => void search()}><Search size={15} /> Найти в открытых источниках</button>}
                        </div>}
                      {searchNotice && <p className="feedback" role="status">{searchNotice}</p>}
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
          <details className="trace">
            <summary><Terminal size={16} aria-hidden /><span>Ход подбора</span><span className="trace-count">{trace.length ? trace.length : pending ? "В работе" : "Ожидание"}</span><ChevronDown size={15} aria-hidden /></summary>
            {trace.length ? <ol>{trace.map((entry, index) => <li key={`${index}-${entry}`}>{entry}</li>)}</ol> :
              <p>{pending ? "Ожидаем первый этап." : "Запустите подбор, чтобы увидеть этапы расчёта."}</p>}
          </details>
        </div>
      </div>
    </div>
    <ReasonDialog item={selectedItem} onClose={() => setSelectedItem(null)} />
  </StudioShell>;
}
