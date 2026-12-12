"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, useSyncExternalStore } from "react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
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
    <button type="button" onClick={() => apply(NEXT[theme])} className="link self-start text-[13px] text-muted-foreground hover:text-foreground" aria-label={`Theme: ${theme}. Switch theme`}>
      theme: {theme === "system" ? "auto" : theme}
    </button>
  );
}

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname();
  const here = (href: string) => (href === "/" ? path === "/" : path.startsWith(href.replace(/\/$/, "")));
  return (
    <nav aria-label="Primary" className="flex flex-col">
      {NAV.map((n) => (
        <Link
          key={n.href}
          href={n.href}
          onClick={onNavigate}
          aria-current={here(n.href) ? "page" : undefined}
          className={cn("group flex items-center gap-2 py-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground", here(n.href) && "font-semibold text-foreground")}
        >
          <span aria-hidden className={cn("w-2 text-brand transition-transform group-hover:translate-x-0.5", !here(n.href) && "opacity-0 group-hover:opacity-100")}>&gt;</span>
          {n.label}
        </Link>
      ))}
    </nav>
  );
}

const REPO = "https://github.com/Ani1804/Credit-Portfolio-Risk-Pricing-Engine";

function Credit() {
  return (
    <p className="text-[13px] leading-relaxed text-muted-foreground">
      built by Anirudh Sriram
      <br />
      <a href={REPO} target="_blank" rel="noopener noreferrer" className="link text-foreground">source on github &#8599;</a>
    </p>
  );
}

function Brand() {
  return (
    <div className="pb-8">
      <div className="text-[0.9375rem] font-semibold leading-snug tracking-[-0.02em]">Credit Portfolio Risk &amp; Pricing Engine</div>
      <div className="mt-1.5 text-[13px] leading-snug text-muted-foreground">PD, LGD and EAD models on Lending Club loans</div>
    </div>
  );
}

export function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 hidden w-60 flex-col border-r border-border px-6 py-8 md:flex">
      <Brand />
      <NavList />
      <div className="mt-6 flex flex-col gap-4"><ThemeToggle /><Credit /></div>
    </aside>
  );
}

export function MobileBar() {
  const [open, setOpen] = useState(false);
  return (
    <header className="sticky top-0 z-30 flex h-12 items-center justify-between border-b border-border bg-background px-4 md:hidden">
      <span className="text-sm font-semibold tracking-[-0.02em]">Credit Risk &amp; Pricing Engine</span>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetTrigger asChild><Button variant="outline" size="sm" aria-label="Open navigation">Menu</Button></SheetTrigger>
        <SheetContent side="left" className="w-72 max-w-[85vw] p-6">
          <SheetTitle className="sr-only">Navigation</SheetTitle>
          <SheetDescription className="sr-only">Pages of the credit risk engine</SheetDescription>
          <div className="flex h-full flex-col">
            <Brand />
            <NavList onNavigate={() => setOpen(false)} />
            <div className="mt-6 flex flex-col gap-4"><ThemeToggle /><Credit /></div>
          </div>
        </SheetContent>
      </Sheet>
    </header>
  );
}
