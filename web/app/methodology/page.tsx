"use client";
import { useEffect, useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { PageHeader } from "@/components/page";
import { BASE } from "@/lib/base";
import { Skeleton } from "@/components/ui/skeleton";

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

export default function MethodologyPage() {
  const [md, setMd] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    fetch(`${BASE}/data/methodology.md`).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.text(); }).then(setMd, (e: unknown) => setErr(e instanceof Error ? e.message : String(e)));
  }, []);
  const toc = useMemo(() => (md ? [...md.matchAll(/^## (.+)$/gm)].map((m) => m[1]) : []), [md]);
  const body = md ? md.replace(/^# .+\n/, "") : "";
  return (
    <>
      <PageHeader title="Methodology" description="The model validation report, generated from the same metric files as every number in this app." />
      {err && <div role="alert" className="rounded-lg bg-muted px-4 py-3 text-sm text-loss">The report could not load: {err}</div>}
      {!md && !err && <Skeleton className="h-96" />}
      {md && (
        <div className="grid gap-8 lg:grid-cols-[14rem_minmax(0,1fr)]">
          <nav aria-label="Contents" className="lg:sticky lg:top-6 lg:self-start">
            <div className="mb-2 text-[13px] font-semibold uppercase tracking-wide text-faint">Contents</div>
            <ol className="space-y-1 text-sm">{toc.map((t) => (<li key={t}><a className="text-muted-foreground hover:text-foreground" href={`#${slug(t)}`}>{t}</a></li>))}</ol>
          </nav>
          <article className="prose-doc min-w-0 overflow-x-auto">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                img: () => null,
                h2: ({ children }) => <h2 id={slug(String(children))}>{children}</h2>,
                table: ({ children }) => <div className="overflow-x-auto"><table>{children}</table></div>,
              }}
            >
              {body}
            </ReactMarkdown>
          </article>
        </div>
      )}
    </>
  );
}
