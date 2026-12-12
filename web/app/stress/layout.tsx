import type { Metadata } from "next";

export const metadata: Metadata = { title: "Stress testing" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
