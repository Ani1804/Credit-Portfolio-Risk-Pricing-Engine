"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, useSyncExternalStore } from "react";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export const NAV = [
  { href: "/", label: "Overview" },
  { href: "/portfolio/", label: "Portfolio" },
  { href: "/pricer/", label: "Loan pricer" },
  { href: "/frontier/", label: "Approval policy" },
  { href: "/pricing/", label: "Pricing vs Lending Club" },
  { href: "/stress/", label: "Stress testing" },
  { href: "/ifrs9/", label: "IFRS 9" },
  { href: "/models/", label: "Model performance" },
  { href: "/methodology/", label: "Methodology" },
];

type Theme = "system" | "light" | "dark";
const NEXT: Record<Theme, Theme> = { system: "light", light: "dark", dark: "system" };

const subscribe = (cb: () => void) => { window.addEventListener("themechange", cb); return () => window.removeEventListener("themechange", cb); };
const snapshot = (): Theme => (document.documentElement.getAttribute("data-theme") as Theme | null) ?? "system";

function ThemeToggle() {
  const theme = useSyncExternalStore(subscribe, snapshot, () => "system" as Theme);
  const apply = (t: Theme) => {
    const root = document.documentElement;
    if (t === "system") root.removeAttribute("data-theme"); else root.setAttribute("data-theme", t);
    try { if (t === "system") localStorage.removeItem("theme"); else localStorage.setItem("theme", t); } catch { /* storage unavailable */ }
    window.dispatchEvent(new Event("themechange"));
  };
  return (
    <button
      type="button"
      onClick={() => apply(NEXT[theme])}
      className="flex h-8 w-full items-center justify-between rounded-md border border-border px-2.5 text-xs text-muted hover:bg-sunken hover:text-fg"
      aria-label={`Theme: ${theme}. Switch theme`}
    >
      <span>Theme</span>
      <span className="font-medium text-fg">{theme === "system" ? "Auto" : theme === "light" ? "Light" : "Dark"}</span>
    </button>
  );
}

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname();
  const here = (href: string) => (href === "/" ? path === "/" : path.startsWith(href.replace(/\/$/, "")));
  return (
    <nav aria-label="Primary" className="flex flex-col gap-0.5">
      {NAV.map((n) => (
        <Link
          key={n.href}
          href={n.href}
          onClick={onNavigate}
          aria-current={here(n.href) ? "page" : undefined}
          className={cn(
            "rounded-md px-2.5 py-1.5 text-sm text-muted transition-colors hover:bg-sunken hover:text-fg",
            here(n.href) && "bg-accent-soft font-medium text-accent hover:bg-accent-soft hover:text-accent",
          )}
        >
          {n.label}
        </Link>
      ))}
    </nav>
  );
}

function Brand() {
  return (
    <div className="px-2.5 pb-4 pt-1">
      <div className="text-[0.9375rem] font-semibold tracking-[-0.01em]">Credit Risk Engine</div>
      <div className="text-xs text-faint">Lending Club 36-month loans, 2007-2015</div>
    </div>
  );
}

export function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 hidden w-60 flex-col border-r border-border bg-card px-3 py-4 md:flex">
      <Brand />
      <NavList />
      <div className="mt-auto pt-4"><ThemeToggle /></div>
    </aside>
  );
}

export function MobileBar() {
  const [open, setOpen] = useState(false);
  return (
    <header className="sticky top-0 z-30 flex h-12 items-center justify-between border-b border-border bg-card px-4 md:hidden">
      <span className="text-sm font-semibold">Credit Risk Engine</span>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetTrigger asChild><Button variant="outline" size="sm" aria-label="Open navigation">Menu</Button></SheetTrigger>
        <SheetContent>
          <SheetTitle className="sr-only">Navigation</SheetTitle>
          <SheetDescription className="sr-only">Pages of the credit risk engine</SheetDescription>
          <div className="flex h-full flex-col px-3 py-4">
            <Brand />
            <NavList onNavigate={() => setOpen(false)} />
            <div className="mt-auto pt-4"><ThemeToggle /></div>
          </div>
        </SheetContent>
      </Sheet>
    </header>
  );
}
