import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import GoUpButton from "@/components/GoUpButton";
import SiteHeader from "@/components/SiteHeader";
import { AuthProvider } from "@/lib/auth";
import { CartProvider } from "@/lib/cart";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "QuickKart Compare",
  description: "Quick-commerce price comparison + multi-vendor marketplace",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col font-sans antialiased">
        <AuthProvider>
          <CartProvider>
            <SiteHeader />
            <div className="flex-1">{children}</div>
            <footer className="mt-4 border-t border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
              <div className="mx-auto max-w-7xl px-4 pt-6 pb-24 sm:px-6 sm:py-6">
                <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                  <span className="flex h-7 w-7 items-center justify-center rounded-md bg-cart text-sm font-black text-white italic">
                    Q
                  </span>
                  <span className="font-extrabold tracking-tight text-neutral-800 italic dark:text-neutral-100">
                    QuickKart
                  </span>
                  <span className="text-xs text-neutral-400">
                    Price comparison + multi-vendor marketplace demo
                  </span>
                </div>
                <p className="mt-3 max-w-3xl text-xs leading-relaxed text-neutral-500">
                  Data honesty note: prices shown are labelled snapshots
                  (seed data) with a fetch time on every row — not a live
                  scrape. Payments are simulated; no real money moves. See
                  the repo README for the full note.
                </p>
                <nav className="mt-4 flex flex-wrap gap-x-5 gap-y-1 text-xs font-medium text-neutral-500">
                  <a href="/privacy" className="hover:text-cart hover:underline">
                    Privacy Policy
                  </a>
                  <a href="/terms" className="hover:text-cart hover:underline">
                    Terms of Service
                  </a>
                  <a
                    href="/refund-policy"
                    className="hover:text-cart hover:underline"
                  >
                    Refund Policy
                  </a>
                </nav>
              </div>
            </footer>
            <GoUpButton />
          </CartProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
