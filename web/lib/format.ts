/** Consistent number formats: $1.24B, 4.31%, 0.712, 180 bp. */
const nf = (d: number, min = d) => new Intl.NumberFormat("en-US", { minimumFractionDigits: min, maximumFractionDigits: d });

export function usd(v: number, digits = 2): string {
  const a = Math.abs(v);
  const s = a >= 1e9 ? `${nf(digits).format(a / 1e9)}B` : a >= 1e6 ? `${nf(digits).format(a / 1e6)}M` : a >= 1e4 ? `${nf(a >= 1e5 ? 0 : 1).format(a / 1e3)}K` : nf(0).format(a);
  return `${v < 0 ? "-" : ""}$${s}`;
}
export const usdFull = (v: number): string => `${v < 0 ? "-" : ""}$${nf(0).format(Math.abs(v))}`;
export const pct = (v: number, digits = 2): string => `${nf(digits).format(v * 100)}%`;
export const pctSigned = (v: number, digits = 1): string => `${v >= 0 ? "+" : "-"}${nf(digits).format(Math.abs(v) * 100)}%`;
export const dec = (v: number, digits = 3): string => nf(digits).format(v);
export const int = (v: number): string => nf(0).format(v);
export const bp = (v: number): string => `${v >= 0 ? "+" : "-"}${nf(0).format(Math.abs(v))} bp`;
export const pp = (v: number): string => `${v >= 0 ? "+" : "-"}${nf(1).format(Math.abs(v))} pp`;

const LABELS: Record<string, string> = {
  fico_mid: "FICO score", annual_inc: "Annual income", log_annual_inc: "Annual income (log)", loan_amnt: "Loan amount", dti: "Debt-to-income",
  revol_util: "Revolving utilisation", revol_bal: "Revolving balance", acc_open_past_24mths: "Accounts opened, 24 months",
  inq_last_6mths: "Inquiries, 6 months", delinq_2yrs: "Delinquencies, 2 years", pub_rec: "Public records", mort_acc: "Mortgage accounts",
  open_acc: "Open accounts", total_acc: "Total accounts", emp_length: "Employment length", credit_history_months: "Credit history",
  loan_to_income: "Loan-to-income", revol_bal_to_inc: "Revolving balance / income", installment_to_income: "Instalment / income",
  unrate_at_issue: "Unemployment at issue", unrate_change_12m: "Unemployment change, 12m", home_ownership: "Home ownership",
  verification_status: "Income verification", purpose: "Loan purpose", addr_state: "State", initial_list_status: "Listing status",
  application_type: "Application type", bc_util: "Bankcard utilisation", percent_bc_gt_75: "Bankcards above 75%", tot_cur_bal: "Total current balance",
  total_rev_hi_lim: "Revolving credit limit", avg_cur_bal: "Average current balance", num_actv_rev_tl: "Active revolving trades",
  num_tl_90g_dpd_24m: "Trades 90+ days late", mo_sin_old_rev_tl_op: "Oldest revolving account", mo_sin_rcnt_tl: "Most recent trade",
  mths_since_last_delinq: "Months since delinquency", mths_since_last_record: "Months since public record", pub_rec_bankruptcies: "Bankruptcies",
  mths_since_last_delinq_missing: "No prior delinquency", mths_since_last_record_missing: "No public record",
};
export const featureLabel = (n: string): string => LABELS[n] ?? n.replace(/_/g, " ");
