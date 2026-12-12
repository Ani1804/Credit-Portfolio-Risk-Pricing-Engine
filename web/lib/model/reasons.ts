export interface Reason { feature: string; contribution: number }

/** Top-k features pushing risk up, by Saabas path contribution to the raw score (positive contributions only). */
export function reasonCodes(contrib: ArrayLike<number>, names: string[], k = 4): Reason[] {
  const idx = Array.from({ length: names.length }, (_, i) => i).sort((a, b) => contrib[b] - contrib[a] || a - b);
  return idx.slice(0, k).filter((i) => contrib[i] > 0).map((i) => ({ feature: names[i], contribution: contrib[i] }));
}
