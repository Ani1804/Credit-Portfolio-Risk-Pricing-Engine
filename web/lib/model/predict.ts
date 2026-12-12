import type { RawInput, Spec } from "@/lib/schemas";
import { calibrate } from "./calibrate";
import { buildFeatures } from "./features";
import { annualProfit, breakEvenApr, capitalK, ead12m, raroc, roundHalfEven, scheduledBalance } from "./finance";
import { predictLgd } from "./lgd";
import { reasonCodes, type Reason } from "./reasons";
import { Ensemble, sigmoid } from "./tree";

export interface Models { pd: Ensemble; lgd1: Ensemble; lgd2: Ensemble }

export interface Scored {
  features: Float64Array;
  rawScore: number;
  pd: number;
  lgd: number;
  ead: number;
  ead12m: number;
  el: number;
  elRate: number;
  pd12m: number;
  k: number;
  capital: number;
  breakEvenApr: number;
  offeredApr: number;
  profitYear: number;
  raroc: number;
  approve: boolean;
  reasons: Reason[];
}

/** Score one applicant end to end with the exported models (the same definitions as the Python reference). */
export function scoreApplicant(raw: RawInput, offeredApr: number, spec: Spec, m: Models): Scored {
  const n = spec.term_months;
  const grade = String(raw.grade);
  const loan = Number(raw.loan_amnt);
  const features = buildFeatures(raw, spec);
  const rawScore = m.pd.predictRaw(features);
  const pd = calibrate(spec.calibrator, sigmoid(rawScore));
  const lgd = predictLgd(m.lgd1, m.lgd2, features, grade, spec);
  const month = roundHalfEven(spec.default_month_by_grade[grade] ?? n / 2);
  const ead = scheduledBalance(loan, offeredApr, n, month);
  const e12 = ead12m(loan, offeredApr, n);
  const el = pd * lgd * ead;
  const pd12m = pd * (spec.pd12_ratio_by_grade[grade] ?? 0.4);
  const k = capitalK(pd12m, lgd, spec.finance.basel_confidence);
  const capital = k * e12;
  const f = spec.finance;
  const elYear = el / (n / 12);
  const be = breakEvenApr(loan, n, elYear, capital, f.cost_of_funds, f.operating_cost, f.hurdle_rate);
  const profitYear = annualProfit(loan, offeredApr, n, elYear, f.cost_of_funds, f.operating_cost);
  const { contrib } = m.pd.saabas(features);
  return {
    features, rawScore, pd, lgd, ead, ead12m: e12, el, elRate: el / loan, pd12m, k, capital, breakEvenApr: be, offeredApr,
    profitYear, raroc: raroc(profitYear, capital), approve: offeredApr >= be && pd <= spec.policy.pd_cutoff,
    reasons: reasonCodes(contrib, spec.feature_names),
  };
}
