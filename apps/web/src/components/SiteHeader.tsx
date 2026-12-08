"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";

export default function SiteHeader() {
  const { user, logout } = useAuth();
  const router = useRouter();

  return (
    <header className="border-b border-neutral-200 dark:border-neutral-800">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-5 gap-y-2 px-6 py-3">
        <Link href="/" className="text-lg font-bold text-emerald-700">
          QuickKart<span className="text-neutral-500"> Compare</span>
        </Link>
        <nav className="flex items-center gap-4 text-sm font-medium">
          <Link href="/compare" className="hover:text-emerald-700">
            Compare prices
          </Link>
          <Link href="/marketplace" className="hover:text-emerald-700">
            Marketplace
          </Link>
          {user?.role === "customer" && (
            <>
              <Link href="/cart" className="hover:text-emerald-700">
                Cart
              </Link>
              <Link href="/orders" className="hover:text-emerald-700">
                Orders
              </Link>
            </>
          )}
          {user?.role === "vendor" && (
            <Link href="/vendor/products" className="hover:text-emerald-700">
              Vendor panel
            </Link>
          )}
        </nav>
        <div className="ml-auto flex items-center gap-3 text-sm">
          {user ? (
            <>
              <span className="text-neutral-500">
                {user.email} · {user.role}
              </span>
              <button
                onClick={() => {
                  logout();
                  router.push("/");
                }}
                className="rounded-md border border-neutral-300 px-3 py-1 font-medium hover:bg-neutral-100 dark:border-neutral-700 dark:hover:bg-neutral-800"
              >
                Log out
              </button>
            </>
          ) : (
            <>
              <Link href="/login" className="font-medium hover:text-emerald-700">
                Log in
              </Link>
              <Link
                href="/register"
                className="rounded-md bg-emerald-600 px-3 py-1 font-medium text-white hover:bg-emerald-700"
              >
                Register
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
