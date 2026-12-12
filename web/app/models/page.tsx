"use client";
import type { ColumnDef } from "@tanstack/react-table";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { axisProps, C, ChartTooltip, Legend } from "@/components/charts";
import { DataTable } from "@/components/data-table";
import { ChartCard, DataBoundary, Kpi, KpiRow, Method, PageHeader } from "@/components/page";
import { Status } from "@/components/status";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { dec, featureLabel, int, pct } from "@/lib/format";
import type { Models } from "@/lib/schemas";
import { useData } from "@/lib/use-data";

const lab = (t: string, y?: boolean) =>
  y
    ? { value: t, angle: -90, position: "insideLeft" as const, offset: 6, style: { textAnchor: "middle" as const }, fill: "var(--muted-foreground)", fontSize: 12 }
    : { value: t, position: "insideBottom" as const, offset: -10, fill: "var(--muted-foreground)", fontSize: 12 };
const cfg = { margin: { top: 8, right: 12, bottom: 16, left: 0 } };

function PdTab({ m }: { m: Models }) {
  const [feat, setFeat] = useState(m.pd.scorecard_points[0]?.feature ?? "");
  const feats = Array.from(new Set(m.pd.scorecard_points.map((r) => r.feature)));
  const roc = m.pd.roc.gbm.fpr.map((x, i) => ({ fpr: x * 100, gbm: m.pd.roc.gbm.tpr[i] * 100, scorecard: m.pd.roc.scorecard.tpr[i] * 100, ksg: m.pd.roc.gbm.ks_gap[i] * 100, kss: m.pd.roc.scorecard.ks_gap[i] * 100 }));
  const cal = m.pd.calibration.gbm.map((r, i) => ({ expected: r.expected * 100, gbm: r.observed * 100, scorecard: m.pd.calibration.scorecard[i].observed * 100 }));
  const shap = m.pd.shap.map((r) => ({ name: featureLabel(r.feature), v: r.mean_abs_shap }));
  const t = (k: "gbm" | "scorecard") => m.pd[k].test;
  const rows = [
    { metric: "AUC", a: dec(t("scorecard").auc), b: dec(t("gbm").auc) }, { metric: "Gini", a: dec(t("scorecard").gini), b: dec(t("gbm").gini) },
    { metric: "KS", a: dec(t("scorecard").ks), b: dec(t("gbm").ks) }, { metric: "Brier score", a: dec(t("scorecard").brier, 4), b: dec(t("gbm").brier, 4) },
    { metric: "Log loss", a: dec(t("scorecard").logloss, 4), b: dec(t("gbm").logloss, 4) }, { metric: "Mean predicted PD", a: pct(t("scorecard").mean_pred), b: pct(t("gbm").mean_pred) },
    { metric: "Observed default rate", a: pct(t("gbm").observed), b: pct(t("gbm").observed) },
  ];
  const cols: ColumnDef<(typeof rows)[number], unknown>[] = [{ accessorKey: "metric", header: "2015 test set" }, { accessorKey: "a", header: "WoE scorecard" }, { accessorKey: "b", header: "LightGBM" }];
  const pts = m.pd.scorecard_points.filter((r) => r.feature === feat);
  return (
    <div className="space-y-4">
      <KpiRow>
        <Kpi label="LightGBM test AUC" value={dec(t("gbm").auc)} context={`Scorecard ${dec(t("scorecard").auc)}`} />
        <Kpi label="Gini" value={dec(t("gbm").gini)} />
        <Kpi label="KS" value={dec(t("gbm").ks)} />
        <Kpi label="Calibration" value={m.pd.methods.gbm} context="Chosen on out-of-fold Brier score" />
        <Kpi label="Trees" value={int(m.pd.best_iteration)} context={`${m.pd.optuna.n_trials} tuning trials`} />
      </KpiRow>
      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title={`The boosted model separates good from bad loans better than the scorecard (AUC ${dec(t("gbm").auc)} vs ${dec(t("scorecard").auc)})`} description="ROC curve, 2015 test loans">
          <Legend items={[{ label: "LightGBM", color: C.accent }, { label: "WoE scorecard", color: C.second }, { label: "No skill", color: C.neutral, dashed: true }]} />
          <div className="h-64" role="img" aria-label="ROC curves"><ResponsiveContainer width="100%" height="100%"><LineChart data={roc} {...cfg}><CartesianGrid /><XAxis dataKey="fpr" type="number" domain={[0, 100]} {...axisProps} tickFormatter={(v: number) => `${v}%`} label={lab("False positive rate (%)")} /><YAxis {...axisProps} width={52} tickFormatter={(v: number) => `${v}%`} label={lab("True positive rate (%)", true)} />
            <Tooltip content={<ChartTooltip format={(v) => `${v.toFixed(1)}%`} title={(l) => `FPR ${Number(l).toFixed(1)}%`} />} />
            <Line dataKey="gbm" name="LightGBM" stroke={C.accent} strokeWidth={2} dot={false} isAnimationActive={false} /><Line dataKey="scorecard" name="Scorecard" stroke={C.second} strokeWidth={2} dot={false} isAnimationActive={false} />
            <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 100, y: 100 }]} stroke={C.neutral} strokeDasharray="4 3" /></LineChart></ResponsiveContainer></div>
        </ChartCard>
        <ChartCard title={`KS statistic of ${dec(t("gbm").ks)}: the widest gap between bad and good loans`} description="True minus false positive rate along the ROC curve">
          <Legend items={[{ label: "LightGBM", color: C.accent }, { label: "WoE scorecard", color: C.second }]} />
          <div className="h-64" role="img" aria-label="KS gap curves"><ResponsiveContainer width="100%" height="100%"><LineChart data={roc} {...cfg}><CartesianGrid /><XAxis dataKey="fpr" type="number" domain={[0, 100]} {...axisProps} tickFormatter={(v: number) => `${v}%`} label={lab("False positive rate (%)")} /><YAxis {...axisProps} width={52} tickFormatter={(v: number) => `${v}`} label={lab("TPR minus FPR (pp)", true)} />
            <Tooltip content={<ChartTooltip format={(v) => `${v.toFixed(1)} pp`} title={(l) => `FPR ${Number(l).toFixed(1)}%`} />} />
            <Line dataKey="ksg" name="LightGBM" stroke={C.accent} strokeWidth={2} dot={false} isAnimationActive={false} /><Line dataKey="kss" name="Scorecard" stroke={C.second} strokeWidth={2} dot={false} isAnimationActive={false} /></LineChart></ResponsiveContainer></div>
        </ChartCard>
        <ChartCard title="Calibrated PD tracks observed default rates across deciles" description="Observed vs mean predicted default rate, 10 equal-count bins, 2015 test loans">
          <Legend items={[{ label: "LightGBM", color: C.accent }, { label: "WoE scorecard", color: C.second }, { label: "Perfect", color: C.neutral, dashed: true }]} />
          <div className="h-64" role="img" aria-label="Calibration plot"><ResponsiveContainer width="100%" height="100%"><LineChart data={cal} {...cfg}><CartesianGrid /><XAxis dataKey="expected" type="number" domain={["dataMin", "dataMax"]} {...axisProps} tickFormatter={(v: number) => `${v.toFixed(0)}%`} label={lab("Mean predicted PD (%)")} /><YAxis {...axisProps} width={52} tickFormatter={(v: number) => `${v.toFixed(0)}%`} label={lab("Observed default rate (%)", true)} />
            <Tooltip content={<ChartTooltip format={(v) => `${v.toFixed(1)}%`} title={(l) => `Predicted ${Number(l).toFixed(1)}%`} />} />
            <Line dataKey="gbm" name="LightGBM" stroke={C.accent} strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} /><Line dataKey="scorecard" name="Scorecard" stroke={C.second} strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
            <ReferenceLine segment={[{ x: cal[0].expected, y: cal[0].expected }, { x: cal[cal.length - 1].expected, y: cal[cal.length - 1].expected }]} stroke={C.neutral} strokeDasharray="4 3" /></LineChart></ResponsiveContainer></div>
        </ChartCard>
        <ChartCard title={`${featureLabel(m.pd.shap[0].feature)} is the strongest driver of default risk`} description="Mean absolute SHAP value, top 15 features (log-odds)">
          <div className="h-[28rem]" role="img" aria-label="SHAP feature importance"><ResponsiveContainer width="100%" height="100%"><BarChart data={shap} layout="vertical" margin={{ top: 4, right: 12, bottom: 16, left: 4 }}><CartesianGrid horizontal={false} /><XAxis type="number" {...axisProps} label={lab("Mean |SHAP| (log-odds)")} /><YAxis type="category" dataKey="name" {...axisProps} width={170} interval={0} tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
            <Tooltip cursor={{ fill: "var(--muted)" }} content={<ChartTooltip format={(v) => v.toFixed(3)} />} /><Bar isAnimationActive={false} dataKey="v" name="Mean |SHAP|" fill={C.accent} radius={[0, 3, 3, 0]} /></BarChart></ResponsiveContainer></div>
        </ChartCard>
      </div>
      <DataTable data={rows} columns={cols} caption="Scorecard against LightGBM on the test set" />
      <ChartCard title="Scorecard points by bin" description="Higher points mean lower risk. Base 600 points at 50:1 good-to-bad odds, 20 points to double the odds.">
        <div className="mb-3 max-w-xs"><Select value={feat} onValueChange={setFeat}><SelectTrigger aria-label="Scorecard feature"><SelectValue /></SelectTrigger><SelectContent>{feats.map((f) => <SelectItem key={f} value={f}>{featureLabel(f)}</SelectItem>)}</SelectContent></Select></div>
        <DataTable data={pts} columns={[{ accessorKey: "bin", header: "Bin" }, { accessorKey: "count", header: "Loans", cell: (c) => int(c.getValue() as number) }, { accessorKey: "bad_rate", header: "Default rate", cell: (c) => pct(c.getValue() as number, 1) }, { accessorKey: "woe", header: "WoE", cell: (c) => dec(c.getValue() as number) }, { accessorKey: "points", header: "Points", cell: (c) => (c.getValue() as number).toFixed(1) }] as ColumnDef<(typeof pts)[number], unknown>[]} />
      </ChartCard>
    </div>
  );
}

