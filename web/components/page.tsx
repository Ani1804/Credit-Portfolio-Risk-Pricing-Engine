"use client";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Skeleton } from "@/components/ui/skeleton";
import type { DataState } from "@/lib/use-data";
import { cn } from "@/lib/utils";

export function PageHeader({ title, description }: { title: string; description: string }) {
  const path = usePathname().replace(/\/$/, "").slice(1);
  return (
    <header className="mb-8 max-w-2xl">
      <div className="mb-2 text-[13px] text-faint">credit-risk{path ? ` / ${path}` : ""}</div>
      <h1 className="text-xl font-semibold tracking-[-0.02em]">{title}</h1>
      <p className="mt-2 text-sm text-muted-foreground">{description}</p>
    </header>
  );
}

interface Meta { _mock: boolean; _dev_sample: boolean; note: string }

/** Plain notice whenever the data on screen is not the final full-data run. */
export function SampleNotice({ meta }: { meta: Meta }) {
  if (!meta._mock && !meta._dev_sample) return null;
  return (
    <p role="note" className="mb-8 max-w-2xl border-l-2 border-brand pl-3 text-[13px] text-muted-foreground">
      <span className="font-semibold text-foreground">{meta._mock ? "Synthetic data. " : "Development sample. "}</span>
      {meta._mock ? "These figures come from a generated dataset used for testing, not from Lending Club loans." : "These figures come from a random 15% sample of the loans while the full run is pending; rates are indicative."}
    </p>
  );
}

export function Method({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <Collapsible open={open} onOpenChange={setOpen} className="mt-12 border-t border-border">
      <CollapsibleTrigger className="group flex w-full items-center justify-between py-3 text-left text-sm font-medium">
        <span className="link">Method</span>
        <span aria-hidden className="text-faint transition-transform group-data-[state=open]:rotate-90">&gt;</span>
      </CollapsibleTrigger>
      <CollapsibleContent className="pb-2 text-sm text-muted-foreground [&_p]:max-w-2xl [&_p+p]:mt-3">{children}</CollapsibleContent>
    </Collapsible>
  );
}

export function KpiRow({ children }: { children: React.ReactNode }) {
  return <div className="mb-10 grid grid-cols-2 gap-x-6 gap-y-7 lg:grid-cols-3 xl:grid-cols-6 [&>*]:min-w-0">{children}</div>;
}

export function Kpi({ label, value, context, tone }: { label: string; value: string; context?: string; tone?: "gain" | "loss" }) {
  return (
    <div className="border-t border-foreground pt-3">
      <div className="text-[13px] leading-snug text-muted-foreground">{label}</div>
      <div className={cn("mt-2 text-2xl font-semibold leading-none tracking-[-0.03em] tabular-nums", tone === "gain" && "text-gain", tone === "loss" && "text-loss")}>{value}</div>
      {context && <div className="mt-2 text-[13px] leading-snug text-muted-foreground">{context}</div>}
    </div>
  );
}

export function ChartCard({ title, description, children, className, footer }: {
  title: string; description?: string; children: React.ReactNode; className?: string; footer?: React.ReactNode;
}) {
  return (
    <section className={cn("min-w-0 border-t border-border pt-4", className)}>
      <h3 className="max-w-prose text-sm font-semibold leading-snug">{title}</h3>
      {description && <p className="mt-1 text-[13px] text-muted-foreground">{description}</p>}
      <div className="mt-4">{children}</div>
      {footer && <div className="mt-3 text-[13px] text-muted-foreground">{footer}</div>}
    </section>
  );
}

function PageSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading data">
      <div className="mb-10 grid grid-cols-2 gap-x-6 gap-y-7 lg:grid-cols-3 xl:grid-cols-6">
        {Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-20 rounded-sm" />)}
      </div>
      <div className="grid gap-8 lg:grid-cols-2"><Skeleton className="h-72 rounded-sm" /><Skeleton className="h-72 rounded-sm" /></div>
    </div>
  );
}

/** Skeleton while loading, an error panel on failure, and the content once the validated data is ready. */
export function DataBoundary<T extends Meta>({ state, children }: { state: DataState<T>; children: (data: T) => React.ReactNode }) {
  if (state.status === "loading") return <PageSkeleton />;
  if (state.status === "error") {
    return (
      <div role="alert" className="max-w-xl border border-loss px-4 py-3 text-sm">
        <div className="font-semibold text-loss">This page could not load its data.</div>
        <div className="mt-1 text-[13px] text-muted-foreground">{state.error}</div>
        <button type="button" className="link mt-2 text-[13px]" onClick={() => window.location.reload()}>Reload</button>
      </div>
    );
  }
  return (<><SampleNotice meta={state.data} />{children(state.data)}</>);
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="border border-dashed border-strong px-4 py-8 text-center text-sm text-muted-foreground">{children}</div>;
}
