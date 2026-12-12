"use client";
import { useEffect, useState } from "react";
import type { z } from "zod";
import { BASE } from "@/lib/base";
import { FILE_SCHEMAS } from "@/lib/schemas";

type File = keyof typeof FILE_SCHEMAS;
type Out<F extends File> = z.infer<(typeof FILE_SCHEMAS)[F]>;
export type DataState<T> = { status: "loading" } | { status: "error"; error: string } | { status: "ready"; data: T };

const cache = new Map<string, Promise<unknown>>();

/** Fetch and validate a JSON file from /data (cached per session). */
export function loadData<F extends File>(file: F): Promise<Out<F>> {
  let p = cache.get(file);
  if (!p) {
    p = fetch(`${BASE}/data/${file}`).then(async (r) => {
      if (!r.ok) throw new Error(`${file}: HTTP ${r.status}`);
      return FILE_SCHEMAS[file].parse(await r.json());
    });
    p.catch(() => cache.delete(file));
    cache.set(file, p);
  }
  return p as Promise<Out<F>>;
}

export function useData<F extends File>(file: F): DataState<Out<F>> {
  const [state, setState] = useState<DataState<Out<F>>>({ status: "loading" });
  useEffect(() => {
    let live = true;
    loadData(file).then(
      (data) => live && setState({ status: "ready", data }),
      (e: unknown) => live && setState({ status: "error", error: e instanceof Error ? e.message : String(e) }),
    );
    return () => { live = false; };
  }, [file]);
  return state;
}
