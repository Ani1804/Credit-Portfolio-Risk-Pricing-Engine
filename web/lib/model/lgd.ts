import type { Spec } from "@/lib/schemas";
import { Ensemble, sigmoid } from "./tree";

/** Two-stage LGD: P(no recovery) * 1 + P(recovery) * E[LGD | recovery]; falls back to the grade average when the model does not beat it. */
export function predictLgd(stage1: Ensemble, stage2: Ensemble, features: Float64Array, grade: string, spec: Spec): number {
  if (!spec.lgd.use_model) return spec.lgd.grade_benchmark[grade] ?? 0.9;
  const g = spec.form.grades.indexOf(grade);
  const x = new Float64Array(features.length + 1);
  x.set(features);
  x[features.length] = g < 0 ? NaN : g; // grade is the last LGD feature
  const p1 = sigmoid(stage1.predictRaw(x));
  const l2 = Math.min(Math.max(sigmoid(stage2.predictRaw(x)), 0), 1);
  return 1 - p1 + p1 * l2;
}
