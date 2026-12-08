"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";

const NAV = [
  { href: "/compare", label: "Compare prices" },
  { href: "/marketplace", label: "Marketplace" },
];

export default function SiteHeader() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  const navCls = (href: string) =>
    `rounded-full px-3 py-1.5 transition ${
      pathname === href || pathname.startsWith(href + "/")
        ? "bg-emerald-600 font-semibold text-white"
        : "text-neutral-600 hover:bg-neutral-100 hover:text-emerald-700 dark:text-neutral-300 dark:hover:bg-neutral-800"
    }`;

  return (
    <header className="sticky top-0 z-40 border-b border-neutral-200 bg-white/90 shadow-sm backdrop-blur dark:border-neutral-800 dark:bg-neutral-900/90">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-6">
        <Link href="/" className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-600 text-lg font-bold text-white shadow-sm">
            Q
          </span>
          <span className="text-lg font-bold tracking-tight text-neutral-900 dark:text-neutral-50">
            QuickKart
            <span className="ml-1.5 font-medium text-emerald-600">Compare</span>
          </span>
        </Link>
        <nav className="flex items-center gap-1 text-sm font-medium">
          {NAV.map((n) => (
            <Link key={n.href} href={n.href} className={navCls(n.href)}>
              {n.label}
            </Link>
          ))}
          {user?.role === "customer" && (
            <>
              <Link href="/cart" className={navCls("/cart")}>
                Cart
              </Link>
              <Link href="/orders" className={navCls("/orders")}>
                Orders
              </Link>
            </>
          )}
          {user?.role === "vendor" && (
            <Link href="/vendor/products" className={navCls("/vendor/products")}>
              Vendor panel
            </Link>
          )}
        </nav>
        <div className="ml-auto flex items-center gap-3 text-sm">
          {user ? (
            <>
              <span className="hidden items-center gap-2 sm:flex">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-emerald-100 text-sm font-bold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                  {user.email.charAt(0).toUpperCase()}
                </span>
                <span className="leading-tight">
                  <span className="block max-w-44 truncate font-medium text-neutral-700 dark:text-neutral-200">
                    {user.email}
                  </span>
                  <span className="block text-xs capitalize text-neutral-400">
                    {user.role}
                  </span>
                </span>
              </span>
              <button
                onClick={() => {
                  logout();
                  router.push("/");
                }}
                className="btn-outline px-3 py-1.5"
              >
                Log out
              </button>
            </>
          ) : (
            <>
              <Link
                href="/login"
                className="font-medium text-neutral-600 hover:text-emerald-700 dark:text-neutral-300"
              >
                Log in
              </Link>
              <Link href="/register" className="btn-primary px-3.5 py-1.5">
                Register
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
