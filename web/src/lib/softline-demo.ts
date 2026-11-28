export const softlineAccountUrl = "https://lk.softline.ru/";

export type SoftlineDemoCard = {
  name: string;
  reason: string;
  relation?: string;
  sourceName?: string;
  evidence?: string;
  productUrl?: string;
  sourceUrl?: string;
};

export function buildSoftlineBookmarklet(renderer: string, cards: SoftlineDemoCard[]) {
  const payload = cards.slice(0, 3).map(({ name, reason, relation, sourceName, evidence, productUrl, sourceUrl }) => ({
    name: name.slice(0, 350),
    reason: reason.slice(0, 600),
    relation: relation?.slice(0, 110),
    sourceName: sourceName?.slice(0, 200),
    evidence: evidence?.slice(0, 650),
    productUrl: productUrl?.slice(0, 1000),
    sourceUrl: sourceUrl?.slice(0, 1000),
  }));
  const script = `if(location.origin==="https://lk.softline.ru"||location.origin==="https://store.softline.ru"){void (${renderer})(${JSON.stringify(payload)})}else{alert("Откройте личный кабинет Softline и нажмите закладку ещё раз.")}`;
  return `javascript:${encodeURIComponent(script)}`;
}
