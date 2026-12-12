"use client";
import Link from "next/link";
import { DataBoundary, Kpi, KpiRow, Method, PageHeader } from "@/components/page";
import { dec, pct, pctSigned, usd } from "@/lib/format";
import type { Kpis } from "@/lib/schemas";
import { useData } from "@/lib/use-data";

function Box({ label, sub, href }: { label: string; sub: string; href?: string }) {
  const inner = (
    <div className="flex h-full min-w-[7.5rem] flex-col justify-center rounded-md border border-strong bg-card px-3 py-2.5 transition-colors hover:border-accent">
      <div className="text-sm font-medium">{label}</div>
      <div className="text-xs text-faint">{sub}</div>
    </div>
  );
  return href ? <Link href={href} className="block rounded-md">{inner}</Link> : inner;
}
const Arrow = () => (
  <svg aria-hidden width="22" height="12" viewBox="0 0 22 12" className="mx-auto shrink-0 text-faint">
    <path d="M0 6h18M14 2l5 4-5 4" fill="none" stroke="currentColor" strokeWidth="1.4" />
  </svg>
);

function Pipeline() {
  return (
    <figure className="rounded-lg border border-border bg-card p-4" aria-label="Model pipeline">
      <div className="flex flex-wrap items-stretch gap-x-1 gap-y-3">
        <Box label="Loan data" sub="Origination only" />
        <Arrow />
        <Box label="PD" sub="Default probability" href="/models/" />
        <Arrow />
        <Box label="LGD" sub="Two-stage recovery" href="/models/" />
        <Arrow />
        <Box label="EAD" sub="Amortisation" />
        <Arrow />
        <Box label="Expected loss" sub="PD x LGD x EAD" href="/portfolio/" />
      </div>
      <div className="my-3 ml-4 h-4 w-px bg-strong md:ml-[calc(100%-4.5rem)]" aria-hidden />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Box label="Pricing and RAROC" sub="Break-even APR" href="/pricing/" />
        <Box label="IFRS 9 ECL" sub="Stages 1 to 3" href="/ifrs9/" />
        <Box label="Basel capital" sub="IRB retail formula" href="/portfolio/" />
        <Box label="Stress and VaR" sub="Unemployment shock" href="/stress/" />
      </div>
    </figure>
  );
}

const SECTIONS = (k: Kpis) => [
  { href: "/portfolio/", title: "Portfolio", text: "Exposure, expected loss, capital and RAROC by grade", fig: usd(k.exposure) },
  { href: "/pricer/", title: "Loan pricer", text: "Score one applicant with the trained models, in the browser", fig: "Live" },
  { href: "/frontier/", title: "Approval policy", text: "Profit, RAROC and defaults as the approval rate moves", fig: pct(k.raroc_ours, 1) },
  { href: "/pricing/", title: "Pricing vs Lending Club", text: "Break-even APR against what Lending Club charged", fig: pct(k.share_underpriced, 0) + " underpriced" },
  { href: "/stress/", title: "Stress testing", text: "Unemployment scenarios and Monte Carlo credit VaR", fig: pct(k.stressed_el_rate) + " severe EL" },
  { href: "/ifrs9/", title: "IFRS 9", text: "Expected credit loss by stage and grade on the open book", fig: usd(k.ifrs9_ecl) },
  { href: "/models/", title: "Model performance", text: "Discrimination, calibration, stability and backtests", fig: dec(k.auc) + " AUC" },
  { href: "/methodology/", title: "Methodology", text: "The validation report, written like a model-risk document", fig: "10 sections" },
];

export default function Overview() {
  const s = useData("kpis.json");
  return (
    <>
      <PageHeader
        title="Credit portfolio risk and pricing engine"
        description="Loan-level PD, LGD and EAD models on 36-month Lending Club loans feed expected loss, risk-based pricing, IFRS 9 provisions, Basel capital and stress tests."
      />
      <DataBoundary state={s}>
        {(k) => (
          <>
            <p className="mb-6 max-w-3xl text-sm">
              Trained on 2007 to 2013 vintages, tuned on 2014 and tested on 2015, the models score each loan using only information known at origination.
              On the {k.test_loans.toLocaleString()} test loans, predicted expected loss is {pctSigned(k.el_vs_realised)} against realised loss, and a severe unemployment shock lifts the
              portfolio loss rate from {pct(k.baseline_el_rate, 1)} to {pct(k.stressed_el_rate, 1)}.
            </p>
            <KpiRow>
              <Kpi label="Test AUC" value={dec(k.auc)} context={`Gini ${dec(k.gini)}, KS ${dec(k.ks)}`} />
              <Kpi label="Expected vs realised loss" value={pctSigned(k.el_vs_realised)} context={`${usd(k.el)} predicted, ${usd(k.realised_loss)} realised`} />
              <Kpi label="Pricing uplift" value={pctSigned(k.raroc_uplift, 0)} context={`Realised RAROC ${pct(k.raroc_lc, 1)} to ${pct(k.raroc_ours, 1)}`} tone={k.raroc_uplift >= 0 ? "gain" : "loss"} />
              <Kpi label="Severe-scenario EL rate" value={pct(k.stressed_el_rate, 1)} context={`Baseline ${pct(k.baseline_el_rate, 1)}`} tone="loss" />
              <Kpi label="99.9% credit VaR" value={usd(k.var_999)} context={`Severe ${usd(k.var_999_severe)}`} />
              <Kpi label="LGD error (MAE)" value={dec(k.lgd_mae, 4)} context={`Grade average ${dec(k.lgd_mae_benchmark, 4)}`} />
            </KpiRow>
            <h2 className="mb-2 text-sm font-semibold">How the pieces fit</h2>
            <Pipeline />
            <h2 className="mb-2 mt-8 text-sm font-semibold">Pages</h2>
            <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {SECTIONS(k).map((x) => (
                <li key={x.href}>
                  <Link href={x.href} className="flex h-full flex-col rounded-lg border border-border bg-card p-3.5 transition-colors hover:border-accent">
                    <span className="text-sm font-medium">{x.title}</span>
                    <span className="mt-0.5 flex-1 text-xs text-muted">{x.text}</span>
                    <span className="mt-2 text-xs font-medium text-accent tabular-nums">{x.fig}</span>
                  </Link>
                </li>
              ))}
            </ul>
            <Method>
              <p>Each loan is scored at origination by a monotone-constrained gradient-boosted PD model, calibrated on the 2014 validation year, and by a two-stage LGD model. Exposure follows the loan&apos;s amortisation schedule.</p>
              <p>Expected loss is PD x LGD x EAD. Pricing solves for the APR that covers expected loss, funding, operating cost and a 12% hurdle on Basel capital. IFRS 9 uses the same models with a survival curve for timing, and stress tests shift PD on the logit scale with an unemployment sensitivity.</p>
              <p>Headline figures come from the 2015 out-of-time test vintage, which the models never saw during training or tuning.</p>
            </Method>
          </>
        )}
      </DataBoundary>
    </>
  );
}
