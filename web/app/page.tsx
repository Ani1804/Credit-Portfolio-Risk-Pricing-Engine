"use client";
import Image from "next/image";
import Link from "next/link";
import { BASE } from "@/lib/base";
import { DataBoundary, Kpi, KpiRow, Method, PageHeader } from "@/components/page";
import { dec, pct, pctSigned, usd } from "@/lib/format";
import type { Kpis } from "@/lib/schemas";
import { useData } from "@/lib/use-data";

function Pipeline() {
  return (
    <figure className="overflow-x-auto" aria-label="Model pipeline">
      <Image src={`${BASE}/diagrams/pipeline-light.svg`} alt="Flow from loans through features, PD, LGD and EAD to expected loss, then to pricing and RAROC, IFRS 9 ECL, Basel capital, and stress and VaR, delivered as a static web app" width={792} height={420} unoptimized className="theme-light-only h-auto w-full min-w-[720px]" />
      <Image src={`${BASE}/diagrams/pipeline-dark.svg`} alt="" aria-hidden width={792} height={420} unoptimized className="theme-dark-only h-auto w-full min-w-[720px]" />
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
            <p className="mb-10 max-w-2xl text-sm">
              Trained on 2007 to 2013 vintages, tuned on 2014 and tested on 2015, the models score each loan using only information known at origination.
              On the {k.test_loans.toLocaleString()} test loans, predicted expected loss is {pctSigned(k.el_vs_realised)} against realised loss, and a severe unemployment shock lifts the
              portfolio loss rate from {pct(k.baseline_el_rate, 1)} to {pct(k.stressed_el_rate, 1)}.
            </p>
            <KpiRow>
              <Kpi label="Test AUC" value={dec(k.auc)} context={`Gini ${dec(k.gini)}, KS ${dec(k.ks)}`} />
              <Kpi label="EL vs realised loss" value={pctSigned(k.el_vs_realised)} context={`${usd(k.el)} predicted, ${usd(k.realised_loss)} realised`} />
              <Kpi label="Pricing uplift" value={pctSigned(k.raroc_uplift, 0)} context={`Realised RAROC ${pct(k.raroc_lc, 1)} to ${pct(k.raroc_ours, 1)}`} tone={k.raroc_uplift >= 0 ? "gain" : "loss"} />
              <Kpi label="Severe EL rate" value={pct(k.stressed_el_rate, 1)} context={`Baseline ${pct(k.baseline_el_rate, 1)}`} tone="loss" />
              <Kpi label="99.9% credit VaR" value={usd(k.var_999)} context={`Severe ${usd(k.var_999_severe)}`} />
              <Kpi label="LGD error (MAE)" value={dec(k.lgd_mae, 4)} context={`Grade average ${dec(k.lgd_mae_benchmark, 4)}`} />
            </KpiRow>
            <h2 className="mb-4 border-t border-border pt-4 text-sm font-semibold">How the pieces fit</h2>
            <Pipeline />
            <h2 className="mb-2 mt-12 border-t border-border pt-4 text-sm font-semibold">Pages</h2>
            <ul className="grid gap-x-10 sm:grid-cols-2">
              {SECTIONS(k).map((x) => (
                <li key={x.href} className="border-b border-border">
                  <Link href={x.href} className="group flex items-baseline justify-between gap-4 py-3">
                    <span className="min-w-0">
                      <span className="link text-sm font-medium">{x.title}</span>
                      <span className="mt-0.5 block text-[13px] text-muted-foreground">{x.text}</span>
                    </span>
                    <span className="shrink-0 text-[13px] tabular-nums text-muted-foreground transition-transform group-hover:-translate-x-1">{x.fig}</span>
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
