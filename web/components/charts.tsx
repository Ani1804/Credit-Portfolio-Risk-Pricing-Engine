"use client";
import * as React from "react";

/** Series colours come from CSS tokens so light and dark both validate. */
export const C = {
  accent: "var(--chart-1)",
  second: "var(--chart-2)",
  neutral: "var(--chart-3)",
  loss: "var(--loss)",
  gain: "var(--gain)",
  grid: "var(--grid)",
  stress: ["var(--stress-1)", "var(--stress-2)", "var(--stress-3)"],
};

export const axisProps = {
  tickLine: false as const,
  axisLine: { stroke: "var(--strong)" },
  tick: { fill: "var(--muted-foreground)", fontSize: 12 },
};

export function Legend({ items }: { items: { label: string; color: string; dashed?: boolean }[] }) {
  return (
    <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted-foreground" aria-label="Legend">
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-1.5">
          <span aria-hidden className="inline-block h-0.5 w-4 rounded-full" style={{ background: i.dashed ? `repeating-linear-gradient(90deg, ${i.color} 0 4px, transparent 4px 7px)` : i.color, height: i.dashed ? 2 : 8, width: 14 }} />
          {i.label}
        </li>
      ))}
    </ul>
  );
}

interface TipProps {
  active?: boolean;
  payload?: { name?: string; value?: number | string; color?: string; dataKey?: string | number; payload?: Record<string, unknown> }[];
  label?: string | number;
  format?: (v: number, name: string) => string;
  title?: (label: string | number) => string;
}

export function ChartTooltip({ active, payload, label, format, title }: TipProps) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-md border border-strong bg-card px-2.5 py-2 text-[13px] shadow-sm">
      {label !== undefined && <div className="mb-1 font-medium text-foreground">{title ? title(label) : String(label)}</div>}
      {payload.map((p, i) => (
        <div key={i} className="flex items-center justify-between gap-4 text-muted-foreground">
          <span className="flex items-center gap-1.5"><span aria-hidden className="inline-block h-2 w-2 rounded-sm" style={{ background: p.color }} />{p.name}</span>
          <span className="font-medium text-foreground tabular-nums">{typeof p.value === "number" ? (format ? format(p.value, String(p.name)) : p.value.toLocaleString()) : p.value}</span>
        </div>
      ))}
    </div>
  );
}
