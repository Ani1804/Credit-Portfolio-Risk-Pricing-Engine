"use client";
import { useMemo } from "react";
import { Ensemble, type Dump } from "@/lib/model/tree";
import type { Models } from "@/lib/model/predict";
import { useData } from "@/lib/use-data";

/** Load the exported trees and spec; models are built once the validated files arrive. */
export function useModels() {
  const spec = useData("feature_spec.json");
  const pd = useData("pd_gbm.json");
  const l1 = useData("lgd_stage1.json");
  const l2 = useData("lgd_stage2.json");
  const states = [spec, pd, l1, l2];
  const err = states.find((s) => s.status === "error");
  const ready = spec.status === "ready" && pd.status === "ready" && l1.status === "ready" && l2.status === "ready";
  const models: Models | null = useMemo(
    () => (spec.status === "ready" && pd.status === "ready" && l1.status === "ready" && l2.status === "ready"
      ? { pd: new Ensemble(pd.data as unknown as Dump), lgd1: new Ensemble(l1.data as unknown as Dump), lgd2: new Ensemble(l2.data as unknown as Dump) }
      : null),
    [spec, pd, l1, l2],
  );
  return {
    spec: spec.status === "ready" ? spec.data : null,
    models,
    loading: !ready && !err,
    error: err && err.status === "error" ? err.error : null,
  };
}
