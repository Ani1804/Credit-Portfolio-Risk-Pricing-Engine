/** Loan finance maths, mirroring src/credit_risk (ead.py, capital.py, pricing.py). */
import { normCdf, normInv } from "./stats";

export const PD_FLOOR = 0.0003;
export const PD_CAP = 0.9999;

/** Level monthly payment of an amortising loan; annualRate is a fraction. */
export function annuityPayment(principal: number, annualRate: number, n: number): number {
  const r = annualRate / 12;
  return r > 0 ? (principal * r) / (1 - Math.pow(1 + r, -n)) : principal / n;
}

/** Scheduled balance after k payments. */
export function scheduledBalance(principal: number, annualRate: number, n: number, k: number): number {
  const r = annualRate / 12;
  const kk = Math.min(Math.max(k, 0), n);
  if (r <= 0) return Math.max(principal * (1 - kk / n), 0);
  const pay = annuityPayment(principal, annualRate, n);
  return Math.max(principal * Math.pow(1 + r, kk) - (pay * (Math.pow(1 + r, kk) - 1)) / r, 0);
}

/** Average scheduled balance after payments 1..horizon. */
export function ead12m(principal: number, annualRate: number, n: number, horizon = 12): number {
  let s = 0;
  for (let k = 1; k <= horizon; k++) s += scheduledBalance(principal, annualRate, n, k);
  return s / horizon;
}

/** Mean of balances at the start of months 1..n. */
export function avgBalance(principal: number, apr: number, n: number): number {
  let s = 0;
  for (let k = 0; k < n; k++) s += scheduledBalance(principal, apr, n, k);
  return s / n;
}

export function annualInterest(principal: number, apr: number, n: number): number {
  return (annuityPayment(principal, apr, n) * n - principal) / (n / 12);
}

export function annualProfit(principal: number, apr: number, n: number, elYear: number, costOfFunds: number, opex: number): number {
  return annualInterest(principal, apr, n) - elYear - (costOfFunds + opex) * avgBalance(principal, apr, n);
}

export const raroc = (profit: number, capital: number): number => profit / capital;

/** Smallest APR with annual profit >= hurdle * capital, by bisection on [lo, hi]. */
export function breakEvenApr(
  principal: number, n: number, elYear: number, capital: number, costOfFunds: number, opex: number, hurdle: number, lo = 0, hi = 1,
): number {
  const f = (a: number) => annualProfit(principal, a, n, elYear, costOfFunds, opex) - hurdle * capital;
  if (f(lo) >= 0) return lo;
  if (f(hi) < 0) return hi;
  let a = lo, b = hi;
  for (let i = 0; i < 80; i++) {
    const m = (a + b) / 2;
    if (f(m) >= 0) b = m; else a = m;
    if (b - a < 1e-11) break;
  }
  return b;
}

/** Basel other-retail asset correlation. */
export function assetCorrelation(pd: number): number {
  const w = (1 - Math.exp(-35 * pd)) / (1 - Math.exp(-35));
  return 0.03 * w + 0.16 * (1 - w);
}

/** Basel capital requirement K as a fraction of EAD. */
export function capitalK(pd: number, lgd: number, confidence = 0.999): number {
  const p = Math.min(Math.max(pd, PD_FLOOR), PD_CAP);
  const r = assetCorrelation(p);
  const cond = normCdf((normInv(p) + Math.sqrt(r) * normInv(confidence)) / Math.sqrt(1 - r));
  return lgd * (cond - p);
}

/** Round half to even (matches numpy.round). */
export function roundHalfEven(x: number): number {
  const f = Math.floor(x);
  const d = x - f;
  if (d < 0.5) return f;
  if (d > 0.5) return f + 1;
  return f % 2 === 0 ? f : f + 1;
}
