import type { Metadata } from "next";

export const metadata: Metadata = { title: "Approval policy" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
