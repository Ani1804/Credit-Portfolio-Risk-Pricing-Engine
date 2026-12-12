"use client";
import * as SliderPrimitive from "@radix-ui/react-slider";
import * as React from "react";
import { cn } from "@/lib/utils";

export const Slider = ({ className, ...p }: React.ComponentProps<typeof SliderPrimitive.Root>) => (
  <SliderPrimitive.Root className={cn("relative flex h-6 w-full touch-none select-none items-center", className)} {...p}>
    <SliderPrimitive.Track className="relative h-1 w-full grow rounded-full bg-sunken ring-1 ring-border">
      <SliderPrimitive.Range className="absolute h-full rounded-full bg-accent" />
    </SliderPrimitive.Track>
    {(p.value ?? p.defaultValue ?? [0]).map((_, i) => (
      <SliderPrimitive.Thumb key={i} className="block h-4 w-4 rounded-full border-2 border-accent bg-card" />
    ))}
  </SliderPrimitive.Root>
);
