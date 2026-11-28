"use client";

import { useEffect, useState, type ReactNode } from "react";
import { cn } from "cn";

const metrics = [
  { key: "precision_at_3_pct", label: "Precision@3", description: "Совпадения с новыми покупками за контрольный период. Знаменатель — три позиции на клиента, даже при короткой выдаче." },
  { key: "fill_rate_pct", label: "Fill Rate", description: "Доля клиентов, для которых получен хотя бы один ранее не купленный товар." },
  { key: "variant_share_pct", label: "Варианты", description: "Доля попаданий в товары из уже знакомого клиенту семейства. В протоколе вариант засчитывается только при совпадении точного item_id." },
] as const;

const methods = [
  { key: "popularity", label: "Популярность" },
  { key: "copurchase", label: "Совместные покупки" },
  { key: "sirius", label: "Sirius" },
];
type BenchmarkRow = {
  cohort: string; segment: string; method: string; clients: number;
  precision_at_3_pct: number | null; fill_rate_pct: number | null; variant_share_pct: number | null;
};
type StorefrontAudit = {
  measured_at: string;
  clients: number;
  filled_before: number;
  filled_after: number;
  hits_before: number;
  hits_after: number;
};
type BenchmarkReport = { metrics: BenchmarkRow[]; storefront_audit?: StorefrontAudit };
const number = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 });
const delta = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2, signDisplay: "exceptZero" });
const date = new Intl.DateTimeFormat("ru-RU", { dateStyle: "long", timeZone: "Europe/Moscow" });

export function BenchmarkView({ navigation }: { navigation: ReactNode }) {
  const [metric, setMetric] = useState<(typeof metrics)[number]>(metrics[0]);
  const [report, setReport] = useState<BenchmarkReport>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/benchmark", { signal: controller.signal, cache: "no-store" })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Чтение отчёта не удалось.");
        setReport(data);
      }).catch((failure) => { if (!controller.signal.aborted) setError(failure.message); });
    return () => controller.abort();
  }, []);
  const rows = report?.metrics;
  const audit = report?.storefront_audit;
  const groups = rows?.filter((row) => row.method === "sirius") ?? [];
  return <section className="flex h-full min-h-0 flex-col" aria-labelledby="evaluation-title">
    <header className="flex h-12 shrink-0 items-center gap-2 border-b px-3 sm:px-4">
      {navigation}<h1 id="evaluation-title" className="text-sm font-medium">Проверка на истории</h1>
    </header>
    <main className="min-h-0 overflow-y-auto px-4 py-6 sm:px-8">
      <div className="mx-auto max-w-4xl space-y-5">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Новые покупки клиентов Softline</h2>
          <p className="mt-1 text-sm leading-relaxed text-muted-foreground">Обезличенные данные организаторов. Обучение по 31 августа 2026 года включительно. Проверка с 7 сентября по 23 ноября.</p>
        </div>
        {!rows ? <p role="status" className="text-sm text-muted-foreground">{error || "Загружаем результаты бэктеста…"}</p> : <>
        <div className="flex flex-wrap gap-1 rounded-lg border bg-surface p-1 sm:w-fit" role="group" aria-label="Метрика бэктеста">
          {metrics.map((item) => <button key={item.key} type="button" aria-pressed={item.key === metric.key}
            onClick={() => setMetric(item)} className={cn("rounded-md px-3 py-1.5 text-sm focus-visible:outline-2", item.key === metric.key ? "bg-foreground text-background" : "text-muted-foreground hover:text-foreground")}>
            {item.label}
          </button>)}
        </div>
        <p className="text-sm text-muted-foreground">{metric.description}</p>
        <div className="overflow-x-auto rounded-xl border">
          <table className="w-full min-w-[36rem] border-collapse text-sm">
            <caption className="sr-only">{metric.label} по группам A, B и сегментам</caption>
            <thead className="bg-surface text-left text-xs text-muted-foreground"><tr>
              <th scope="col" className="px-4 py-3">Группа</th><th scope="col" className="px-3 py-3">Клиенты</th>
              {methods.map((m) => <th scope="col" key={m.key} className="px-3 py-3 text-right">{m.label}</th>)}
            </tr></thead>
            <tbody>{groups.map((group) => <tr key={group.cohort + group.segment} className="border-t">
              <th scope="row" className="whitespace-nowrap px-4 py-3 text-left font-medium">{group.cohort} · {group.segment === "all" ? "все" : group.segment}</th>
              <td className="px-3 py-3 tabular-nums">{group.clients}</td>
              {methods.map((m) => {
                const row = rows.find((entry) => entry.cohort === group.cohort && entry.segment === group.segment && entry.method === m.key)!;
                const value = row[metric.key];
                return <td key={m.key} className={cn("px-3 py-3 text-right tabular-nums", m.key === "sirius" && "font-semibold")}>{value == null ? "—" : number.format(value) + " %"}</td>;
              })}
            </tr>)}</tbody>
          </table>
        </div>
        <p className="text-sm leading-relaxed text-muted-foreground">Группа A включает клиентов с историей и хотя бы одним новым товаром на проверке. Группа B входит в A и содержит клиентов с одним уникальным товаром в истории. Для каждого клиента рассчитывается один общий топ‑3.</p>
        {audit && <section aria-labelledby="storefront-audit-title" className="space-y-2 rounded-lg border p-4">
          <h3 id="storefront-audit-title" className="font-semibold">Витрина при холодном старте</h3>
          <p className="text-sm text-muted-foreground">Замер {date.format(new Date(audit.measured_at))}. Подгруппа из {audit.clients} клиентов B2B группы B с пустой выдачей совместных покупок.</p>
          <p className="text-sm"><strong>{audit.filled_before}/{audit.clients} → {audit.filled_after}/{audit.clients} клиентов с карточками</strong> после веб-поиска ({delta.format(100 * (audit.filled_after - audit.filled_before) / audit.clients)} п. п.).</p>
          <p className="text-sm">Точные попадания до и после поиска — {audit.hits_before} → {audit.hits_after} из {3 * audit.clients} позиций.</p>
          <p className="text-sm text-muted-foreground">Замер использует более поздний снимок витрины. Покрытие визитов в личном кабинете и конверсия требуют отдельного измерения.</p>
        </section>}
        <aside aria-label="Ограничения оценки" className="space-y-1 text-sm leading-relaxed text-muted-foreground">
          <p>Бэктест оценивает точные совпадения по item_id до проверки карточек. Для витрины используется более поздний снимок каталога и наличия. Веб-поиск в бэктест не входит.</p>
          <p>Профили клиентов в выгрузке не имеют истории изменений. Признаки B2B, в том числе отрасль и сегмент, могли обновиться после отсечки.</p>
        </aside></>}
      </div>
    </main>
  </section>;
}
