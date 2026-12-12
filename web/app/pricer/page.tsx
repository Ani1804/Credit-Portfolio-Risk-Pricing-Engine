"use client";
import { useEffect, useMemo, useState } from "react";
import { z } from "zod";
import { Status } from "@/components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Method, PageHeader, SampleNotice } from "@/components/page";
import { dec, featureLabel, pct, usdFull } from "@/lib/format";
import { scoreApplicant, type Scored } from "@/lib/model/predict";
import type { RawInput, Spec } from "@/lib/schemas";
import { useModels } from "@/lib/use-models";
import { cn } from "@/lib/utils";

type Values = Record<string, string>;
const PRESETS: Record<string, { label: string; v: Values }> = {
  low: { label: "Low risk", v: { loan_amnt: "9000", annual_inc: "125000", dti: "7", fico_mid: "782", emp_length: "10", revol_util: "14", revol_bal: "6000", open_acc: "9", total_acc: "28", inq_last_6mths: "0", delinq_2yrs: "0", pub_rec: "0", mort_acc: "3", credit_history_months: "300", home_ownership: "MORTGAGE", verification_status: "Not Verified", purpose: "credit_card", grade: "A", apr: "7.5" } },
  medium: { label: "Medium risk", v: { loan_amnt: "14000", annual_inc: "68000", dti: "19", fico_mid: "697", emp_length: "5", revol_util: "52", revol_bal: "14000", open_acc: "11", total_acc: "24", inq_last_6mths: "1", delinq_2yrs: "0", pub_rec: "0", mort_acc: "1", credit_history_months: "180", home_ownership: "RENT", verification_status: "Source Verified", purpose: "debt_consolidation", grade: "C", apr: "13.5" } },
  high: { label: "High risk", v: { loan_amnt: "22000", annual_inc: "41000", dti: "31", fico_mid: "662", emp_length: "1", revol_util: "88", revol_bal: "21000", open_acc: "14", total_acc: "17", inq_last_6mths: "4", delinq_2yrs: "2", pub_rec: "1", mort_acc: "0", credit_history_months: "96", home_ownership: "RENT", verification_status: "Verified", purpose: "small_business", grade: "E", apr: "19.0" } },
};

function buildSchema(spec: Spec) {
  const shape: Record<string, z.ZodType> = {};
  for (const f of spec.form.numeric) {
    shape[f.name] = z.string().trim().min(1, "Required").refine((s) => Number.isFinite(Number(s)), "Enter a number").refine((s) => Number(s) >= 0, "Cannot be negative");
  }
  shape.apr = z.string().trim().min(1, "Required").refine((s) => Number.isFinite(Number(s)) && Number(s) > 0 && Number(s) < 60, "Enter a rate between 0 and 60");
  shape.loan_amnt = shape.loan_amnt.refine((s) => Number(s) >= 500, "Minimum $500");
  shape.annual_inc = shape.annual_inc.refine((s) => Number(s) >= 1000, "Minimum $1,000");
  shape.fico_mid = shape.fico_mid.refine((s) => Number(s) >= 300 && Number(s) <= 850, "FICO is between 300 and 850");
  return z.object(shape);
}

function toRaw(v: Values, spec: Spec): RawInput {
  const raw: RawInput = {};
  for (const n of spec.numeric) raw[n] = spec.medians[n];
  for (const f of spec.form.numeric) if (v[f.name] !== undefined) raw[f.name] = Number(v[f.name]);
  const fico = Number(v.fico_mid);
  raw.fico_range_low = fico - 2;
  raw.fico_range_high = fico + 2;
  raw.mths_since_last_delinq = Number(v.delinq_2yrs) > 0 ? 12 : null;
  raw.mths_since_last_record = Number(v.pub_rec) > 0 ? 24 : null;
  raw.credit_history_months = Number(v.credit_history_months);
  raw.unrate_at_issue = spec.pricer_context.unrate_at_issue;
  raw.unrate_change_12m = spec.pricer_context.unrate_change_12m;
  for (const c of spec.categorical) raw[c] = v[c] ?? spec.modes[c];
  raw.grade = v.grade;
  return raw;
}

