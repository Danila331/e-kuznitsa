"use client";

import { Lock, Monitor, RotateCcw, Smartphone } from "lucide-react";
import { type ElementType, type ReactNode, useId, useState } from "react";
import { Label } from "@/components/ui/label";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

// Adapted from the Widget Studio in Danila331/mts-ai.
export function Panel({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="grid gap-3.5 border-t py-3.5 first:border-t-0">
      <h2 className="text-[14px] font-medium">{title}</h2>
      {children}
    </section>
  );
}

export function Field({
  label,
  htmlFor,
  aside,
  children,
}: {
  label: string;
  htmlFor?: string;
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="grid gap-1.5">
      <div className="flex items-baseline gap-2">
        {htmlFor ? <Label htmlFor={htmlFor} className="text-[13px]">{label}</Label> : <span className="text-[13px] font-medium">{label}</span>}
        {aside}
      </div>
      {children}
    </div>
  );
}

type SegmentOption<T extends string> = {
  value: T;
  label: string;
  icon?: ElementType;
  iconOnly?: boolean;
  disabled?: boolean;
};

export function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: readonly SegmentOption<T>[];
  onChange: (value: T) => void;
}) {
  const name = useId();

  return (
    <fieldset className="inline-flex w-fit max-w-full min-w-0 overflow-x-auto rounded-md bg-muted p-0.5">
      <legend className="sr-only">{label}</legend>
      <div className="flex">
        {options.map(({ value: option, label: optionLabel, icon: Icon, iconOnly, disabled }) => (
          <label key={option} className="shrink-0" title={iconOnly ? optionLabel : undefined}>
            <input
              type="radio"
              name={name}
              value={option}
              checked={value === option}
              disabled={disabled}
              onChange={() => onChange(option)}
              className="peer sr-only"
            />
            <span className="flex h-7 cursor-pointer items-center gap-1.5 rounded-[5px] px-2.5 text-[13px] font-medium text-muted-foreground transition-colors hover:text-foreground peer-checked:bg-background peer-checked:text-foreground peer-checked:shadow-[0_1px_2px_rgb(0_0_0/0.08)] peer-focus-visible:ring-2 peer-focus-visible:ring-inset peer-focus-visible:ring-ring peer-disabled:cursor-default peer-disabled:opacity-40 dark:peer-checked:bg-accent">
              {Icon && <Icon className="size-3.5" aria-hidden="true" />}
              <span className={iconOnly ? "sr-only" : undefined}>{optionLabel}</span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

const devices = [
  { value: "desktop", label: "Компьютер", icon: Monitor, iconOnly: true },
  { value: "phone", label: "Телефон", icon: Smartphone, iconOnly: true },
] as const;

export function BrowserFrame({
  title = "Превью",
  address,
  children,
  onReload,
  leading,
  action,
}: {
  title?: string;
  address: string;
  children: ReactNode;
  onReload: () => void;
  leading?: ReactNode;
  action?: ReactNode;
}) {
  const titleId = useId();
  const [device, setDevice] = useState<"desktop" | "phone">("desktop");

  return (
    <section aria-labelledby={titleId} className="min-w-0">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        {leading}
        <h2 id={titleId} className="mr-auto text-[14px] font-medium max-sm:sr-only">{title}</h2>
        <div className="ml-auto flex items-center gap-2">
          <Segmented label="Устройство" value={device} onChange={setDevice} options={devices} />
          {action}
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border bg-background dark:bg-card">
        <div className="flex h-10 items-center gap-3 border-b bg-surface px-3">
          <span className="flex shrink-0 gap-1.5" aria-hidden="true">
            <span className="size-2.5 rounded-full bg-dim" />
            <span className="size-2.5 rounded-full bg-dim" />
            <span className="size-2.5 rounded-full bg-dim" />
          </span>
          <div className="mx-auto flex h-7 w-full max-w-[380px] min-w-0 items-center justify-center gap-1.5 rounded-full border bg-background px-3 text-[12px] text-muted-foreground">
            <Lock className="size-3 shrink-0" aria-hidden="true" />
            <span className="truncate text-foreground/80">{address}</span>
          </div>
          <Tooltip>
            <TooltipTrigger render={<button type="button" onClick={onReload} aria-label="Обновить превью"
              className="flex size-7 shrink-0 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground" />}>
              <RotateCcw className="size-3.5" aria-hidden="true" />
            </TooltipTrigger>
            <TooltipContent>Обновить превью</TooltipContent>
          </Tooltip>
        </div>
        <div className="relative flex justify-center bg-muted">
          <div
            className={`preview-content @container/preview min-h-[clamp(460px,calc(100dvh-390px),760px)] w-full min-w-0 bg-white ${device === "phone" ? "preview-mobile max-w-[390px] border-x" : ""}`}
          >
            {children}
          </div>
        </div>
      </div>
    </section>
  );
}
