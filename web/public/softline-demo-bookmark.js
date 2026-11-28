function showSiriusRecommendations(cards) {
  const hostId = "sirius-softline-demo";
  const heading = [...document.querySelectorAll("h1,h2,h3,h4,[role=heading],p,strong,span")].find((element) =>
    element.childElementCount === 0 && element.textContent.trim() === "Вам может подойти" && element.getClientRects().length,
  );
  const main = document.querySelector("main,[role=main]");
  if (location.hostname === "store.softline.ru" && !heading) {
    alert("Откройте главную личного кабинета Softline и нажмите закладку ещё раз.");
    return;
  }

  document.getElementById(hostId)?.remove();
  const host = document.createElement("section");
  host.id = hostId;
  const shadow = host.attachShadow({ mode: "closed" });

  function add(parent, tag, text, className) {
    const element = document.createElement(tag);
    if (text) element.textContent = text;
    if (className) element.className = className;
    parent.append(element);
    return element;
  }

  function addLink(parent, value, label, storefront = false) {
    if (!value) return;
    try {
      const url = new URL(value);
      if (url.protocol !== "https:" || url.username || url.password || (storefront && url.hostname !== "store.softline.ru")) return;
      const link = add(parent, "a", label);
      link.href = url.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    } catch {
      return;
    }
  }

  const style = document.createElement("style");
  style.textContent = `
    :host { display: block; margin: 20px 0; min-width: 0; scroll-margin-top: 100px; color-scheme: light; }
    * { box-sizing: border-box; }
    .panel { border: 1px solid #dbe9e4; border-radius: 14px; background: #f6fbf9; color: #1b332f; padding: 16px; font: 14px/1.45 system-ui, sans-serif; }
    .heading { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; margin-bottom: 12px; }
    .heading h2 { margin: 0; font-size: 20px; line-height: 1.2; letter-spacing: -.02em; }
    .heading p { margin: 3px 0 0; color: #4e665e; font-size: 12px; }
    button { display: grid; place-items: center; width: 32px; height: 32px; border: 1px solid #cfe2da; border-radius: 8px; background: white; color: #275b4e; font: 21px/1 system-ui, sans-serif; cursor: pointer; }
    .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 235px), 1fr)); gap: 10px; }
    article { min-width: 0; border: 1px solid #dce8e3; border-radius: 10px; background: white; padding: 13px; overflow-wrap: anywhere; }
    h3 { margin: 0 0 6px; font-size: 15px; line-height: 1.3; }
    p { margin: 0; }
    .relation { margin-bottom: 4px; color: #1d654f; font-size: 11px; font-weight: 650; }
    article p, details { color: #4e665e; font-size: 13px; }
    details { margin-top: 8px; }
    summary { width: fit-content; max-width: 100%; cursor: pointer; color: #155d49; font-weight: 600; }
    blockquote { margin: 7px 0; border-left: 2px solid #cfe2da; padding: 0 8px; }
    a { display: inline-block; margin-top: 8px; color: #155d49; font-size: 13px; font-weight: 600; text-underline-offset: 2px; }
    :focus-visible { outline: 2px solid #27846a; outline-offset: 3px; }
  `;
  shadow.append(style);

  const panel = add(shadow, "section", "", "panel");
  panel.setAttribute("aria-labelledby", "sirius-demo-title");
  const header = add(panel, "div", "", "heading");
  const titles = add(header, "div");
  const title = add(titles, "h2", "Вам может подойти");
  title.id = "sirius-demo-title";
  title.tabIndex = -1;
  add(titles, "p", "Sirius · демонстрационная подборка");
  const close = add(header, "button", "×");
  close.type = "button";
  close.setAttribute("aria-label", "Закрыть подборку Sirius");
  close.addEventListener("click", () => host.remove());

  const grid = add(panel, "div", "", "cards");
  for (const card of cards) {
    const item = add(grid, "article");
    if (card.relation) add(item, "p", card.relation, "relation");
    add(item, "h3", card.name);
    add(item, "p", card.reason);
    if (card.evidence || card.sourceUrl) {
      const details = add(item, "details");
      add(details, "summary", "Основание и источник");
      if (card.evidence) add(details, "blockquote", card.evidence);
      addLink(details, card.sourceUrl, card.sourceName || "Открыть источник");
    }
    addLink(item, card.productUrl, "Посмотреть в каталоге", true);
  }

  const anchor = heading?.closest("section,[role=region]") ?? heading?.parentElement;
  if (anchor && anchor !== main && anchor !== document.body) {
    anchor.after(host);
  } else {
    (main ?? document.body).append(host);
  }
  host.scrollIntoView({ block: "center" });
  title.focus({ preventScroll: true });
}
