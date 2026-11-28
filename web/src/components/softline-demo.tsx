"use client";

import { ArrowUpRight, Bookmark, Check, Copy, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { buildSoftlineBookmarklet, softlineAccountUrl, type SoftlineDemoCard } from "@/lib/softline-demo";

export function SoftlineDemo({ cards }: { cards: SoftlineDemoCard[] }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [renderer, setRenderer] = useState("");
  const [feedback, setFeedback] = useState("");
  const bookmarklet = renderer ? buildSoftlineBookmarklet(renderer, cards) : "";

  useEffect(() => {
    if (!open) return;
    if (dialog.current && !dialog.current.open) dialog.current.showModal();
    if (renderer) return;
    const request = new AbortController();
    fetch("/softline-demo-bookmark.js", { signal: request.signal })
      .then((response) => {
        if (!response.ok) throw new Error("Файл закладки недоступен");
        return response.text();
      })
      .then(setRenderer)
      .catch(() => { if (!request.signal.aborted) setFeedback("Не удалось загрузить закладку. Закройте окно и откройте его снова."); });
    return () => request.abort();
  }, [open, renderer]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(bookmarklet);
      setFeedback("Адрес закладки скопирован.");
    } catch {
      setFeedback("Скопируйте адрес из поля вручную.");
    }
  }

  return <>
    <Button type="button" size="sm" variant="outline" className="ml-auto" disabled={cards.length === 0}
      onClick={() => { setFeedback(""); setOpen(true); }}>
      <Bookmark /> На сайте Softline
    </Button>
    {open && <dialog ref={dialog} className="fixed inset-0 m-auto w-[min(480px,calc(100%-24px))] max-h-[calc(100%-24px)] overflow-y-auto rounded-xl border bg-popover p-5 text-popover-foreground shadow-[var(--shadow-pop)] backdrop:bg-black/35"
      aria-labelledby="softline-demo-heading" onClose={() => setOpen(false)} onClick={(event) => { if (event.target === event.currentTarget) dialog.current?.close(); }}>
      <div className="grid gap-4">
        <div className="flex items-start justify-between gap-2">
          <h2 id="softline-demo-heading" className="text-[18px] font-semibold">Подборка в оригинальном кабинете</h2>
          <Button type="button" size="icon-xs" variant="ghost" aria-label="Закрыть" onClick={() => dialog.current?.close()}><X /></Button>
        </div>
        <ol className="list-decimal space-y-2 pl-5 text-[14px] leading-relaxed">
          <li>Создайте закладку «Sirius» в браузере и вставьте скопированный адрес в поле URL.</li>
          <li>Откройте главную настоящего кабинета Softline и нажмите закладку. Текущая подборка появится отдельным блоком.</li>
        </ol>
        {bookmarklet && <label className="grid gap-1.5 text-[13px] font-medium">Адрес закладки
          <input readOnly value={bookmarklet} onFocus={(event) => event.currentTarget.select()}
            className="h-9 min-w-0 rounded-lg border border-input bg-field px-2 font-mono text-[11px] text-muted-foreground" />
        </label>}
        {feedback && <p className="text-[13px] text-muted-foreground" role="status">{feedback}</p>}
        <div className="flex flex-wrap gap-2">
          <Button type="button" size="sm" disabled={!bookmarklet} onClick={() => void copy()}>
            {feedback === "Адрес закладки скопирован." ? <Check /> : <Copy />} Скопировать адрес
          </Button>
          <Button size="sm" variant="outline" nativeButton={false}
            render={<a href={softlineAccountUrl} target="_blank" rel="noopener noreferrer" />}>
            Открыть кабинет <ArrowUpRight />
          </Button>
        </div>
      </div>
    </dialog>}
  </>;
}
