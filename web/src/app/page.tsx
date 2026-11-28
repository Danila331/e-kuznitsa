"use client";

import {
  ArrowDown, ArrowLeft, ArrowUpRight, Box, ChevronDown,
  Cloud, DatabaseBackup, FileText, FlaskConical, History, LayoutGrid, Link2, LoaderCircle, Mail,
  Network, Package, RotateCcw, Search, ShieldCheck, ShoppingBag, SlidersHorizontal, Sparkles, Terminal, X,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { BrowserFrame, Field, Panel, Segmented } from "../components/studio-chrome";

type Audience = "b2b" | "b2c";
type Algorithm = "sirius" | "copurchase" | "popularity";
type Limit = "1" | "2" | "3";
type Product = { id: string; name: string; category: string; article?: string };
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
type Settings = { audience: Audience; history: string[]; algorithm: Algorithm; limit: Limit; topic: string };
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
    algorithm: "sirius", limit: "3", topic: "auto",
  };
}

function Select({ id, value, onChange, children, label }: {
  id: string; value: string; onChange: (value: string) => void; children: ReactNode; label?: string;
}) {
  return <div className="select-wrap">
    <select id={id} value={value} onChange={(event) => onChange(event.target.value)} aria-label={label}>{children}</select>
    <ChevronDown size={15} aria-hidden />
  </div>;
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
  const [productQuery, setProductQuery] = useState("");
  const [selectedItem, setSelectedItem] = useState<Item | null>(null);
  const [tab, setTab] = useState<"overview" | "products">("overview");
  const [saved, setSaved] = useState(false);
  const [trace, setTrace] = useState<string[]>([]);
  const [mobileSettingsOpen, setMobileSettingsOpen] = useState(false);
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
      if (data.mode === "local-sirius") return;
      setApplied(starting);
      setBusy(true);
      const initial = await api<Result>("/api/recommend", "POST", { ...starting, limit: Number(starting.limit) });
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
      const data = await api<Result>("/api/recommend", "POST", { ...next, limit: Number(next.limit) });
      setResult(data);
      setTrace(data.trace);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Не удалось запустить подбор.");
    } finally {
      setBusy(false);
    }
  }

  async function search() {
    if (!applied || searching) return;
    const attempt = ++searchAttempt.current;
    setSearching(true);
    setSearchNotice("");
    setError("");
    try {
      const job = await api<{ id: string }>("/api/search", "POST", { ...applied, limit: Number(applied.limit) });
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
  const dirty = Boolean(settings && applied && JSON.stringify(settings) !== JSON.stringify(applied));
  const matching = products.filter((product) => !settings?.history.includes(product.id) &&
    `${product.name} ${product.id} ${product.article ?? ""} ${product.category}`.toLowerCase().includes(productQuery.trim().toLowerCase()));
  const algorithms = bootstrap?.algorithms ?? ["sirius", "copurchase", "popularity"] as Algorithm[];
  const account = shown?.audience === "b2c" ? "Частный покупатель" : "Покупатель для бизнеса";
  const canSearch = Boolean(local && bootstrap?.liveSearch && result && !items.length && result.status !== "error" && !dirty);
  const pending = busy || searching;

  function chooseScenario(id: string, audience?: Audience) {
    const scenario = scenarios.find((entry) => entry.id === id);
    setScenarioId(scenario?.id ?? "");
    setProductQuery("");
    setSettings((previous) => previous && ({
      ...previous,
      audience: scenario?.audience ?? audience ?? previous.audience,
      history: scenario?.history ?? previous.history,
      topic: "auto",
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
    setProductQuery("");
    void run(next);
  }

  return <>
    <header className="app-header">
      <div className="app-header-inner">
        <div className="app-brand"><span className="brand-mark"><Sparkles size={18} strokeWidth={1.8} /></span><strong>Sirius</strong></div>
        <span className="header-divider" aria-hidden />
        <span className="header-section">Студия рекомендаций</span>
        <a className="architecture-link" href="/architecture.svg" target="_blank" rel="noreferrer"><Network size={15} aria-hidden /> Архитектура <ArrowUpRight size={13} aria-hidden /></a>
      </div>
    </header>

    <main className="studio">
      <div className="studio-heading">
        <div>
          <h1>Рекомендации в личном кабинете</h1>
          <p>Настройте сценарий и проверьте, какие товары увидит покупатель Softline.</p>
        </div>
        <span className={`mode-pill ${local ? "mode-local" : ""}`}>
          {local ? <Cloud size={15} aria-hidden /> : <FlaskConical size={15} aria-hidden />}
          {local ? "Локальный Sirius" : "Демонстрационные данные"}
        </span>
      </div>

      <button type="button" className="mobile-settings-toggle" aria-expanded={mobileSettingsOpen} aria-controls="studio-settings"
        onClick={() => setMobileSettingsOpen((open) => !open)}>
        <SlidersHorizontal size={16} aria-hidden /> <span>Параметры подбора</span> <ChevronDown size={15} aria-hidden />
      </button>
      <div className="studio-grid">
        <aside id="studio-settings" className={`settings${mobileSettingsOpen ? " settings-open" : ""}`} aria-label="Настройки подбора">
          <div className="settings-header"><h2>Параметры подбора</h2><button type="button" className="icon-action" onClick={reset} disabled={!settings || pending} title="Сбросить параметры" aria-label="Сбросить параметры"><RotateCcw size={15} /></button></div>
          {!settings ? <div role={error ? "alert" : "status"} className="settings-card loading-card">
            {error || "Загружаю сценарии…"}
            {error && <button type="button" className="underlined" onClick={() => window.location.reload()}>Повторить</button>}
          </div> : <form onSubmit={(event) => { event.preventDefault(); void run(settings); }} className="settings-panes">
            <button className="run-button" disabled={pending || (local && settings.history.length !== 1)} type="submit">
              {busy ? <LoaderCircle className="spin" size={17} /> : <Sparkles size={16} aria-hidden />}
              {busy ? "Подбираю товары…" : "Запустить подбор"}
            </button>
            {dirty && <p className="field-help pending-settings" role="status">Запустите подбор, чтобы применить новые настройки.</p>}
            <div className="settings-card">
              <Panel title="Профиль клиента">
                <Field label="Аудитория">
                  <Segmented label="Аудитория" value={settings.audience}
                    options={[{ value: "b2b", label: "B2B · Компания" }, { value: "b2c", label: "B2C · Частное лицо" }]}
                    onChange={(audience) => {
                      if (audience !== settings.audience) chooseScenario(scenarios.find((entry) => entry.audience === audience)?.id ?? "", audience);
                    }} />
                </Field>
                {scenarios.some((entry) => entry.audience === settings.audience) && <Field label="Сценарий" htmlFor="scenario">
                  <Select id="scenario" value={scenarioId} onChange={chooseScenario}>
                    <option value="" disabled>Свои настройки</option>
                    {scenarios.filter((entry) => entry.audience === settings.audience).map((entry) =>
                      <option key={entry.id} value={entry.id}>{entry.label}</option>)}
                  </Select>
                </Field>}
                <Field label="История покупок" htmlFor="product-query">
                  <div className="history-chips">
                    {settings.history.map((id) => <div className="history-chip" key={id}>
                      <Package size={14} aria-hidden /><span>{productById.get(id)?.name ?? id}</span>
                      <button type="button" className="icon-action" aria-label={`Убрать ${productById.get(id)?.name ?? id}`}
                        onClick={() => editHistory(settings.history.filter((entry) => entry !== id))}><X size={13} /></button>
                    </div>)}
                    {settings.history.length === 0 && <span className="field-help">История пуста</span>}
                  </div>
                  <div className="search-field"><Search size={15} aria-hidden />
                    <input id="product-query" placeholder="Название или артикул" value={productQuery} onChange={(event) => setProductQuery(event.target.value)} />
                  </div>
                  <div className="history-add">
                    <Select id="product-choice" label={local ? "Выбрать товар" : "Добавить товар"} value="" onChange={(id) => {
                      if (!local && settings.history.length >= 20) return;
                      editHistory(local ? [id] : [...settings.history, id]);
                      setProductQuery("");
                    }}>
                      <option value="" disabled>{matching.length ? local ? "Выбрать товар" : "Добавить товар" : "Совпадений нет"}</option>
                      {matching.map((product) => <option key={product.id} value={product.id}>{product.name}</option>)}
                    </Select>
                  </div>
                  {local && <p className="field-help">Один точный артикул за запуск.</p>}
                </Field>
              </Panel>
              <Panel title="Настройки выдачи">
                <Field label="Алгоритм" htmlFor="algorithm">
                  <Select id="algorithm" value={settings.algorithm}
                    onChange={(algorithm) => setSettings({ ...settings, algorithm: algorithm as Algorithm, topic: "auto" })}>
                    {algorithms.map((key) => <option value={key} key={key}>{methods[key].label}</option>)}
                  </Select>
                  <p className="field-help">{methods[settings.algorithm].description}</p>
                </Field>
                {settings.algorithm === "sirius" && bootstrap && <Field label="Направление" htmlFor="topic">
                  <Select id="topic" value={settings.topic} onChange={(topic) => setSettings({ ...settings, topic })}>
                    {bootstrap.topics.map((topic) => <option value={topic.id} key={topic.id}>{topic.label}</option>)}
                  </Select>
                </Field>}
                <Field label="Лимит карточек">
                  <Segmented label="Лимит карточек" value={settings.limit}
                    options={[{ value: "1", label: "1" }, { value: "2", label: "2" }, { value: "3", label: "3" }]}
                    onChange={(limit) => setSettings({ ...settings, limit })} />
                </Field>
              </Panel>
            </div>
          </form>}
        </aside>

        <div className="preview-column">
          <BrowserFrame title="Предпросмотр кабинета" address="store.softline.ru / Личный кабинет" onReload={() => { if (settings) void run(settings); }}>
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
    </main>
    <ReasonDialog item={selectedItem} onClose={() => setSelectedItem(null)} />
  </>;
}