function LgdTab({ m }: { m: Models }) {
  const l = m.lgd;
  const hist = l.hist.counts.map((c, i) => ({ x: ((l.hist.edges[i] + l.hist.edges[i + 1]) / 2) * 100, c }));
  const dec_ = l.decile.map((r) => ({ pred: r.pred * 100, obs: r.obs * 100 }));
  const lo = Math.min(...dec_.map((r) => Math.min(r.pred, r.obs))), hi = Math.max(...dec_.map((r) => Math.max(r.pred, r.obs)));
  return (
    <div className="space-y-4">
      <KpiRow>
        <Kpi label="Mean observed LGD" value={pct(l.mean_observed, 1)} context={`${pct(l.share_with_recovery, 0)} of defaults recovered something`} />
        <Kpi label="Test MAE, two-stage" value={dec(l.metrics.mae_model, 4)} context={`Grade average ${dec(l.metrics.mae_grade_benchmark, 4)}`} />
        <Kpi label="Test RMSE, two-stage" value={dec(l.metrics.rmse_model, 4)} context={`Grade average ${dec(l.metrics.rmse_grade_benchmark, 4)}`} />
        <Kpi label="Used downstream" value={l.model_beats_benchmark ? "Two-stage" : "Grade average"} context={l.model_beats_benchmark ? "Beats the benchmark on MAE" : "Benchmark has the lower MAE"} />
      </KpiRow>
      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title="Most defaults lose nearly the whole balance" description="Observed loss given default, defaulted loans in the development sample">
          <div className="h-64" role="img" aria-label="LGD distribution"><ResponsiveContainer width="100%" height="100%"><BarChart data={hist} {...cfg}><CartesianGrid vertical={false} /><XAxis dataKey="x" type="number" domain={[0, 100]} {...axisProps} tickFormatter={(v: number) => `${v}%`} label={lab("Loss given default (% of EAD)")} /><YAxis {...axisProps} width={52} label={lab("Loans (count)", true)} /><Tooltip cursor={{ fill: "var(--muted)" }} content={<ChartTooltip format={(v) => v.toLocaleString()} title={(x) => `LGD about ${Number(x).toFixed(0)}%`} />} /><Bar isAnimationActive={false} dataKey="c" name="Loans" fill={C.accent} /></BarChart></ResponsiveContainer></div>
        </ChartCard>
        <ChartCard title="Predicted LGD against observed by decile" description="Mean LGD, 10 equal-count bins of predicted LGD, 2015 test defaults">
          <Legend items={[{ label: "Model", color: C.accent }, { label: "Perfect", color: C.neutral, dashed: true }]} />
          <div className="h-64" role="img" aria-label="LGD calibration"><ResponsiveContainer width="100%" height="100%"><LineChart data={dec_} {...cfg}><CartesianGrid /><XAxis dataKey="pred" type="number" domain={["dataMin", "dataMax"]} {...axisProps} tickFormatter={(v: number) => `${v.toFixed(0)}%`} label={lab("Mean predicted LGD (%)")} /><YAxis {...axisProps} domain={[Math.floor(lo - 1), Math.ceil(hi + 1)]} width={52} tickFormatter={(v: number) => `${v}%`} label={lab("Mean observed LGD (%)", true)} />
            <Tooltip content={<ChartTooltip format={(v) => `${v.toFixed(1)}%`} title={(x) => `Predicted ${Number(x).toFixed(1)}%`} />} /><Line dataKey="obs" name="Observed" stroke={C.accent} strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
            <ReferenceLine segment={[{ x: lo, y: lo }, { x: hi, y: hi }]} stroke={C.neutral} strokeDasharray="4 3" /></LineChart></ResponsiveContainer></div>
        </ChartCard>
      </div>
    </div>
  );
}

