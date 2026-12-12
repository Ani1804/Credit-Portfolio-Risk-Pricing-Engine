import type { Metadata, Viewport } from "next";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import { MobileBar, Sidebar } from "@/components/nav";
import { TooltipProvider } from "@/components/ui/tooltip";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000"),
  title: { default: "Credit Risk Engine", template: "%s | Credit Risk Engine" },
  description:
    "Loan-level PD, LGD and EAD models on Lending Club data with risk-based pricing, RAROC, IFRS 9 ECL, Basel capital and macro stress tests. The loan pricer runs the trained models in the browser.",
  openGraph: { title: "Credit Risk Engine", description: "Calibrated PD, LGD and EAD models with pricing, capital and stress testing.", images: ["/og.png"], type: "website" },
  icons: { icon: "/favicon.svg" },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

const themeScript = `try{var t=localStorage.getItem("theme");if(t==="light"||t==="dark")document.documentElement.setAttribute("data-theme",t)}catch(e){}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${GeistSans.variable} ${GeistMono.variable}`} suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: themeScript }} /></head>
      <body>
        <TooltipProvider delayDuration={150}>
          <Sidebar />
          <div className="md:pl-60">
            <MobileBar />
            <main className="mx-auto w-full max-w-[1200px] px-4 pb-16 pt-6 sm:px-6 md:pt-8">{children}</main>
          </div>
        </TooltipProvider>
      </body>
    </html>
  );
}
