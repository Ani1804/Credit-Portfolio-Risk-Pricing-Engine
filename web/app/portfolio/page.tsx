"use client";
import type { ColumnDef } from "@tanstack/react-table";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { axisProps, C, ChartTooltip, Legend } from "@/components/charts";
import { DataTable } from "@/components/data-table";
import { ChartCard, DataBoundary, Kpi, KpiRow, Method, PageHeader } from "@/components/page";
import { int, pct, usd } from "@/lib/format";
import type { Portfolio } from "@/lib/schemas";
import { useData } from "@/lib/use-data";

type Row = Portfolio["by_grade"][number];
const cols: ColumnDef<Row, unknown>[] = [
  { accessorKey: "grade", header: "Grade" },
  { accessorKey: "loans", header: "Loans", cell: (c) => int(c.getValue() as number) },
  { accessorKey: "exposure", header: "Exposure", cell: (c) => usd(c.getValue() as number) },
  { accessorKey: "el", header: "Expected loss", cell: (c) => usd(c.getValue() as number) },
  { accessorKey: "el_rate", header: "EL rate", cell: (c) => pct(c.getValue() as number) },
  { accessorKey: "realised_rate", header: "Realised rate", cell: (c) => pct(c.getValue() as number) },
  { accessorKey: "capital", header: "Capital", cell: (c) => usd(c.getValue() as number) },
  { accessorKey: "rwa", header: "RWA", cell: (c) => usd(c.getValue() as number) },
  { accessorKey: "portfolio_raroc", header: "RAROC", cell: (c) => pct(c.getValue() as number, 1) },
];

export default function PortfolioPage() {
  const s = useData("portfolio.json");
  const k = useData("kpis.json");
  return (
    <>
      <PageHeader title="Portfolio" description="The 2015 test book scored loan by loan: exposure, expected loss against what was actually lost, Basel capital and risk-adjusted return, by Lending Club grade." />
      <DataBoundary state={s}>
        {(d) => {
          const g = d.by_grade;
          const tot = (f: (r: Row) => number) => g.reduce((a, r) => a + f(r), 0);
          const exposure = tot((r) => r.exposure), el = tot((r) => r.el), real = tot((r) => r.realised_loss), cap = tot((r) => r.capital), rwa = tot((r) => r.rwa);
          const worst = [...g].sort((a, b) => (b.realised_rate - b.el_rate) - (a.realised_rate - a.el_rate))[0];
          const kp = k.status === "ready" ? k.data : null;
          const chart = g.map((r) => ({ grade: r.grade, predicted: r.el_rate * 100, realised: r.realised_rate * 100 }));
          return (
            <>
              <KpiRow>
                <Kpi label="Exposure" value={usd(exposure)} context={`${int(tot((r) => r.loans))} loans`} />
                <Kpi label="Expected loss" value={usd(el)} context={`${pct(el / exposure)} of funded amount`} />
                <Kpi label="Realised loss" value={usd(real)} context={`${pct(real / exposure)} of funded amount`} tone="loss" />
                <Kpi label="Basel capital" value={usd(cap)} context={`${pct(cap / tot((r) => r.ead))} of 12m EAD`} />
                <Kpi label="Risk-weighted assets" value={usd(rwa)} context="12.5 x capital" />
                <Kpi label="Portfolio RAROC" value={kp ? pct(kp.portfolio_raroc, 1) : "-"} context="Expected, at Lending Club APRs" />
              </KpiRow>
              <div className="grid gap-4 lg:grid-cols-5">
                <ChartCard
                  className="lg:col-span-3"
                  title={`Predicted loss runs closest to realised loss in the middle grades; grade ${worst.grade} is the largest miss`}
                  description="Loss rate as a share of funded amount, 2015 vintage"
                >
                  <Legend items={[{ label: "Predicted expected loss", color: C.accent }, { label: "Realised loss", color: C.second }]} />
                  <div className="h-72 w-full" role="img" aria-label="Predicted versus realised loss rate by grade">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chart} barGap={2} margin={{ top: 8, right: 8, bottom: 16, left: 0 }}>
                        <CartesianGrid vertical={false} />
                        <XAxis dataKey="grade" {...axisProps} label={{ value: "Lending Club grade", position: "insideBottom", offset: -10, fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <YAxis {...axisProps} tickFormatter={(v: number) => `${v}%`} width={52} label={{ value: "Loss rate (%)", angle: -90, position: "insideLeft", style: { textAnchor: "middle" }, fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <Tooltip cursor={{ fill: "var(--muted)" }} content={<ChartTooltip format={(v) => `${v.toFixed(2)}%`} title={(l) => `Grade ${l}`} />} />
                        <Bar isAnimationActive={false} dataKey="predicted" name="Predicted" fill={C.accent} radius={[3, 3, 0, 0]} />
                        <Bar isAnimationActive={false} dataKey="realised" name="Realised" fill={C.second} radius={[3, 3, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>
                <div className="min-w-0 lg:col-span-2">
                  <ChartCard title="Share of expected loss by grade" description="Where the portfolio's expected loss sits">
                    <ul className="space-y-2">
                      {g.map((r) => (
                        <li key={r.grade} className="grid grid-cols-[1.5rem_1fr_3.5rem] items-center gap-2 text-[13px]">
                          <span className="font-medium">{r.grade}</span>
                          <span className="h-2 rounded-sm bg-muted"><span className="block h-2 rounded-sm bg-brand" style={{ width: `${(100 * r.el) / el}%` }} /></span>
                          <span className="text-right tabular-nums text-muted-foreground">{pct(r.el / el, 1)}</span>
                        </li>
                      ))}
                    </ul>
                  </ChartCard>
                </div>
              </div>
              <h2 className="mb-2 mt-8 text-sm font-semibold">By grade</h2>
              <DataTable data={g} columns={cols} caption="Portfolio metrics by Lending Club grade" />
              <Method>
                <p>Every loan in the 2015 vintage is scored with the calibrated PD, LGD and an exposure at the mean default month of its grade. Expected loss is the product; capital applies the Basel retail formula at 99.9% to the 12-month PD.</p>
                <p>Realised loss is exposure at default times observed loss given default, for loans that actually defaulted. RAROC divides expected annual profit at the Lending Club APR by capital.</p>
              </Method>
            </>
          );
        }}
      </DataBoundary>
    </>
  );
}
