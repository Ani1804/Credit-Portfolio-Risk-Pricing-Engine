"use client";
import { useState } from "react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { axisProps, C, ChartTooltip, Legend } from "@/components/charts";
import { ChartCard, DataBoundary, Kpi, KpiRow, Method, PageHeader } from "@/components/page";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { pct, pctSigned, pp, usd } from "@/lib/format";
import { useData } from "@/lib/use-data";

const NAMES: Record<string, string> = { baseline: "Baseline", adverse: "Adverse", severe: "Severe" };

export default function StressPage() {
  const s = useData("stress.json");
  const [sc, setSc] = useState<"baseline" | "adverse" | "severe">("severe");
  return (
    <>
      <PageHeader title="Stress testing" description="Unemployment shocks lift every loan's default probability. This page shows the effect on expected loss, capital and return, and the Monte Carlo distribution of one-year portfolio losses." />
      <DataBoundary state={s}>
        {(d) => {
          const all = (name: string) => d.scenarios.find((r) => r.scenario === name && r.grade === "ALL")!;
          const grades = Array.from(new Set(d.scenarios.filter((r) => r.grade !== "ALL").map((r) => r.grade)));
          const cur = all(sc), base = all("baseline");
          const mc = d.mc[sc], mcb = d.mc.baseline;
          const scale = d.mc_meta.scale_factor;
          const byGrade = grades.map((g) => {
            const row: Record<string, number | string> = { grade: g };
            for (const n of Object.keys(NAMES)) row[n] = d.scenarios.find((r) => r.scenario === n && r.grade === g)!.el_rate * 100;
            return row;
          });
          const hist = mc.hist.counts.map((c, i) => ({ x: (mc.hist.edges[i] + mc.hist.edges[i + 1]) / 2 / 1e6, count: c }));
          const worstGrade = [...grades].sort((a, b) => (d.scenarios.find((r) => r.scenario === "severe" && r.grade === b)!.el_rate / d.scenarios.find((r) => r.scenario === "baseline" && r.grade === b)!.el_rate) - (d.scenarios.find((r) => r.scenario === "severe" && r.grade === a)!.el_rate / d.scenarios.find((r) => r.scenario === "baseline" && r.grade === a)!.el_rate))[0];
          return (
            <>
              <div className="mb-4 flex flex-wrap items-center gap-3">
                <Tabs value={sc} onValueChange={(v) => setSc(v as typeof sc)} className="min-w-0 max-w-full">
                  <TabsList aria-label="Scenario" className="max-w-full overflow-x-auto">
                    {Object.entries(NAMES).map(([k, l]) => (<TabsTrigger key={k} value={k}>{l} (+{d.mc[k as typeof sc].shock_pp}pp)</TabsTrigger>))}
                  </TabsList>
                </Tabs>
                <span className="text-[13px] text-muted-foreground">Shock = rise in the unemployment rate, percentage points</span>
              </div>
              <KpiRow>
                <Kpi label="Expected loss" value={usd(cur.el)} context={sc === "baseline" ? "Reference scenario" : `${pctSigned(cur.el / base.el - 1, 0)} vs baseline`} tone={sc === "baseline" ? undefined : "loss"} />
                <Kpi label="EL rate" value={pct(cur.el_rate, 2)} context={sc === "baseline" ? undefined : `${pp((cur.el_rate - base.el_rate) * 100)} vs baseline`} />
                <Kpi label="Basel capital" value={usd(cur.capital)} context={sc === "baseline" ? undefined : `${pctSigned(cur.capital / base.capital - 1, 0)} vs baseline`} />
                <Kpi label="Portfolio RAROC" value={pct(cur.raroc, 1)} context={sc === "baseline" ? undefined : `${pp((cur.raroc - base.raroc) * 100)} vs baseline`} tone={cur.raroc < 0 ? "loss" : undefined} />
                <Kpi label="99.9% credit VaR" value={usd(mc["var_0.999"])} context={`99% VaR ${usd(mc["var_0.99"])}`} />
                <Kpi label="Expected shortfall 99%" value={usd(mc.es_99)} context="Mean loss beyond the 99th percentile" />
              </KpiRow>
              <div className="grid gap-4 lg:grid-cols-2">
                <ChartCard title={`A severe shock hits grade ${worstGrade} hardest in relative terms`} description="Expected loss rate by grade and scenario">
                  <Legend items={Object.values(NAMES).map((l, i) => ({ label: l, color: C.stress[i] }))} />
                  <div className="h-72 w-full" role="img" aria-label="Expected loss rate by grade and scenario">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={byGrade} barGap={1} margin={{ top: 8, right: 8, bottom: 16, left: 0 }}>
                        <CartesianGrid vertical={false} />
                        <XAxis dataKey="grade" {...axisProps} label={{ value: "Lending Club grade", position: "insideBottom", offset: -10, fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <YAxis {...axisProps} width={52} tickFormatter={(v: number) => `${v}%`} label={{ value: "EL rate (%)", angle: -90, position: "insideLeft", style: { textAnchor: "middle" }, fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <Tooltip cursor={{ fill: "var(--muted)" }} content={<ChartTooltip format={(v) => `${v.toFixed(2)}%`} title={(l) => `Grade ${l}`} />} />
                        {Object.keys(NAMES).map((k, i) => <Bar isAnimationActive={false} key={k} dataKey={k} name={NAMES[k]} fill={C.stress[i]} radius={[2, 2, 0, 0]} />)}
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>
                <ChartCard title={`One-year loss reaches ${usd(mc["var_0.999"])} at 99.9% confidence in the ${NAMES[sc].toLowerCase()} scenario`} description={`Monte Carlo, ${d.mc_meta.n_sims.toLocaleString()} simulations on ${d.mc_meta.loans_simulated.toLocaleString()} loans${scale > 1 ? `, scaled x${scale.toFixed(1)}` : ""}`}>
                  <div className="h-72 w-full" role="img" aria-label="Distribution of simulated portfolio losses">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={hist} margin={{ top: 8, right: 12, bottom: 16, left: 0 }}>
                        <CartesianGrid vertical={false} />
                        <XAxis dataKey="x" type="number" domain={["dataMin", "dataMax"]} {...axisProps} tickFormatter={(v: number) => v.toFixed(0)} label={{ value: "Portfolio loss (USD millions)", position: "insideBottom", offset: -10, fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <YAxis {...axisProps} width={52} label={{ value: "Simulations", angle: -90, position: "insideLeft", style: { textAnchor: "middle" }, offset: 6, fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <Tooltip content={<ChartTooltip format={(v) => v.toLocaleString()} title={(l) => `Loss about $${Number(l).toFixed(1)}M`} />} />
                        <Area type="stepAfter" dataKey="count" name="Simulations" stroke={C.accent} fill={C.accent} fillOpacity={0.18} strokeWidth={1.5} isAnimationActive={false} />
                        <ReferenceLine x={mc.mean / 1e6} stroke={C.neutral} strokeDasharray="3 3" label={{ value: "Mean", position: "top", fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <ReferenceLine x={mc["var_0.99"] / 1e6} stroke={C.second} strokeDasharray="3 3" label={{ value: "VaR 99%", position: "top", fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <ReferenceLine x={mc["var_0.999"] / 1e6} stroke={C.loss} label={{ value: "VaR 99.9%", position: "insideTopRight", fill: "var(--loss)", fontSize: 12 }} />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>
              </div>
              <h2 className="mb-2 mt-8 text-sm font-semibold">Credit VaR against Basel capital</h2>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[36rem] text-sm">
                  <thead><tr className="border-b border-border text-[13px] text-muted-foreground">{["Scenario", "Mean simulated loss", "99.9% VaR", "VaR minus mean loss", "Basel capital", "Difference"].map((h, i) => <th key={h} scope="col" className={`px-3 py-2 font-medium ${i ? "text-right" : "text-left"}`}>{h}</th>)}</tr></thead>
                  <tbody>
                    {(["baseline", "adverse", "severe"] as const).map((k) => (
                      <tr key={k} className={`border-b border-border last:border-0 ${k === sc ? "bg-muted" : ""}`}>
                        <td className="px-3 py-2 font-medium">{NAMES[k]}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{usd(d.mc[k].mean)}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{usd(d.mc[k]["var_0.999"])}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{usd(d.mc[k].unexpected_loss_999)}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{usd(d.mc[k].basel_capital)}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{pctSigned(d.mc[k].var_minus_el_vs_basel, 1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-2 text-[13px] text-faint">Baseline mean simulated loss is {pctSigned(mcb.mean_vs_el_rel, 2)} from the analytic expected loss, so the simulation is unbiased.</p>
              <Method>
                <p>A vintage-quarter regression links default rates, net of the model&apos;s own PD, to the change in unemployment over the loan life. The fitted sensitivity is {d.satellite.b_used.toFixed(3)} on the logit scale per percentage point ({d.satellite.method === "satellite" ? `95% interval ${d.satellite.ci[0].toFixed(3)} to ${d.satellite.ci[1].toFixed(3)}, ${d.satellite.n_quarters} quarters` : "fallback elasticity"}).</p>
                <p>Each loan&apos;s PD moves by that sensitivity times the scenario shock. The Monte Carlo uses a one-factor Vasicek model: a common economic factor shifts every loan&apos;s conditional PD, with the Basel retail asset correlation, and defaults are then drawn loan by loan.</p>
                <p>Basel capital is the asymptotic one-factor formula; the simulated 99.9% loss in excess of the mean should be close to it for a large, granular book.</p>
              </Method>
            </>
          );
        }}
      </DataBoundary>
    </>
  );
}
