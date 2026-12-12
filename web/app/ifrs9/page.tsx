"use client";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { axisProps, ChartTooltip } from "@/components/charts";
import { ChartCard, DataBoundary, Kpi, KpiRow, Method, PageHeader } from "@/components/page";
import { int, pct, usd } from "@/lib/format";
import { useData } from "@/lib/use-data";

const STAGE = ["", "Stage 1: performing", "Stage 2: significant increase", "Stage 3: default"];

export default function Ifrs9Page() {
  const s = useData("ifrs9.json");
  return (
    <>
      <PageHeader title="IFRS 9" description="Expected credit loss on the open book at the December 2018 snapshot, by stage and grade. Stage 1 holds 12-month losses; Stage 2 holds losses over the remaining life; Stage 3 holds the loss on defaulted balances." />
      <DataBoundary state={s}>
        {(d) => {
          const grades = Array.from(new Set(d.cells.map((c) => c.grade))).sort();
          const stages = Array.from(new Set(d.cells.map((c) => c.stage))).sort();
          const cell = (st: number, g: string) => d.cells.find((c) => c.stage === st && c.grade === g);
          const range = (st: number) => { const v = d.cells.filter((c) => c.stage === st).map((c) => c.coverage); return [Math.min(...v), Math.max(...v)]; };
          const bs = d.by_stage;
          const chart = bs.map((r) => ({ stage: `Stage ${r.stage}`, coverage: r.coverage * 100 }));
          return (
            <>
              <KpiRow>
                <Kpi label="Total ECL" value={usd(d.total_ecl)} context={`${pct(d.total_ecl / d.total_exposure)} of exposure`} />
                <Kpi label="Open-book exposure" value={usd(d.total_exposure)} context={d.scale > 1 ? `Sample scaled x${d.scale.toFixed(1)}` : "Full open book"} />
                {bs.map((r) => (<Kpi key={r.stage} label={`Stage ${r.stage} coverage`} value={pct(r.coverage)} context={`${usd(r.ecl * d.scale)} on ${usd(r.exposure * d.scale)}`} />))}
              </KpiRow>
              <div className="grid gap-4 lg:grid-cols-5">
                <ChartCard className="lg:col-span-2" title={`Coverage climbs from ${pct(bs[0].coverage, 1)} in Stage 1 to ${pct(bs[bs.length - 1].coverage, 0)} in Stage 3`} description="ECL as a share of exposure">
                  <div className="h-64 w-full" role="img" aria-label="Coverage ratio by IFRS 9 stage">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chart} margin={{ top: 8, right: 8, bottom: 16, left: 0 }}>
                        <CartesianGrid vertical={false} />
                        <XAxis dataKey="stage" {...axisProps} />
                        <YAxis {...axisProps} width={52} tickFormatter={(v: number) => `${v}%`} label={{ value: "Coverage (% of exposure)", angle: -90, position: "insideLeft", style: { textAnchor: "middle" }, offset: 6, fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <Tooltip cursor={{ fill: "var(--muted)" }} content={<ChartTooltip format={(v) => `${v.toFixed(2)}%`} />} />
                        <Bar isAnimationActive={false} dataKey="coverage" name="Coverage" radius={[3, 3, 0, 0]}>
                          {chart.map((_, i) => <Cell key={i} fill={["var(--chart-3)", "var(--chart-1)", "var(--loss)"][i] ?? "var(--chart-1)"} />)}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>
                <div className="min-w-0 lg:col-span-3">
                  <ChartCard title="Coverage by stage and grade" description="Darker cells carry more ECL per dollar within a stage. Each cell shows coverage and exposure.">
                    <div className="overflow-x-auto">
                      <table className="w-full min-w-[30rem] border-separate border-spacing-1 text-sm">
                        <thead><tr><th scope="col" className="text-left text-[13px] font-medium text-muted-foreground">Grade</th>{stages.map((st) => <th key={st} scope="col" className="text-right text-[13px] font-medium text-muted-foreground">{STAGE[st]}</th>)}</tr></thead>
                        <tbody>
                          {grades.map((g) => (
                            <tr key={g}>
                              <th scope="row" className="text-left font-medium">{g}</th>
                              {stages.map((st) => {
                                const c = cell(st, g);
                                const [lo, hi] = range(st);
                                const t = c && hi > lo ? (c.coverage - lo) / (hi - lo) : 0;
                                return (
                                  <td key={st} className="rounded px-2 py-1.5 text-right tabular-nums" style={{ background: c ? `color-mix(in srgb, var(--heat-1) ${Math.round(12 + 70 * t)}%, var(--heat-0))` : "transparent", color: c && t > 0.55 ? "var(--background)" : "var(--foreground)" }}>
                                    {c ? (<><div className="font-medium">{pct(c.coverage)}</div><div className="text-[13px] opacity-80">{usd(c.exposure * d.scale)} · {int(c.loans)}</div></>) : <span className="text-faint">none</span>}
                                  </td>
                                );
                              })}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </ChartCard>
                </div>
              </div>
              <Method>
                <p>Stage 1 is a performing loan. Stage 2 is a loan in grace or 16 to 120 days late (the 30-days-past-due backstop), or a current loan whose remaining-life PD exceeds three times its origination PD. Stage 3 is a loan with Default status.</p>
                <p>Stage 1 ECL sums marginal PD x LGD x EAD x discount factor over the next 12 months; Stage 2 sums it over the remaining life, discounted at the loan&apos;s own rate. Stage 3 is LGD x outstanding principal. {d.sicr_loans === 0 ? "No loan moves to Stage 2 on the PD test alone, because the PD uses origination data only and cannot deteriorate." : `${int(d.sicr_loans)} loans reach Stage 2 on the PD test alone.`}</p>
              </Method>
            </>
          );
        }}
      </DataBoundary>
    </>
  );
}
