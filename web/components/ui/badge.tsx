import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";
import { cn } from "@/lib/utils";

const variants = cva("inline-flex items-center rounded border px-1.5 py-0.5 text-xs font-medium leading-none", {
  variants: {
    tone: {
      neutral: "border-border bg-sunken text-muted",
      accent: "border-transparent bg-accent-soft text-accent",
      gain: "border-transparent bg-gain-soft text-gain",
      loss: "border-transparent bg-loss-soft text-loss",
      warn: "border-transparent bg-warn-soft text-warn",
    },
  },
  defaultVariants: { tone: "neutral" },
});

export const Badge = ({ className, tone, ...p }: React.HTMLAttributes<HTMLSpanElement> & VariantProps<typeof variants>) => (
  <span className={cn(variants({ tone }), className)} {...p} />
);
