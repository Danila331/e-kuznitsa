"use client";

import { Combobox } from "@base-ui/react/combobox";
import { Check, ChevronDown, Package, Search, X } from "lucide-react";
import { useState, type Ref } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export type CatalogProduct = { id: string; name: string; category: string; article?: string; display?: string; warm?: boolean };

function normalize(value: string) {
  return value.toLocaleLowerCase("ru").replaceAll("ё", "е");
}

function matches(product: CatalogProduct, query: string) {
  const text = normalize([product.id, product.name, product.display, product.article, product.category].join(" "));
  return normalize(query).trim().split(/\s+/).every((part) => text.includes(part));
}

function reference(product: CatalogProduct) {
  return product.article && product.article !== product.id ? `${product.article} · ${product.id}` : product.id;
}

export function PurchasePicker({ products, selected, single, ages, onAgeChange, inputRef, open, onOpenChange, onChange }: {
  products: CatalogProduct[]; selected: string[]; single: boolean;
  inputRef: Ref<HTMLInputElement>; open: boolean; onOpenChange: (open: boolean) => void;
  onChange: (ids: string[]) => void;
  ages?: Record<string, string>; onAgeChange: (id: string, value: string) => void;
}) {
  const [query, setQuery] = useState("");
  const matching = query.trim() ? products.filter((product) => matches(product, query)) : products;
  const chosen = selected.flatMap((id) => {
    const product = products.find((entry) => entry.id === id);
    return product ? [product] : [];
  });

  function choose(product: CatalogProduct) {
    if (selected.includes(product.id)) return;
    onChange(single ? [product.id] : [...selected, product.id]);
    setQuery("");
    onOpenChange(false);
  }

  return <div className="grid min-w-0 gap-2">
    <Combobox.Root<CatalogProduct>
      items={products} filteredItems={matching} value={null}
      itemToStringLabel={(product) => product.name} itemToStringValue={(product) => product.id}
      open={open} onOpenChange={(next) => { onOpenChange(next); if (!next) setQuery(""); }}
      openOnInputClick inputValue={query} autoHighlight
      onInputValueChange={(value, event) => {
        setQuery(value);
        if (event.reason === "input-change" || event.reason === "input-clear") onOpenChange(true);
      }}
      onValueChange={(product) => { if (product) choose(product); }}>
      <Combobox.InputGroup className="relative flex min-w-0 items-center">
        <Search className="pointer-events-none absolute left-2.5 size-4 text-muted-foreground" aria-hidden />
        <Combobox.Input id="purchase-search" ref={inputRef} placeholder="Название, SKU или артикул"
          onKeyDown={(event) => {
            if (event.key !== "Enter" || event.nativeEvent.isComposing || event.currentTarget.getAttribute("aria-activedescendant")) return;
            event.preventDefault();
            const options = matching.filter((product) => !selected.includes(product.id));
            if (open && options.length === 1) choose(options[0]);
          }}
          render={<Input className="h-9 pr-8 pl-8 text-[13px] md:text-[13px]" />} />
        <Combobox.Trigger
          type="button" className="absolute right-1 flex size-7 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
          aria-label="Открыть каталог"><ChevronDown className="size-4" aria-hidden />
        </Combobox.Trigger>
      </Combobox.InputGroup>
      <Combobox.Portal>
        <Combobox.Positioner sideOffset={5} className="z-50 w-(--anchor-width) min-w-0">
          <Combobox.Popup className="flex max-h-[min(360px,var(--available-height))] min-w-0 flex-col overflow-hidden rounded-xl bg-popover p-1.5 text-popover-foreground shadow-[var(--shadow-pop)] ring-1 ring-border outline-none">
            <div className="flex shrink-0 justify-between gap-2 px-2 py-1 text-[11px] text-muted-foreground">
              <span>Каталог</span><span className="font-mono">{matching.length} / {products.length}</span>
            </div>
            <Combobox.Empty className="px-2 py-3 text-[13px] text-muted-foreground">Совпадений нет</Combobox.Empty>
            <Combobox.List className="min-h-0 overflow-y-auto overscroll-contain">
              {(product: CatalogProduct) => {
                const alreadySelected = selected.includes(product.id);
                return <Combobox.Item key={product.id} value={product} disabled={alreadySelected}
                  className="flex cursor-default items-center gap-1.5 rounded-md px-2 py-1.5 text-[13px] leading-4 outline-none data-highlighted:bg-accent data-highlighted:text-foreground data-disabled:text-muted-foreground">
                  <span className="grid min-w-0 flex-1 gap-0.5">
                    <span className="wrap-anywhere">{product.name}</span>
                    <span className="wrap-anywhere font-mono text-[11px] text-muted-foreground">{reference(product)}</span>
                  </span>
                  {alreadySelected && <Check className="size-3.5 shrink-0" aria-label="В истории" />}
                </Combobox.Item>;
              }}
            </Combobox.List>
          </Combobox.Popup>
        </Combobox.Positioner>
      </Combobox.Portal>
    </Combobox.Root>
    {chosen.length > 0 ? <ul className="grid gap-1">
      {chosen.map((product) => <li key={product.id} className="flex min-w-0 items-start gap-2 rounded-lg border bg-surface py-2 pr-1 pl-2.5">
        <Package className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" aria-hidden />
        <div className="min-w-0 flex-1">
          <span className="block wrap-anywhere text-[13px] leading-snug">{product.name}</span>
          <span className="mt-1 block wrap-anywhere font-mono text-[11px] leading-snug text-muted-foreground">
            {reference(product)}{product.warm === undefined ? "" : product.warm ? " · в обучении" : " · новый для модели"}
          </span>
          {ages && <label className="mt-2 flex items-center gap-2 text-xs text-muted-foreground">
            <span>Недель назад</span>
            <Input aria-label={`Недель с покупки ${product.name}`} type="number" min={0} max={Number.MAX_SAFE_INTEGER}
              step={1} required className="h-7 w-20 text-xs" value={ages[product.id] ?? "26"}
              onChange={(event) => onAgeChange(product.id, event.target.value)} />
          </label>}
        </div>
        <Button type="button" variant="ghost" size="icon-xs" className="-mt-0.5 text-muted-foreground"
          aria-label={`Убрать ${product.name}`} onClick={() => onChange(selected.filter((id) => id !== product.id))}>
          <X />
        </Button>
      </li>)}
    </ul> : <p className="text-[12px] text-muted-foreground">История пуста</p>}
  </div>;
}