function SurvivalTab({ m }: { m: Models }) {
  const grades = Object.keys(m.survival.by_grade);
  const [g, setG] = useState(grades.includes("C") ? "C" : grades[0]);
  const cur = m.survival.by_grade[g];
  const data = m.survival.months.map((t, i) => ({ t, km: cur.km[i] * 100, pred: cur.predicted[i] * 100 }));
  const gap = (cur.predicted[35] - cur.km[35]) * 100;
  return (
    <div className="space-y-4">
      <KpiRow>
        <Kpi label="Test concordance index" value={dec(m.survival.c_index)} context="Cox model, 2015 vintage" />
        <Kpi label={`Grade ${g} loans`} value={int(cur.n)} />
        <Kpi label={`Month-36 gap, grade ${g}`} value={`${gap >= 0 ? "+" : ""}${gap.toFixed(1)} pp`} context="Predicted minus Kaplan-Meier" />
        <Kpi label="Proportional hazards" value={m.survival.ph_violations.length ? `${m.survival.ph_violations.length} flagged` : "No violations"} context="Test at the 1% level" />
      </KpiRow>
      <div className="max-w-xs"><Select value={g} onValueChange={setG}><SelectTrigger aria-label="Grade"><SelectValue /></SelectTrigger><SelectContent>{grades.map((x) => <SelectItem key={x} value={x}>Grade {x}</SelectItem>)}</SelectContent></Select></div>
      <ChartCard title={`Grade ${g}: Cox-predicted default timing ${Math.abs(gap) < 3 ? "stays within 3 pp of" : "diverges from"} the Kaplan-Meier curve at month 36`} description="Cumulative default probability by month since origination, 2015 test loans">
        <Legend items={[{ label: "Kaplan-Meier (observed)", color: C.second }, { label: "Cox predicted", color: C.accent, dashed: true }]} />
        <div className="h-72" role="img" aria-label="Predicted and observed cumulative default"><ResponsiveContainer width="100%" height="100%"><LineChart data={data} {...cfg}><CartesianGrid /><XAxis dataKey="t" type="number" domain={[1, 36]} {...axisProps} label={lab("Months since origination")} /><YAxis {...axisProps} width={52} tickFormatter={(v: number) => `${v}%`} label={lab("Cumulative default (%)", true)} />
          <Tooltip content={<ChartTooltip format={(v) => `${v.toFixed(1)}%`} title={(x) => `Month ${x}`} />} /><Line dataKey="km" name="Kaplan-Meier" stroke={C.second} strokeWidth={2} dot={false} isAnimationActive={false} /><Line dataKey="pred" name="Cox predicted" stroke={C.accent} strokeWidth={2} strokeDasharray="5 3" dot={false} isAnimationActive={false} /></LineChart></ResponsiveContainer></div>
      </ChartCard>
    </div>
  );
}

