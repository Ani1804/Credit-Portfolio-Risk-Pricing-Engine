/** Evaluator for LightGBM `dump_model` JSON: raw scores and Saabas path attributions. */

export interface DumpNode {
  split_feature?: number;
  threshold?: number | string;
  decision_type?: string;
  default_left?: boolean;
  missing_type?: "None" | "Zero" | "NaN";
  internal_value?: number;
  left_child?: DumpNode;
  right_child?: DumpNode;
  leaf_value?: number;
}

export interface Dump {
  feature_names: string[];
  objective: string;
  tree_info: { tree_structure: DumpNode }[];
}

const ZERO_EPS = 1e-35;
const MISSING_CODE = { None: 0, Zero: 1, NaN: 2 } as const;

interface FlatTree {
  feature: Int32Array;
  threshold: Float64Array;
  isCat: Uint8Array;
  catSets: (Set<number> | null)[];
  defaultLeft: Uint8Array;
  missing: Uint8Array;
  left: Int32Array;
  right: Int32Array;
  value: Float64Array; // internal node values
  leaf: Float64Array;
}

function flatten(root: DumpNode): FlatTree {
  const feature: number[] = [], threshold: number[] = [], isCat: number[] = [], defaultLeft: number[] = [];
  const missing: number[] = [], left: number[] = [], right: number[] = [], value: number[] = [];
  const catSets: (Set<number> | null)[] = [];
  const leaf: number[] = [];
  const walk = (n: DumpNode): number => {
    if (n.leaf_value !== undefined) {
      leaf.push(n.leaf_value);
      return -leaf.length; // leaf k is encoded as -(k+1)
    }
    const i = feature.length;
    feature.push(n.split_feature as number);
    const cat = n.decision_type === "==";
    isCat.push(cat ? 1 : 0);
    threshold.push(cat ? NaN : Number(n.threshold));
    catSets.push(cat ? new Set(String(n.threshold).split("||").map(Number)) : null);
    defaultLeft.push(n.default_left ? 1 : 0);
    missing.push(MISSING_CODE[n.missing_type ?? "None"]);
    value.push(n.internal_value as number);
    left.push(0);
    right.push(0);
    left[i] = walk(n.left_child as DumpNode);
    right[i] = walk(n.right_child as DumpNode);
    return i;
  };
  const r = walk(root);
  if (r < 0) {
    // single-leaf tree: one dummy internal node whose value is the leaf
    return {
      feature: Int32Array.of(0), threshold: Float64Array.of(0), isCat: Uint8Array.of(0), catSets: [null],
      defaultLeft: Uint8Array.of(1), missing: Uint8Array.of(0), left: Int32Array.of(-1), right: Int32Array.of(-1),
      value: Float64Array.of(leaf[0]), leaf: Float64Array.of(leaf[0]),
    };
  }
  return {
    feature: Int32Array.from(feature), threshold: Float64Array.from(threshold), isCat: Uint8Array.from(isCat), catSets,
    defaultLeft: Uint8Array.from(defaultLeft), missing: Uint8Array.from(missing), left: Int32Array.from(left),
    right: Int32Array.from(right), value: Float64Array.from(value), leaf: Float64Array.from(leaf),
  };
}

function goLeft(t: FlatTree, node: number, v: number): boolean {
  const nan = Number.isNaN(v);
  const mt = t.missing[node];
  if (t.isCat[node] === 0) {
    const vv = nan && mt !== 2 ? 0 : v;
    const isMissing = (mt === 2 && nan) || (mt === 1 && Math.abs(vv) <= ZERO_EPS);
    return isMissing ? t.defaultLeft[node] === 1 : vv <= t.threshold[node];
  }
  let c = v;
  if (nan) {
    if (mt === 2) return false;
    c = 0;
  }
  if (c < 0) return false;
  return (t.catSets[node] as Set<number>).has(Math.trunc(c));
}

export class Ensemble {
  readonly trees: FlatTree[];
  readonly featureNames: string[];
  readonly objective: string;

  constructor(dump: Dump) {
    this.trees = dump.tree_info.map((t) => flatten(t.tree_structure));
    this.featureNames = dump.feature_names;
    this.objective = dump.objective;
  }

  /** Raw score: sum of leaf values over all trees. */
  predictRaw(x: ArrayLike<number>): number {
    let s = 0;
    for (const t of this.trees) {
      if (t.left[0] === -1 && t.right[0] === -1 && t.leaf.length === 1) { s += t.leaf[0]; continue; }
      let node = 0;
      for (;;) {
        const child = goLeft(t, node, x[t.feature[node]]) ? t.left[node] : t.right[node];
        if (child < 0) { s += t.leaf[-child - 1]; break; }
        node = child;
      }
    }
    return s;
  }

  /** Saabas attributions: per-feature contributions to the raw score and the bias (sum of root values). */
  saabas(x: ArrayLike<number>): { contrib: Float64Array; bias: number } {
    const contrib = new Float64Array(this.featureNames.length);
    let bias = 0;
    for (const t of this.trees) {
      bias += t.value[0];
      if (t.left[0] === -1 && t.right[0] === -1 && t.leaf.length === 1) continue;
      let node = 0;
      for (;;) {
        const f = t.feature[node];
        const child = goLeft(t, node, x[f]) ? t.left[node] : t.right[node];
        const cv = child < 0 ? t.leaf[-child - 1] : t.value[child];
        contrib[f] += cv - t.value[node];
        if (child < 0) break;
        node = child;
      }
    }
    return { contrib, bias };
  }
}

export const sigmoid = (z: number): number => 1 / (1 + Math.exp(-z));
