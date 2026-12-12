"use client";
import type { ColumnDef } from "@tanstack/react-table";
import { DataTable } from "@/components/data-table";
import { ChartCard, DataBoundary, Kpi, KpiRow, Method, PageHeader } from "@/components/page";
import { Legend, C } from "@/components/charts";
import { bp, int, pct } from "@/lib/format";
import type { Pricing } from "@/lib/schemas";
import { useData } from "@/lib/use-data";

type Row = Pricing["by_grade"][number];
const cols: ColumnDef<Row, unknown>[] = [
  { accessorKey: "grade", header: "Grade" },
  { accessorKey: "loans", header: "Loans", cell: (c) => int(c.getValue() as number) },
  { accessorKey: "lc_apr", header: "Lending Club APR", cell: (c) => pct(c.getValue() as number) },
  { accessorKey: "break_even", header: "Break-even APR", cell: (c) => pct(c.getValue() as number) },
  { accessorKey: "underpricing_bp", header: "Gap", cell: (c) => bp(c.getValue() as number) },
  { accessorKey: "share_underpriced", header: "Share underpriced", cell: (c) => pct(c.getValue() as number, 0) },
  { accessorKey: "portfolio_raroc", header: "RAROC", cell: (c) => pct(c.getValue() as number, 1) },
];

function Dumbbell({ rows }: { rows: Row[] }) {
  const all = rows.flatMap((r) => [r.lc_apr, r.break_even]);
  const lo = Math.floor(Math.min(...all) * 100 - 1), hi = Math.ceil(Math.max(...all) * 100 + 1);
  const W = 760, rowH = 38, padL = 40, padR = 72, padT = 8, padB = 36, H = padT + rows.length * rowH + padB;
  const x = (v: number) => padL + ((v * 100 - lo) / (hi - lo)) * (W - padL - padR);
  const ticks = Array.from({ length: Math.floor((hi - lo) / 2) + 1 }, (_, i) => lo + i * 2);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full max-w-[760px]" role="img" aria-label="Lending Club APR against break-even APR by grade">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={x(t / 100)} x2={x(t / 100)} y1={padT} y2={H - padB} stroke="var(--grid)" />
          <text x={x(t / 100)} y={H - padB + 14} textAnchor="middle" fontSize="12" fill="var(--muted-foreground)">{t}%</text>
        </g>
      ))}
      <text x={(padL + W - padR) / 2} y={H - 6} textAnchor="middle" fontSize="12" fill="var(--muted-foreground)">Annual percentage rate</text>
      {rows.map((r, i) => {
        const y = padT + i * rowH + rowH / 2;
        const under = r.break_even > r.lc_apr;
        return (
          <g key={r.grade}>
            <text x={padL - 14} y={y + 4} textAnchor="end" fontSize="13" fontWeight="600" fill="var(--foreground)">{r.grade}</text>
            <line x1={x(r.lc_apr)} x2={x(r.break_even)} y1={y} y2={y} stroke={under ? C.loss : C.gain} strokeWidth="3" strokeLinecap="round" opacity="0.55" />
            <circle cx={x(r.lc_apr)} cy={y} r="6" fill={C.neutral} stroke="var(--card)" strokeWidth="2"><title>{`Grade ${r.grade}: Lending Club ${pct(r.lc_apr)}`}</title></circle>
            <circle cx={x(r.break_even)} cy={y} r="6" fill={C.accent} stroke="var(--card)" strokeWidth="2"><title>{`Grade ${r.grade}: break-even ${pct(r.break_even)}`}</title></circle>
            <text x={Math.max(x(r.lc_apr), x(r.break_even)) + 12} y={y + 4} fontSize="12" fill="var(--muted-foreground)">{bp(r.underpricing_bp)}</text>
          </g>
        );
      })}
    </svg>
  );
}

export default function PricingPage() {
  const s = useData("pricing.json");
  return (
    <>
      <PageHeader title="Pricing vs Lending Club" description="For each grade, the APR Lending Club charged against the APR our models say is needed to cover expected loss, funding, operating cost and the capital hurdle." />
      <DataBoundary state={s}>
        {(d) => {
          const rows = d.by_grade;
          const under = rows.filter((r) => r.underpricing_bp > 0), over = rows.filter((r) => r.underpricing_bp <= 0);
          const maxU = [...rows].sort((a, b) => b.underpricing_bp - a.underpricing_bp)[0];
          const maxO = [...rows].sort((a, b) => a.underpricing_bp - b.underpricing_bp)[0];
          const gradesU = under.map((r) => r.grade).join(", ");
          const title = under.length
            ? `Lending Club underprices grades ${gradesU} by up to ${Math.round(maxU.underpricing_bp)} bp and overcharges grade ${maxO.grade} by ${Math.round(-maxO.underpricing_bp)} bp`
            : "Lending Club prices every grade above break-even";
          return (
            <>
              <KpiRow>
                <Kpi label="Loans priced below break-even" value={pct(d.share_underpriced, 0)} context="Share of the 2015 test book" tone="loss" />
                <Kpi label="Average gap" value={bp(d.mean_underpricing_bp)} context="Break-even minus Lending Club APR" />
                <Kpi label="Widest underpricing" value={bp(maxU.underpricing_bp)} context={`Grade ${maxU.grade}`} tone="loss" />
                <Kpi label="Widest overpricing" value={bp(maxO.underpricing_bp)} context={`Grade ${maxO.grade}`} tone="gain" />
                <Kpi label="Grades underpriced" value={`${under.length} of ${rows.length}`} context={over.length ? `${over.map((r) => r.grade).join(", ")} above break-even` : "None above break-even"} />
              </KpiRow>
              <ChartCard title={title} description="Mean APR by grade, 2015 vintage. The label shows break-even minus Lending Club APR.">
                <Legend items={[{ label: "Lending Club APR", color: C.neutral }, { label: "Break-even APR", color: C.accent }]} />
                <Dumbbell rows={rows} />
              </ChartCard>
              <h2 className="mb-2 mt-8 text-sm font-semibold">By grade</h2>
              <DataTable data={rows} columns={cols} caption="Lending Club APR against break-even APR by grade" />
              <Method>
                <p>Break-even APR is solved loan by loan: the smallest rate at which annual interest less expected loss, funding cost (4.5%) and operating cost (2%) covers a 12% return on Basel capital.</p>
                <p>Safer grades carry little expected loss but still need a capital return, so a flat spread over funding leaves them underpriced. Riskier grades carry a large Lending Club premium that more than covers the modelled loss.</p>
              </Method>
            </>
          );
        }}
      </DataBoundary>
    </>
  );
}
