import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { FILE_SCHEMAS, paritySchema, specSchema } from "@/lib/schemas";
import { annuityPayment, assetCorrelation, avgBalance, breakEvenApr, annualProfit, capitalK, scheduledBalance } from "./finance";
import { scoreApplicant, type Models } from "./predict";
import { normCdf, normInv } from "./stats";
import { Ensemble } from "./tree";

const DATA = path.resolve(__dirname, "../../public/data");
const load = (f: string): unknown => JSON.parse(readFileSync(path.join(DATA, f), "utf8"));

describe("finance (same hand-computed examples as the Python tests)", () => {
  it("annuity: $10,000 at 10% for 36 months is $322.67", () => {
    expect(annuityPayment(10000, 0.1, 36).toFixed(2)).toBe("322.67");
  });
  it("balance amortises to zero", () => {
    expect(scheduledBalance(10000, 0.1, 36, 0)).toBe(10000);
    expect(Math.abs(scheduledBalance(10000, 0.1, 36, 36))).toBeLessThan(1e-6);
  });
  it("Basel K for PD 2%, LGD 90% is 0.0927783", () => {
    expect(capitalK(0.02, 0.9)).toBeCloseTo(0.0927783, 6);
  });
  it("asset correlation limits and PD floor", () => {
    expect(assetCorrelation(0)).toBeCloseTo(0.16, 12);
    expect(assetCorrelation(1)).toBeCloseTo(0.03, 12);
    expect(capitalK(0, 0.9)).toBe(capitalK(0.0003, 0.9));
  });
  it("break-even APR is the root of annual profit minus the capital charge", () => {
    const a = breakEvenApr(10000, 36, 300, 900, 0.045, 0.02, 0.12);
    expect(annualProfit(10000, a, 36, 300, 0.045, 0.02)).toBeCloseTo(0.12 * 900, 4);
    expect(a).toBeGreaterThan(0.12);
    expect(a).toBeLessThan(0.15);
    expect(avgBalance(10000, a, 36)).toBeGreaterThan(0);
  });
  it("normal distribution helpers invert each other", () => {
    expect(normCdf(0)).toBeCloseTo(0.5, 15);
    expect(normInv(0.999)).toBeCloseTo(3.0902323061678, 9);
    for (const p of [1e-6, 0.01, 0.3, 0.5, 0.97, 0.9999]) expect(normCdf(normInv(p))).toBeCloseTo(p, 12);
  });
});

describe("schemas", () => {
  for (const [file, schema] of Object.entries(FILE_SCHEMAS)) {
    it(`${file} validates`, () => {
      expect(() => schema.parse(load(file))).not.toThrow();
    });
  }
});

describe("parity with the Python reference (1,000 test loans)", () => {
  const spec = specSchema.parse(load("feature_spec.json"));
  const models: Models = {
    pd: new Ensemble(load("pd_gbm.json") as ConstructorParameters<typeof Ensemble>[0]),
    lgd1: new Ensemble(load("lgd_stage1.json") as ConstructorParameters<typeof Ensemble>[0]),
    lgd2: new Ensemble(load("lgd_stage2.json") as ConstructorParameters<typeof Ensemble>[0]),
  };
  const cases = paritySchema.parse(load("parity_cases.json")).cases;

  it("scores, PD, LGD, break-even APR and reason codes match", () => {
    let maxRaw = 0, maxPd = 0, maxLgd = 0, maxBe = 0, maxFeat = 0, reasonHits = 0;
    for (const c of cases) {
      const s = scoreApplicant(c.input, Number(c.input.int_rate), spec, models);
      maxRaw = Math.max(maxRaw, Math.abs(s.rawScore - c.raw_score));
      maxPd = Math.max(maxPd, Math.abs(s.pd - c.pd));
      maxLgd = Math.max(maxLgd, Math.abs(s.lgd - c.lgd));
      maxBe = Math.max(maxBe, Math.abs(s.breakEvenApr - c.break_even_apr));
      spec.feature_names.forEach((n, i) => {
        const ref = c.features[n];
        if (ref === null) { expect(Number.isNaN(s.features[i])).toBe(true); return; }
        maxFeat = Math.max(maxFeat, Math.abs(s.features[i] - ref));
      });
      const a = s.reasons.map((r) => r.feature).sort().join("|");
      const b = [...c.reason_codes].sort().join("|");
      if (a === b) reasonHits++;
    }
    expect(maxFeat).toBeLessThan(1e-6);
    expect(maxRaw).toBeLessThan(1e-6);
    expect(maxPd).toBeLessThan(1e-6);
    expect(maxLgd).toBeLessThan(1e-6);
    expect(maxBe).toBeLessThan(1e-4); // 1 bp = 1e-4
    expect(reasonHits / cases.length).toBeGreaterThanOrEqual(0.95);
  });
});