function StabilityTab({ m }: { m: Models }) {
  const s = m.stability;
  const tone = (x: string) => (x === "stable" ? "gain" : x === "monitor" ? "warn" : "loss") as "gain" | "warn" | "loss";
  const bt = s.backtest.map((r) => ({ year: r.year, observed: r.observed * 100, predicted: r.predicted * 100 }));
  const worst = [...s.psi].sort((a, b) => b.psi - a.psi)[0];
  return (
    <div className="space-y-4">
      <KpiRow>
        <Kpi label="Highest PSI" value={dec(worst.psi)} context={`${worst.feature}, ${worst.status}`} />
        <Kpi label="Hosmer-Lemeshow p-value" value={s.hosmer_lemeshow.p < 0.001 ? "< 0.001" : dec(s.hosmer_lemeshow.p)} context={`Chi-square ${s.hosmer_lemeshow.stat.toFixed(1)}`} />
        <Kpi label="Deciles rejected at 5%" value={`${s.binomial.filter((b) => b.reject_5pct).length} of ${s.binomial.length}`} context="Binomial test on mean PD" />
      </KpiRow>
      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title="Predicted default rate follows the vintage pattern, with the largest misses in the latest years" description="Observed vs predicted default rate by issue year">
          <Legend items={[{ label: "Observed", color: C.second }, { label: "Predicted", color: C.accent, dashed: true }]} />
          <div className="h-64" role="img" aria-label="Backtest by vintage"><ResponsiveContainer width="100%" height="100%"><LineChart data={bt} {...cfg}><CartesianGrid /><XAxis dataKey="year" type="number" domain={["dataMin", "dataMax"]} {...axisProps} allowDecimals={false} label={lab("Issue year")} /><YAxis {...axisProps} width={52} tickFormatter={(v: number) => `${v}%`} label={lab("Default rate (%)", true)} />
            <Tooltip content={<ChartTooltip format={(v) => `${v.toFixed(1)}%`} />} /><Line dataKey="observed" name="Observed" stroke={C.second} strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} /><Line dataKey="predicted" name="Predicted" stroke={C.accent} strokeWidth={2} strokeDasharray="5 3" dot={{ r: 3 }} isAnimationActive={false} /></LineChart></ResponsiveContainer></div>
        </ChartCard>
        <ChartCard title="Population stability, 2007-13 training vs 2015 test" description="PSI below 0.1 is stable, 0.1 to 0.25 needs monitoring, above 0.25 needs action">
          <DataTable data={s.psi} columns={[{ accessorKey: "feature", header: "Variable", cell: (c) => featureLabel(c.getValue() as string) }, { accessorKey: "psi", header: "PSI", cell: (c) => dec(c.getValue() as number) }, { accessorKey: "status", header: "Status", cell: (c) => <Status tone={tone(c.getValue() as string)}>{c.getValue() as string}</Status> }] as ColumnDef<(typeof s.psi)[number], unknown>[]} className="border-0" />
        </ChartCard>
      </div>
      <ChartCard title="Calibration by PD decile" description="Observed against expected defaults, with a two-sided binomial test">
        <DataTable data={s.binomial} columns={[{ accessorKey: "band", header: "Decile" }, { accessorKey: "n", header: "Loans", cell: (c) => int(c.getValue() as number) }, { accessorKey: "expected", header: "Expected", cell: (c) => pct(c.getValue() as number) }, { accessorKey: "observed", header: "Observed", cell: (c) => pct(c.getValue() as number) }, { accessorKey: "p_value", header: "p-value", cell: (c) => ((c.getValue() as number) < 0.001 ? "< 0.001" : dec(c.getValue() as number)) }, { accessorKey: "reject_5pct", header: "Reject at 5%", cell: (c) => <Status tone={c.getValue() ? "loss" : "gain"}>{c.getValue() ? "yes" : "no"}</Status> }] as ColumnDef<(typeof s.binomial)[number], unknown>[]} className="border-0" />
      </ChartCard>
      <ChartCard title="Sensitivity of expected loss and capital to PD" description="Every PD scaled by the factor shown">
        <DataTable data={s.sensitivity} columns={[{ accessorKey: "factor", header: "PD change", cell: (c) => `${(((c.getValue() as number) - 1) * 100).toFixed(0)}%` }, { accessorKey: "el", header: "Expected loss", cell: (c) => `$${((c.getValue() as number) / 1e6).toFixed(1)}M` }, { accessorKey: "capital", header: "Basel capital", cell: (c) => `$${((c.getValue() as number) / 1e6).toFixed(1)}M` }] as ColumnDef<(typeof s.sensitivity)[number], unknown>[]} className="border-0" />
      </ChartCard>
    </div>
  );
}

