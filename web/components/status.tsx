import { cn } from "@/lib/utils";

const TONE = { gain: "text-gain", loss: "text-loss", warn: "text-warn", neutral: "text-muted-foreground" };

/** A state word with a dot; colour only repeats what the word already says. */
export function Status({ tone = "neutral", className, children }: { tone?: keyof typeof TONE; className?: string; children: React.ReactNode }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-[13px] font-medium", TONE[tone], className)}>
      <span aria-hidden className="size-1.5 rounded-full bg-current" />
      {children}
    </span>
  );
}
