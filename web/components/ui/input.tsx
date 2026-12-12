import * as React from "react";
import { cn } from "@/lib/utils";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(({ className, ...p }, ref) => (
  <input
    ref={ref}
    className={cn("h-9 w-full rounded-md border border-strong bg-card px-2.5 text-sm tabular-nums text-fg placeholder:text-faint hover:bg-sunken/50", className)}
    {...p}
  />
));
Input.displayName = "Input";
