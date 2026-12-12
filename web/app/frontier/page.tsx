"use client";
import { useState } from "react";
import { CartesianGrid, Line, LineChart, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { axisProps, C, ChartTooltip } from "@/components/charts";
import { ChartCard, DataBoundary, Kpi, KpiRow, Method, PageHeader } from "@/components/page";
import { Label } from "@/components/ui/label";
import { Slider } from "@/components/ui/slider";
import { int, pct, usd } from "@/lib/format";
import type { Frontier } from "@/lib/schemas";
import { useData } from "@/lib/use-data";

type Pt = Frontier["frontier"][number];

function Panel({ data, k, label, fmt, sel, opt, title }: { data: Pt[]; k: keyof Pt; label: string; fmt: (v: number) => string; sel: Pt; opt: Pt; title: string }) {
  const rows = data.map((p) => ({ x: p.approval_rate * 100, y: p[k] as number }));
  return (
    <ChartCard title={title}>
      <div className="h-56 w-full" role="img" aria-label={title}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 8, right: 12, bottom: 16, left: 0 }}>
            <CartesianGrid vertical={false} />
            <XAxis dataKey="x" type="number" domain={[10, 100]} ticks={[10, 25, 50, 75, 100]} {...axisProps} tickFormatter={(v: number) => `${v}%`} label={{ value: "Approval rate (%, safest first)", position: "insideBottom", offset: -10, fill: "var(--muted-foreground)", fontSize: 12 }} />
            <YAxis {...axisProps} width={68} tickFormatter={(v: number) => fmt(v)} label={{ value: label, angle: -90, position: "insideLeft", style: { textAnchor: "middle" }, offset: -4, fill: "var(--muted-foreground)", fontSize: 12 }} />
            <Tooltip content={<ChartTooltip format={(v) => fmt(v)} title={(l) => `Approve ${Number(l).toFixed(0)}%`} />} />
            <Line type="monotone" dataKey="y" name={label} stroke={C.accent} strokeWidth={2} dot={false} isAnimationActive={false} />
            <ReferenceLine x={sel.approval_rate * 100} stroke={C.second} strokeDasharray="4 3" />
            <ReferenceDot x={opt.approval_rate * 100} y={opt[k] as number} r={4} fill={C.loss} stroke="var(--card)" strokeWidth={2} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export default function FrontierPage() {
  const s = useData("frontier.json");
  const [rate, setRate] = useState<number | null>(null);
  return (
    <>
      <PageHeader title="Approval policy" description="Sort applicants from lowest to highest predicted PD and sweep how many to approve. The curves show what the 2015 book would have earned and lost at each cutoff." />
      <DataBoundary state={s}>
        {(d) => {
          const pts = d.frontier;
          const target = (rate ?? d.optimal_approval_rate * 100) / 100;
          const sel = pts.reduce((a, p) => (Math.abs(p.approval_rate - target) < Math.abs(a.approval_rate - target) ? p : a), pts[0]);
          const opt = pts.reduce((a, p) => (Math.abs(p.approval_rate - d.optimal_approval_rate) < Math.abs(a.approval_rate - d.optimal_approval_rate) ? p : a), pts[0]);
          const all = pts[pts.length - 1];
          return (
            <>
              <KpiRow>
                <Kpi label="Profit-maximising approval" value={pct(d.optimal_approval_rate, 0)} context={`PD cutoff ${pct(d.pd_cutoff, 1)}`} />
                <Kpi label="Expected profit at optimum" value={usd(opt.expected_profit)} context={`Approve all: ${usd(all.expected_profit)}`} />
                <Kpi label="Realised RAROC, approve all" value={pct(d.lc_policy.realised_raroc, 1)} context={`${int(d.lc_policy.loans)} loans`} tone="loss" />
                <Kpi label="Realised RAROC, APR covers break-even" value={pct(d.our_policy.realised_raroc, 1)} context={`${int(d.our_policy.loans)} loans, ${(d.raroc_uplift_pp).toFixed(1)} pp better`} tone="gain" />
              </KpiRow>
              <div className="mb-4 border-t border-border pt-4">
                <div className="flex flex-wrap items-end justify-between gap-3">
                  <div className="min-w-0 flex-1 basis-72">
                    <Label htmlFor="cutoff">Approval rate: {(sel.approval_rate * 100).toFixed(0)}% of applicants</Label>
                    <Slider id="cutoff" aria-label="Approval rate" min={10} max={100} step={1} value={[Math.round(sel.approval_rate * 100)]} onValueChange={(v) => setRate(v[0])} className="mt-2" />
                  </div>
                  <dl className="grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:grid-cols-5">
                    {[
                      ["PD cutoff", pct(sel.pd_cutoff, 1)], ["Expected profit", usd(sel.expected_profit)], ["Expected RAROC", pct(sel.raroc, 1)],
                      ["Default rate", pct(sel.default_rate, 1)], ["Realised RAROC", pct(sel.realised_raroc, 1)],
                    ].map(([a, b]) => (<div key={a}><dt className="text-[13px] text-muted-foreground">{a}</dt><dd className="font-medium tabular-nums">{b}</dd></div>))}
                  </dl>
                </div>
                <button type="button" onClick={() => setRate(d.optimal_approval_rate * 100)} className="mt-2 text-[13px] font-medium text-brand underline">Jump to the profit-maximising cutoff</button>
              </div>
              <div className="grid gap-4 lg:grid-cols-3">
                <Panel data={pts} k="expected_profit" label="Annual profit (USD)" fmt={(v) => usd(v, 1)} sel={sel} opt={opt} title={`Expected profit peaks at ${pct(d.optimal_approval_rate, 0)} approval`} />
                <Panel data={pts} k="raroc" label="Portfolio RAROC" fmt={(v) => pct(v, 1)} sel={sel} opt={opt} title="Risk-adjusted return rises as riskier loans are admitted" />
                <Panel data={pts} k="default_rate" label="Default rate" fmt={(v) => pct(v, 0)} sel={sel} opt={opt} title={`Default rate climbs from ${pct(pts[0].default_rate, 0)} to ${pct(all.default_rate, 0)} at full approval`} />
              </div>
              <p className="mt-2 text-[13px] text-faint">Dashed line: selected approval rate. Red dot: profit-maximising cutoff.</p>
              <h2 className="mb-2 mt-8 text-sm font-semibold">Policies compared on realised outcomes (2015 test book)</h2>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[36rem] text-sm">
                  <thead><tr className="border-b border-border text-[13px] text-muted-foreground">{["Policy", "Loans approved", "Realised profit", "Realised RAROC", "Default rate"].map((h, i) => <th key={h} scope="col" className={`px-3 py-2 font-medium ${i ? "text-right" : "text-left"}`}>{h}</th>)}</tr></thead>
                  <tbody>
                    {[
                      ["Lending Club: approve all", d.lc_policy], ["Ours: APR covers break-even APR", d.our_policy], [`Ours: PD at or below ${pct(d.pd_cutoff, 1)}`, d.pd_cutoff_policy],
                    ].map(([name, p]) => {
                      const q = p as typeof d.lc_policy;
                      return (
                        <tr key={name as string} className="border-b border-border last:border-0">
                          <td className="px-3 py-2 font-medium">{name as string}</td>
                          <td className="px-3 py-2 text-right tabular-nums">{int(q.loans)}</td>
                          <td className="px-3 py-2 text-right tabular-nums">{usd(q.realised_profit)}</td>
                          <td className="px-3 py-2 text-right tabular-nums">{pct(q.realised_raroc, 1)}</td>
                          <td className="px-3 py-2 text-right tabular-nums">{pct(q.default_rate, 1)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <Method>
                <p>Applicants are ranked by predicted PD. At each approval rate the curves add up the expected annual profit (interest less expected loss, funding and operating cost), the profit divided by Basel capital, and the observed default rate of the approved group.</p>
                <p>The profit-maximising cutoff is where adding one more applicant stops adding expected profit. Realised figures use what actually happened to the approved loans, with no re-pricing, so they show selection value only.</p>
              </Method>
            </>
          );
        }}
      </DataBoundary>
    </>
  );
}
