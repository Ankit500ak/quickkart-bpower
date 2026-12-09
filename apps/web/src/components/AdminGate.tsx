"use client";

/**
 * Shared shell for the /admin pages: anonymous visitors are bounced to
 * /login by useRequireRole (D-4), non-admin accounts get an explicit
 * notice (the API enforces the real 403s regardless), and admins get
 * the page plus the admin sub-navigation.
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useRequireRole } from "@/lib/auth";

const TABS = [
  { href: "/admin", label: "Overview" },
  { href: "/admin/vendors", label: "Vendor approvals" },
  { href: "/admin/orders", label: "Orders" },
  { href: "/admin/deliveries", label: "Deliveries" },
  { href: "/admin/products", label: "Products" },
  { href: "/admin/categories", label: "Categories" },
  { href: "/admin/settlements", label: "Settlements" },
  { href: "/admin/audit-log", label: "Audit log" },
];

export default function AdminGate({ children }: { children: ReactNode }) {
  const { user, loading } = useRequireRole();
  const pathname = usePathname();

  if (loading) {
    return (
      <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">Loading…</main>
    );
  }
  if (!user) {
    return (
      <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <p className="text-neutral-500">Redirecting to login…</p>
      </main>
    );
  }
  if (user.role !== "admin") {
    return (
      <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-bold tracking-tight">Admin only</h1>
        <p className="mt-3 text-neutral-600 dark:text-neutral-400">
          This area needs an admin account (demo:{" "}
          <code>admin@demo.in</code> / <code>demo1234</code>). The API
          rejects non-admin calls with 403 as well.
        </p>
      </main>
    );
  }
  return (
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight">
            Admin panel
          </h1>
          <p className="mt-1 text-sm text-neutral-500">
            Vendor approvals, commission settlements and platform health.
          </p>
        </div>
        <nav className="no-scrollbar flex w-full min-w-0 gap-1 overflow-x-auto sm:w-auto">
          {TABS.map((t) => (
            <Link
              key={t.href}
              href={t.href}
              className={`shrink-0 rounded-lg px-3 py-1.5 text-sm font-semibold whitespace-nowrap ${
                pathname === t.href
                  ? "bg-cart text-white shadow-sm"
                  : "bg-neutral-100 text-neutral-600 hover:bg-neutral-200 dark:bg-neutral-800 dark:text-neutral-300"
              }`}
            >
              {t.label}
            </Link>
          ))}
        </nav>
      </div>
      <div className="mt-6">{children}</div>
    </main>
  );
}
