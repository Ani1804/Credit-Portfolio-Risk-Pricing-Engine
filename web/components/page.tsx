"use client";
import * as Collapsible from "@radix-ui/react-collapsible";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { DataState } from "@/lib/use-data";
import { cn } from "@/lib/utils";

export function PageHeader({ title, description }: { title: string; description: string }) {
  return (
    <div className="mb-6 max-w-3xl">
      <h1 className="text-xl font-semibold tracking-[-0.015em]">{title}</h1>
      <p className="mt-1 text-sm text-muted">{description}</p>
    </div>
  );
}

interface Meta { _mock: boolean; _dev_sample: boolean; note: string }

/** Visible notice whenever the data on screen is not the final full-data run. */
export function SampleNotice({ meta }: { meta: Meta }) {
  if (!meta._mock && !meta._dev_sample) return null;
  return (
    <div role="note" className="mb-5 flex items-start gap-2 rounded-md border border-border bg-warn-soft px-3 py-2 text-xs text-warn">
      <Badge tone="warn" className="shrink-0">{meta._mock ? "Synthetic data" : "Development sample"}</Badge>
      <span>
        {meta._mock
          ? "These figures come from a generated dataset used for testing, not from Lending Club loans."
          : "These figures come from a random 15% sample of the loans, used while the full run is pending. Rates are indicative."}
      </span>
    </div>
  );
}

export function Method({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <Collapsible.Root open={open} onOpenChange={setOpen} className="mt-8 rounded-lg border border-border bg-card">
      <Collapsible.Trigger className="flex w-full items-center justify-between px-4 py-3 text-left text-sm font-medium hover:bg-sunken">
        Method
        <span aria-hidden className="text-faint">{open ? "Hide" : "Show"}</span>
      </Collapsible.Trigger>
      <Collapsible.Content className="border-t border-border px-4 py-3 text-sm text-muted [&_p]:max-w-3xl [&_p+p]:mt-2">{children}</Collapsible.Content>
    </Collapsible.Root>
  );
}

export function KpiRow({ children }: { children: React.ReactNode }) {
  return <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4 xl:grid-cols-6 [&>*]:min-w-0">{children}</div>;
}

export function Kpi({ label, value, context, tone }: { label: string; value: string; context?: string; tone?: "gain" | "loss" }) {
  return (
    <div className="rounded-lg border border-border bg-card px-3.5 py-3">
      <div className="truncate text-xs text-muted">{label}</div>
      <div className={cn("mt-1 text-[1.375rem] font-semibold leading-none tracking-[-0.02em] tabular-nums", tone === "gain" && "text-gain", tone === "loss" && "text-loss")}>{value}</div>
      {context && <div className="mt-1.5 text-xs leading-snug text-faint">{context}</div>}
    </div>
  );
}

export function ChartCard({ title, description, children, className, footer }: {
  title: string; description?: string; children: React.ReactNode; className?: string; footer?: React.ReactNode;
}) {
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
      </CardHeader>
      <CardContent>{children}</CardContent>
      {footer && <div className="border-t border-border px-4 py-2.5 text-xs text-faint">{footer}</div>}
    </Card>
  );
}

function PageSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading data">
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4 xl:grid-cols-6">
        {Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-[84px]" />)}
      </div>
      <div className="grid gap-4 lg:grid-cols-2"><Skeleton className="h-72" /><Skeleton className="h-72" /></div>
    </div>
  );
}

/** Skeleton while loading, an error panel on failure, and the content once the validated data is ready. */
export function DataBoundary<T extends Meta>({ state, children }: { state: DataState<T>; children: (data: T) => React.ReactNode }) {
  if (state.status === "loading") return <PageSkeleton />;
  if (state.status === "error") {
    return (
      <div role="alert" className="rounded-lg border border-border bg-loss-soft px-4 py-3 text-sm text-loss">
        <div className="font-medium">This page could not load its data.</div>
        <div className="mt-1 text-xs opacity-90">{state.error}</div>
        <button type="button" className="mt-2 text-xs font-medium underline" onClick={() => window.location.reload()}>Reload</button>
      </div>
    );
  }
  return (<><SampleNotice meta={state.data} />{children(state.data)}</>);
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="rounded-lg border border-dashed border-strong px-4 py-8 text-center text-sm text-muted">{children}</div>;
}
