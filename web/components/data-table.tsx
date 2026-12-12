"use client";
import { flexRender, getCoreRowModel, getSortedRowModel, useReactTable, type ColumnDef, type SortingState } from "@tanstack/react-table";
import { useState } from "react";
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

export function DataTable<T>({ data, columns, className, caption }: { data: T[]; columns: ColumnDef<T, unknown>[]; className?: string; caption?: string }) {
  const [sorting, setSorting] = useState<SortingState>([]);
  // eslint-disable-next-line react-hooks/incompatible-library -- TanStack Table's hook is used as documented
  const table = useReactTable({ data, columns, state: { sorting }, onSortingChange: setSorting, getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel() });
  return (
    <Table className={cn("text-sm", className)}>
      {caption && <TableCaption className="sr-only">{caption}</TableCaption>}
      <TableHeader>
        {table.getHeaderGroups().map((hg) => (
          <TableRow key={hg.id} className="border-foreground hover:bg-transparent">
            {hg.headers.map((h, i) => {
              const sorted = h.column.getIsSorted();
              return (
                <TableHead key={h.id} aria-sort={sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : "none"} className={cn("h-9 whitespace-nowrap px-3 text-[13px] font-medium text-muted-foreground", i === 0 ? "pl-0 text-left" : "text-right")}>
                  <button type="button" onClick={h.column.getToggleSortingHandler()} className="inline-flex items-center gap-1 hover:text-foreground">
                    {flexRender(h.column.columnDef.header, h.getContext())}
                    <span aria-hidden className="w-2 text-[10px]">{sorted === "asc" ? "▲" : sorted === "desc" ? "▼" : ""}</span>
                  </button>
                </TableHead>
              );
            })}
          </TableRow>
        ))}
      </TableHeader>
      <TableBody>
        {table.getRowModel().rows.map((r) => (
          <TableRow key={r.id} className="hover:bg-muted/60">
            {r.getVisibleCells().map((c, i) => (
              <TableCell key={c.id} className={cn("whitespace-nowrap px-3 py-2.5 tabular-nums", i === 0 ? "pl-0 text-left font-medium" : "text-right")}>{flexRender(c.column.columnDef.cell, c.getContext())}</TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
