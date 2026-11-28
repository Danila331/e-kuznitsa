import { Check, Circle, Globe, LoaderCircle, PackageCheck, X } from "lucide-react";
import { cn } from "cn";
import { Button } from "@/components/ui/button";

export type RunPhase = "idle" | "ranking" | "searching" | "done" | "cancelled" | "error";
export type ProtocolItem = { item_id: string; title: string };

export function RunPanel({ phase, rankTrace, protocolTop3, webTrace, searched, cardCount, error, onClose, onCancel }: {
  phase: RunPhase; rankTrace: string[]; webTrace: string[]; searched: boolean; cardCount: number; error: string;
  protocolTop3?: ProtocolItem[];
  onClose: () => void; onCancel: () => void;
}) {
  const ranking = phase === "ranking";
  const searching = phase === "searching";
  const reachedOutput = phase === "done" || phase === "cancelled" || phase === "error";
  return <section className="flex h-full min-h-0 flex-col" aria-label="Ход подбора">
    <div className="flex h-12 shrink-0 items-center gap-2 border-b px-4">
      <h2 className="text-[14px] font-medium">Ход подбора</h2>
      {(ranking || searching) && <LoaderCircle className="size-3.5 animate-spin text-muted-foreground motion-reduce:animate-none" aria-label="Подбор выполняется" />}
      <Button type="button" variant="ghost" size="icon-xs" className="-mr-1.5 ml-auto text-muted-foreground" onClick={onClose} aria-label="Закрыть ход подбора"><X /></Button>
    </div>
    <div className="min-h-0 flex-1 overflow-y-auto">
      {phase === "idle" ? <p className="px-4 py-5 text-[13px] text-muted-foreground">Запустите подбор, чтобы увидеть этапы проверки.</p> : <>
        <section className="border-b px-4 py-4">
          <h3 className="mb-2 flex items-center gap-2 text-[13px] font-medium">
            {ranking ? <LoaderCircle className="size-4 animate-spin text-muted-foreground motion-reduce:animate-none" aria-hidden />
              : rankTrace.length ? <Check className="size-4 text-muted-foreground" aria-hidden /> : <Circle className="size-4 text-muted-foreground" aria-hidden />}
            Ранжирование Sirius
          </h3>
          {rankTrace.length > 0 ? <ul className="grid gap-1.5 pl-6 text-[12px] leading-relaxed text-muted-foreground">
            {rankTrace.map((line, index) => <li key={index} className="wrap-anywhere">{line}</li>)}
          </ul> : ranking && <p className="pl-6 text-[12px] text-muted-foreground">Сравниваем историю покупок с каталогом.</p>}
          {protocolTop3 && <div className="mt-3 pl-6 text-[12px] leading-relaxed">
            <h4 className="mb-1 font-medium">Протокольный топ‑3</h4>
            {protocolTop3.length ? <ol className="grid list-decimal gap-1.5 pl-4 text-muted-foreground">
              {protocolTop3.map((item) => <li className="wrap-anywhere" key={item.item_id}>
                {item.title} <small className="block font-mono">{item.item_id}</small>
              </li>)}
            </ol> : <p className="text-muted-foreground">Нет товаров для протокольной выдачи.</p>}
          </div>}
        </section>
        {(searched || searching) && <section className="border-b px-4 py-4">
          <h3 className="mb-2 flex items-center gap-2 text-[13px] font-medium">
            <Globe className={cn("size-4", searching ? "text-brand-text" : "text-muted-foreground")} aria-hidden />
            Открытые источники
          </h3>
          {webTrace.length > 0 ? (
            <ol aria-label="Журнал веб-поиска" className="grid gap-2 pl-6 text-[12px] leading-relaxed text-muted-foreground">
              {webTrace.map((line, index) => {
                const split = line.indexOf(" · ");
                return <li key={index} className="wrap-anywhere">
                  {split >= 0 && <span className="font-medium text-foreground">{line.slice(0, split)} · </span>}
                  {split < 0 ? line : line.slice(split + 3)}
                </li>;
              })}
            </ol>
          ) : searching && <p className="pl-6 text-[12px] text-muted-foreground">Готовим запросы для проверки товарной связи.</p>}
        </section>}
        <section className="px-4 py-4" aria-live="polite">
          <h3 className="mb-1 flex items-center gap-2 text-[13px] font-medium">
            {reachedOutput ? <PackageCheck className="size-4 text-muted-foreground" aria-hidden /> : <Circle className="size-4 text-muted-foreground" aria-hidden />}
            Результат
          </h3>
          <p className="pl-6 text-[12px] leading-relaxed text-muted-foreground">
            {phase === "cancelled" ? "Веб-поиск остановлен." : phase === "error" ? error || "Подбор завершился с ошибкой."
              : phase === "done" ? `Карточек в кабинете: ${cardCount}.` : "Появится после проверки."}
          </p>
        </section>
      </>}
    </div>
    {searching && <div className="shrink-0 border-t p-3">
      <Button type="button" variant="outline" size="sm" className="w-full" onClick={onCancel}><X /> Остановить поиск</Button>
    </div>}
  </section>;
}
