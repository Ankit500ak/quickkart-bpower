"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { CartIcon, SearchIcon } from "@/components/icons";
import { useAuth } from "@/lib/auth";
import { useCart } from "@/lib/cart";
import { inr } from "@/lib/format";

const NAV = [
  { href: "/compare", label: "Compare prices" },
  { href: "/marketplace", label: "Marketplace" },
];

export default function SiteHeader() {
  const { user, logout } = useAuth();
  const { count, total } = useCart();
  const router = useRouter();
  const pathname = usePathname();
  const [search, setSearch] = useState("");

  function submitSearch(e: FormEvent) {
    e.preventDefault();
    const q = search.trim();
    router.push(q ? `/compare?q=${encodeURIComponent(q)}` : "/compare");
  }

  const navCls = (href: string) =>
    `shrink-0 rounded-full px-3.5 py-1.5 whitespace-nowrap transition ${
      pathname === href || pathname.startsWith(href + "/")
        ? "bg-cart font-bold text-white shadow-sm"
        : "text-neutral-600 hover:bg-cart-soft hover:text-cart-deep dark:text-neutral-300 dark:hover:bg-neutral-800"
    }`;

  /* The role-aware pill nav. Rendered twice: inside the sticky header
     on sm+ (the whole header sticks), and as a standalone sticky strip
     below sm — on phones the brand band scrolls away and only this
     ~44px strip stays on screen. Pills never wrap or overflow: the
     strip scrolls horizontally instead. */
  const navStrip = (
    <>
      <nav className="no-scrollbar flex min-w-0 items-center gap-1 overflow-x-auto">
        {NAV.map((n) => (
          <Link key={n.href} href={n.href} className={navCls(n.href)}>
            {n.label}
          </Link>
        ))}
        {user?.role === "customer" && (
          <>
            <Link href="/orders" className={navCls("/orders")}>
              Orders
            </Link>
            <Link href="/favourites" className={navCls("/favourites")}>
              Favourites
            </Link>
            <Link href="/addresses" className={navCls("/addresses")}>
              Addresses
            </Link>
          </>
        )}
        {user?.role === "vendor" && (
          <>
            <Link
              href="/vendor/products"
              className={navCls("/vendor/products")}
            >
              Vendor panel
            </Link>
            <Link href="/vendor/orders" className={navCls("/vendor/orders")}>
              Vendor orders
            </Link>
            <Link href="/vendor/profile" className={navCls("/vendor/profile")}>
              Store profile
            </Link>
          </>
        )}
        {user?.role === "delivery" && (
          <Link href="/delivery" className={navCls("/delivery")}>
            Delivery dashboard
          </Link>
        )}
        {user?.role === "admin" && (
          <Link href="/admin" className={navCls("/admin")}>
            Admin
          </Link>
        )}
      </nav>
      <span className="ml-auto hidden text-xs text-neutral-400 md:block">
        Snapshot prices · simulated payments · demo build
      </span>
    </>
  );

  return (
    <>
      <header className="sticky top-0 z-40 max-sm:static">
        {/* ---- Brand band (Blinkit yellow) ---- */}
        <div className="bg-brand shadow-[0_1px_0_rgba(0,0,0,0.08)]">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2 sm:gap-x-5 sm:gap-y-3 sm:px-6 sm:py-3">
            <Link href="/" className="flex items-center gap-2 sm:gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-cart text-xl font-black text-white italic shadow-md sm:h-11 sm:w-11 sm:rounded-xl sm:text-2xl">
                Q
              </span>
              <span className="leading-none">
                <span className="block text-lg font-black tracking-tight text-ink italic sm:text-[22px]">
                  QuickKart
                </span>
                <span className="mt-1 hidden text-[11px] font-semibold text-black/55 sm:block">
                  Prices compared across Blinkit, Zepto &amp; QuickKart
                </span>
              </span>
            </Link>

            <form
              onSubmit={submitSearch}
              className="relative order-3 w-full min-w-52 flex-1 sm:order-none sm:w-auto sm:max-w-xl sm:flex-1 lg:mx-4"
              role="search"
            >
              <SearchIcon className="pointer-events-none absolute top-1/2 left-4 h-5 w-5 -translate-y-1/2 text-neutral-400" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search for milk, atta, oil…"
                className="search-bar"
                aria-label="Search products to compare"
              />
            </form>

            <div className="ml-auto flex items-center gap-3 sm:ml-0">
              {user ? (
                <span className="flex items-center gap-2.5">
                  <span className="hidden items-center gap-2 md:flex">
                    <span className="flex h-9 w-9 items-center justify-center rounded-full bg-white text-sm font-black text-cart shadow-sm">
                      {user.email.charAt(0).toUpperCase()}
                    </span>
                    <span className="leading-tight">
                      <span className="block max-w-40 truncate text-[13px] font-bold text-ink">
                        {user.email}
                      </span>
                      <span className="block text-[11px] font-medium text-black/50 capitalize">
                        {user.role}
                      </span>
                    </span>
                  </span>
                  <button
                    onClick={() => {
                      logout();
                      router.push("/");
                    }}
                    className="rounded-lg px-2 py-1.5 text-sm font-bold text-ink transition hover:bg-black/5"
                  >
                    Log out
                  </button>
                </span>
              ) : (
                <Link
                  href="/login"
                  className="px-2 py-1.5 text-[15px] font-bold text-ink transition hover:opacity-70"
                >
                  Login
                </Link>
              )}

              <Link
                href="/cart"
                className="flex items-center gap-2.5 rounded-xl bg-cart px-4 py-2.5 text-white shadow-md transition hover:bg-cart-deep"
                aria-label={`Cart, ${count} items`}
              >
                <CartIcon className="h-5 w-5" />
                {count > 0 ? (
                  <span className="leading-tight">
                    <span className="block text-[11px] font-semibold opacity-85">
                      {count} item{count === 1 ? "" : "s"}
                    </span>
                    <span className="block text-sm font-extrabold">
                      {inr(total)}
                    </span>
                  </span>
                ) : (
                  <span className="text-sm font-extrabold">My Cart</span>
                )}
              </Link>
            </div>
          </div>
        </div>

        {/* ---- Nav strip (sm+: part of the sticky header) ---- */}
        <div className="border-b border-neutral-200 bg-white max-sm:hidden dark:border-neutral-800 dark:bg-neutral-900">
          <div className="mx-auto flex max-w-7xl min-w-0 items-center gap-1 px-4 py-1.5 text-sm font-medium sm:px-6 sm:py-2">
            {navStrip}
          </div>
        </div>
      </header>

      {/* ---- Nav strip (mobile: sticks on its own) ---- */}
      <div className="sticky top-0 z-40 border-b border-neutral-200 bg-white sm:hidden dark:border-neutral-800 dark:bg-neutral-900">
        <div className="mx-auto flex min-w-0 items-center gap-1 px-4 py-1.5 text-sm font-medium">
          {navStrip}
        </div>
      </div>
    </>
  );
}