function useDebounced<T>(value: T, ms: number): T {
  const [d, setD] = useState(value);
  useEffect(() => { const t = setTimeout(() => setD(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return d;
}

function Stat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="border-t border-border pt-2.5">
      <div className="text-[13px] text-muted-foreground">{label}</div>
      <div className="mt-1 text-xl font-semibold leading-tight tracking-[-0.02em] tabular-nums">{value}</div>
      {sub && <div className="text-[13px] text-muted-foreground">{sub}</div>}
    </div>
  );
}

function Reasons({ s }: { s: Scored }) {
  const max = Math.max(...s.reasons.map((r) => r.contribution), 1e-9);
  if (!s.reasons.length) return <p className="text-sm text-muted-foreground">No feature pushes this applicant&apos;s risk above the model baseline.</p>;
  return (
    <ul className="space-y-2" aria-label="Top reasons raising risk">
      {s.reasons.map((r) => (
        <li key={r.feature} className="grid grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)_3rem] items-center gap-2 text-sm">
          <span>{featureLabel(r.feature)}</span>
          <span className="h-1.5 bg-muted"><span className="block h-1.5 bg-loss" style={{ width: `${(100 * r.contribution) / max}%` }} /></span>
          <span className="text-right text-[13px] tabular-nums text-muted-foreground">+{r.contribution.toFixed(2)}</span>
        </li>
      ))}
    </ul>
  );
}

export default function PricerPage() {
  const { spec, models, loading, error } = useModels();
  const [preset, setPreset] = useState("medium");
  const [values, setValues] = useState<Values>(PRESETS.medium.v);
  const set = (k: string, v: string) => { setValues((p) => ({ ...p, [k]: v })); setPreset(""); };
  const applyPreset = (k: string) => { setValues(PRESETS[k].v); setPreset(k); };
  const deb = useDebounced(values, 150);

  const schema = useMemo(() => (spec ? buildSchema(spec) : null), [spec]);
  const parsed = useMemo(() => (schema ? schema.safeParse(deb) : null), [schema, deb]);
  const errors = useMemo(() => {
    const out: Record<string, string> = {};
    if (parsed && !parsed.success) for (const i of parsed.error.issues) if (!out[String(i.path[0])]) out[String(i.path[0])] = i.message; // first problem per field
    return out;
  }, [parsed]);
  const result: Scored | null = useMemo(() => {
    if (!spec || !models || !parsed?.success) return null;
    return scoreApplicant(toRaw(deb, spec), Number(deb.apr) / 100, spec, models);
  }, [spec, models, parsed, deb]);

  if (error) return <div role="alert" className="rounded-lg bg-muted px-4 py-3 text-sm text-loss">The pricing models could not load: {error}</div>;
  if (loading || !spec) {
    return (<><PageHeader title="Loan pricer" description="Loading the trained models." /><div className="grid gap-4 lg:grid-cols-5"><Skeleton className="h-[34rem] lg:col-span-3" /><Skeleton className="h-[34rem] lg:col-span-2" /></div></>);
  }
  const groups = ["Loan", "Applicant", "Credit file"];
  const warn = (name: string, min: number, max: number) => {
    const n = Number(values[name]);
    return Number.isFinite(n) && values[name] !== "" && (n < min || n > max) ? `Outside the training range (${Math.round(min).toLocaleString()} to ${Math.round(max).toLocaleString()}); capped inside the model.` : null;
  };

  return (
    <>
      <PageHeader title="Loan pricer" description="Enter an applicant and an offered rate; the trained PD and LGD models run in your browser and return expected loss, break-even APR, RAROC and a decision." />
      <SampleNotice meta={spec} />
      <div className="mb-4 flex flex-wrap items-center gap-2" role="group" aria-label="Preset applicants">
        <span className="text-[13px] text-muted-foreground">Presets</span>
        {Object.entries(PRESETS).map(([k, p]) => (
          <Button key={k} size="sm" variant={preset === k ? "default" : "outline"} onClick={() => applyPreset(k)} aria-pressed={preset === k}>{p.label}</Button>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-5">
        <section className="min-w-0 lg:col-span-3">
          <h2 className="mb-4 text-sm font-semibold">Inputs</h2>
          <div className="space-y-7">
            {groups.map((g) => (
              <fieldset key={g} className="min-w-0">
                <legend className="mb-3 border-b border-border pb-1 text-[13px] font-medium text-foreground w-full">{g}</legend>
                <div className="grid gap-3 sm:grid-cols-2">
                  {spec.form.numeric.filter((f) => f.group === g).map((f) => (
                    <div key={f.name} className="min-w-0">
                      <Label htmlFor={f.name}>{f.label}{f.unit ? ` (${f.unit})` : ""}</Label>
                      <Input id={f.name} inputMode="decimal" value={values[f.name] ?? ""} onChange={(e) => set(f.name, e.target.value)} aria-invalid={!!errors[f.name]} aria-describedby={`${f.name}-msg`} className={cn("mt-1", errors[f.name] && "border-loss")} />
                      <div id={`${f.name}-msg`} className={cn("mt-0.5 min-h-4 text-[13px]", errors[f.name] ? "text-loss" : "text-faint")}>{errors[f.name] ?? warn(f.name, f.min, f.max) ?? ""}</div>
                    </div>
                  ))}
                  {spec.form.categorical.filter((f) => f.group === g).map((f) => (
                    <div key={f.name} className="min-w-0">
                      <Label htmlFor={f.name}>{f.label}</Label>
                      <Select value={values[f.name] ?? f.default} onValueChange={(v) => set(f.name, v)}>
                        <SelectTrigger id={f.name} className="mt-1 w-full"><SelectValue /></SelectTrigger>
                        <SelectContent>{f.options.map((o) => <SelectItem key={o} value={o}>{o.replace(/_/g, " ")}</SelectItem>)}</SelectContent>
                      </Select>
                      <div className="min-h-4" />
                    </div>
                  ))}
                </div>
              </fieldset>
            ))}
            <fieldset className="min-w-0">
              <legend className="mb-3 border-b border-border pb-1 text-[13px] font-medium text-foreground w-full">Offer</legend>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <Label htmlFor="apr">Offered APR (%)</Label>
                  <Input id="apr" inputMode="decimal" value={values.apr ?? ""} onChange={(e) => set("apr", e.target.value)} aria-invalid={!!errors.apr} className={cn("mt-1", errors.apr && "border-loss")} />
                  <div className={cn("mt-0.5 min-h-4 text-[13px]", errors.apr ? "text-loss" : "text-faint")}>{errors.apr ?? "Term is fixed at 36 months"}</div>
                </div>
                <div>
                  <Label htmlFor="grade">Lending Club grade</Label>
                  <Select value={values.grade} onValueChange={(v) => set("grade", v)}>
                    <SelectTrigger id="grade" className="mt-1 w-full"><SelectValue /></SelectTrigger>
                    <SelectContent>{spec.form.grades.map((g) => <SelectItem key={g} value={g}>{g}</SelectItem>)}</SelectContent>
                  </Select>
                  <div className="mt-0.5 text-[13px] text-faint">Used by the LGD model only</div>
                </div>
              </div>
            </fieldset>
          </div>
        </section>

        <div className="min-w-0 lg:col-span-2">
          <section id="result" className="scroll-mt-4 lg:sticky lg:top-8" aria-live="polite">
            <h2 className="mb-4 text-sm font-semibold">Result</h2>
            <div>
              {!result ? (
                <p className="text-sm text-muted-foreground">Fix the highlighted fields to see a result.</p>
              ) : (
                <div className="space-y-4">
                  <div className="flex items-start justify-between gap-4 border-t border-foreground pt-3">
                    <div>
                      <div className="text-[13px] text-muted-foreground">Decision at {values.apr}% APR</div>
                      <div className="mt-1 text-2xl font-semibold tracking-[-0.03em]"><Status tone={result.approve ? "gain" : "loss"} className="text-2xl font-semibold">{result.approve ? "Approve" : "Decline"}</Status></div>
                    </div>
                    <div className="max-w-[55%] text-right text-[13px] text-muted-foreground">
                      {result.approve ? "The offered APR covers break-even and PD is within the cutoff."
                        : result.offeredApr < result.breakEvenApr ? `The offer is ${((result.breakEvenApr - result.offeredApr) * 1e4).toFixed(0)} bp below break-even.` : `PD is above the ${pct(spec.policy.pd_cutoff, 1)} cutoff.`}
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-x-5 gap-y-4">
                    <Stat label="Probability of default" value={pct(result.pd, 1)} sub="Calibrated, 36 months" />
                    <Stat label="Loss given default" value={pct(result.lgd, 1)} />
                    <Stat label="Exposure at default" value={usdFull(result.ead)} />
                    <Stat label="Expected loss" value={usdFull(result.el)} sub={`${pct(result.elRate, 2)} of loan`} />
                    <Stat label="Break-even APR" value={pct(result.breakEvenApr, 2)} sub={`Offered ${pct(result.offeredApr, 2)}`} />
                    <Stat label="RAROC at offer" value={pct(result.raroc, 1)} sub={`Hurdle ${pct(spec.finance.hurdle_rate, 0)}`} />
                  </div>
                  <div className="text-[13px] text-muted-foreground">Economic capital {usdFull(result.capital)} (Basel K {pct(result.k, 1)} of 12-month exposure). Raw model score {dec(result.rawScore, 3)}.</div>
                  <div>
                    <h3 className="mb-2 text-sm font-semibold">Top reasons raising risk</h3>
                    <Reasons s={result} />
                    <p className="mt-2 text-[13px] text-muted-foreground">Bars show each feature&apos;s contribution to the model score in log-odds (path attribution).</p>
                  </div>
                </div>
              )}
            </div>
          </section>
        </div>
      </div>
      {result && (
        <a href="#result" className="fixed inset-x-0 bottom-0 z-20 flex items-center justify-between gap-3 border-t border-border bg-background px-4 py-3 text-[13px] lg:hidden" aria-label="Jump to the result">
          <Status tone={result.approve ? "gain" : "loss"} className="text-sm font-semibold">{result.approve ? "Approve" : "Decline"}</Status>
          <span className="tabular-nums text-muted-foreground">PD {pct(result.pd, 1)} · break-even {pct(result.breakEvenApr, 2)}</span>
        </a>
      )}
      <Method>
        <p>The browser downloads the trained LightGBM trees and evaluates them directly. Features are rebuilt exactly as in training: capped, float32-rounded, with income ratios and the unemployment rate at the latest month.</p>
        <p>The raw score passes through the calibration fitted on 2014 loans to give PD. Two LGD trees give the probability of any recovery and the loss given recovery. Expected loss multiplies PD, LGD and the scheduled balance at the typical default month of the grade.</p>
        <p>Break-even APR is the rate at which annual profit after expected loss, funding and operating cost equals a 12% return on Basel capital. The decision approves when the offer covers break-even and PD is below the cutoff that maximised expected profit on the test book.</p>
      </Method>
    </>
  );
}
