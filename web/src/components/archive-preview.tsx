"use client";

import { useEffect, useState, type ReactNode, type SyntheticEvent } from "react";
import { createPortal } from "react-dom";

export type ArchivedPage = { title: string; src: string };

const recommendationsId = "sirius-archive-recommendations";
const recommendationsHeadings = new Set([
  "вам может подойти",
  "рекомендуемые товары",
  "с этим товаром покупают",
  "с этим покупают",
]);

export function ArchivePreview({ page, children }: { page: ArchivedPage; children: ReactNode }) {
  const [mount, setMount] = useState<HTMLElement | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!mount) return;
    const openProduct = (event: MouseEvent) => {
      const target = event.target as Element | null;
      const link = target?.closest?.("a[href]") as HTMLAnchorElement | null;
      if (!link || !mount.contains(link)) return;
      event.preventDefault();
      if (link.protocol === "https:") window.open(link.href, "_blank", "noopener,noreferrer");
    };
    mount.addEventListener("click", openProduct);
    return () => mount.removeEventListener("click", openProduct);
  }, [mount]);

  function loaded(event: SyntheticEvent<HTMLIFrameElement>) {
    const document = event.currentTarget.contentDocument;
    if (!document?.body || document.contentType !== "text/html") {
      setMount(null);
      setFailed(true);
      return;
    }

    const stylesheet = document.createElement("link");
    stylesheet.rel = "stylesheet";
    stylesheet.href = "/archive-recommendations.css";
    document.head.append(stylesheet);

    const slot = document.createElement("div");
    slot.id = recommendationsId;
    const heading = [...document.querySelectorAll<HTMLElement>("h2,h3,h4,[role=heading],span,strong")].find((element) =>
      element.childElementCount === 0 && recommendationsHeadings.has(element.textContent.trim().toLocaleLowerCase("ru")),
    );
    const anchor = heading ?? document.querySelector("h1");
    if (anchor) anchor.after(slot);
    else (document.querySelector("main,[role=main]") ?? document.body).prepend(slot);
    setFailed(false);
    setMount(slot);
  }

  return <div className="archive-preview">
    <iframe title={`Из ZIP · ${page.title}`} src={page.src} sandbox="allow-same-origin" onLoad={loaded} />
    {failed && <p role="alert">Не удалось отобразить сохранённую страницу.</p>}
    {mount && createPortal(children, mount)}
  </div>;
}