export default function ModelsPage() {
  const s = useData("models.json");
  return (
    <>
      <PageHeader title="Model performance" description="How well the PD, LGD and survival models rank, calibrate and hold up out of time, and whether the inputs have drifted since training." />
      <DataBoundary state={s}>
        {(m) => (
          <>
            <Tabs defaultValue="pd" className="min-w-0">
              <TabsList aria-label="Model area" className="max-w-full overflow-x-auto"><TabsTrigger value="pd">PD</TabsTrigger><TabsTrigger value="lgd">LGD</TabsTrigger><TabsTrigger value="survival">Survival</TabsTrigger><TabsTrigger value="stability">Stability</TabsTrigger></TabsList>
              <TabsContent value="pd"><PdTab m={m} /></TabsContent>
              <TabsContent value="lgd"><LgdTab m={m} /></TabsContent>
              <TabsContent value="survival"><SurvivalTab m={m} /></TabsContent>
              <TabsContent value="stability"><StabilityTab m={m} /></TabsContent>
            </Tabs>
            <Method>
              <p>All metrics use the out-of-time split: train on 2007 to 2013 loans, tune on 2014, test on 2015. The scorecard is a logistic regression on weight-of-evidence bins; the challenger is a LightGBM model with monotone constraints on risk-direction features.</p>
              <p>Calibration is fitted on the 2014 loans. LGD is a two-stage model. Survival uses a Cox model for timing, anchored to the calibrated lifetime PD. PSI compares feature and score distributions between training and test years.</p>
            </Method>
          </>
        )}
      </DataBoundary>
    </>
  );
}
