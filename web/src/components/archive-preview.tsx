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
  "с этими товарами покупают",
]);

function focusCart(document: Document) {
  const cart = document.getElementById("cart-section");
  if (!cart || !cart.querySelector("#cart-list")) return;

  const brand = document.querySelector(".b-store-header__logo .visually-hidden")?.textContent?.trim();
  const header = document.createElement("header");
  header.className = "sirius-cart-header";
  header.textContent = brand || "Softline";
  cart.querySelectorAll<HTMLImageElement>(".b-cart-item__image-area img").forEach((image) => {
    if (!image.naturalWidth) image.closest(".b-cart-item__image-area")?.remove();
  });
  document.body.removeAttribute("style");
  document.body.className = "sirius-cart-preview";
  document.body.replaceChildren(header, cart);
}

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

    focusCart(document);
    const slot = document.createElement("div");
    slot.id = recommendationsId;
    const nativeRecommendations = document.getElementById("cross-sale-wrapper");
    if (nativeRecommendations) {
      nativeRecommendations.replaceChildren(slot);
    } else {
      const heading = [...document.querySelectorAll<HTMLElement>("h2,h3,h4,[role=heading],span,strong")].find((element) =>
        element.childElementCount === 0 && recommendationsHeadings.has(element.textContent.trim().toLocaleLowerCase("ru")),
      );
      const anchor = heading ?? document.querySelector("h1");
      if (anchor) anchor.after(slot);
      else (document.querySelector("main,[role=main]") ?? document.body).prepend(slot);
    }

    setFailed(false);
    const stylesheet = document.createElement("link");
    stylesheet.rel = "stylesheet";
    stylesheet.href = "/archive-recommendations.css";
    stylesheet.addEventListener("load", () => setMount(slot), { once: true });
    stylesheet.addEventListener("error", () => setFailed(true), { once: true });
    document.head.append(stylesheet);
  }

  return <div className="archive-preview">
    <iframe title={`Из ZIP · ${page.title}`} src={page.src} sandbox="allow-same-origin" onLoad={loaded}
      style={{ visibility: mount ? "visible" : "hidden" }} />
    {failed && <p role="alert">Не удалось отобразить сохранённую страницу.</p>}
    {mount && createPortal(children, mount)}
  </div>;
}
