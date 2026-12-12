/** Reproduces src/credit_risk/features.py build_features exactly (float32 rounding included). */
import type { RawInput, Spec } from "@/lib/schemas";
import { annuityPayment } from "./finance";

const f32 = Math.fround;
const num = (v: number | string | null | undefined): number => (typeof v === "number" ? v : NaN);

/** Feature vector in `spec.feature_names` order; categoricals are integer codes (NaN when unseen). */
export function buildFeatures(raw: RawInput, spec: Spec): Float64Array {
  const out = new Float64Array(spec.feature_names.length);
  const inc = Math.max(num(raw.annual_inc), 1);
  const loan = num(raw.loan_amnt);
  spec.feature_names.forEach((name, i) => {
    if (spec.numeric.includes(name)) {
      const v = f32(num(raw[name]));
      out[i] = Number.isNaN(v) ? NaN : Math.min(v, f32(spec.caps[name]));
      return;
    }
    if (spec.categorical.includes(name)) {
      const idx = spec.categories[name].indexOf(String(raw[name] ?? ""));
      out[i] = idx < 0 ? NaN : idx;
      return;
    }
    switch (name) {
      case "credit_history_months": out[i] = f32(num(raw.credit_history_months)); break;
      case "fico_mid": out[i] = f32((num(raw.fico_range_low) + num(raw.fico_range_high)) / 2); break;
      case "log_annual_inc": out[i] = f32(Math.log(inc)); break;
      case "loan_to_income": out[i] = f32(loan / inc); break;
      case "revol_bal_to_inc": out[i] = f32(num(raw.revol_bal) / inc); break;
      case "installment_to_income":
        out[i] = f32(annuityPayment(loan, spec.constants.reference_rate, spec.constants.term_months) / (inc / 12));
        break;
      case "unrate_at_issue": out[i] = f32(num(raw.unrate_at_issue)); break;
      case "unrate_change_12m": out[i] = f32(num(raw.unrate_change_12m)); break;
      default:
        if (name.endsWith("_missing")) {
          out[i] = Number.isNaN(num(raw[name.slice(0, -"_missing".length)])) ? 1 : 0;
        } else {
          throw new Error(`unknown feature ${name}`);
        }
    }
  });
  return out;
}
