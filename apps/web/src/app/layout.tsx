import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import SiteHeader from "@/components/SiteHeader";
import { AuthProvider } from "@/lib/auth";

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
          <SiteHeader />
          <div className="flex-1">{children}</div>
          <footer className="border-t border-neutral-200 bg-white/60 dark:border-neutral-800 dark:bg-neutral-900/60">
            <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-4 text-xs text-neutral-500 sm:px-6">
              <span className="font-semibold text-neutral-600 dark:text-neutral-400">
                QuickKart Compare
              </span>
              <span>
                Price-comparison + multi-vendor marketplace demo. Prices are
                labelled snapshots, payments are simulated — see the repo
                README.
              </span>
            </div>
          </footer>
        </AuthProvider>
      </body>
    </html>
  );
}
