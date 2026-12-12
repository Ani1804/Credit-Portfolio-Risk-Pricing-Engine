import type { Calibrator } from "@/lib/schemas";

/** Map a raw model probability to a calibrated PD (isotonic = clipped piecewise linear; Platt = logistic on the logit). */
export function calibrate(c: Calibrator, p: number): number {
  if (c.method === "platt") {
    const q = Math.min(Math.max(p, 1e-6), 1 - 1e-6);
    return 1 / (1 + Math.exp(-(c.a * Math.log(q / (1 - q)) + c.b)));
  }
  const { x, y } = c;
  if (p <= x[0]) return y[0];
  if (p >= x[x.length - 1]) return y[y.length - 1];
  let lo = 0, hi = x.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (x[mid] <= p) lo = mid; else hi = mid;
  }
  return y[lo] + ((y[hi] - y[lo]) * (p - x[lo])) / (x[hi] - x[lo]);
}
