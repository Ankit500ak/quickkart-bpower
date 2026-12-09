"use client";

import { useEffect, useState } from "react";
import AdminGate from "@/components/AdminGate";
import { api, type AuditLogEntry } from "@/lib/api";
import { timeAgo } from "@/lib/format";

export default function AdminAuditLogPage() {
  const [rows, setRows] = useState<AuditLogEntry[] | null>(null);
  const [action, setAction] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .adminAuditLog(action ? { action } : undefined)
      .then(setRows)
      .catch((e: Error) => setError(e.message));
  }, [action]);

  const actions = [
    "",
    "vendor.approved",
    "vendor.rejected",
    "commission.settle",
    "product.update",
    "product.delete",
    "category.create",
    "category.update",
    "category.delete",
    "order.cancel",
    "delivery.assign",
  ];

  return (
    <AdminGate>
      <h2 className="text-xl font-extrabold tracking-tight">Audit log</h2>
      <p className="mt-1 text-sm text-neutral-500">
        Every consequential admin action — vendor approvals, commission
        settlements, catalog edits, order cancellations, delivery
        assignments — with who did it and when.
      </p>
      {error && <p className="alert-error mt-4">{error}</p>}

      <div className="mt-4 flex items-center gap-2">
        <label htmlFor="action-filter" className="text-sm text-neutral-500">
          Action
        </label>
        <select
          id="action-filter"
          value={action}
          onChange={(e) => setAction(e.target.value)}
          className="input w-56 px-2 py-1.5"
        >
          {actions.map((a) => (
            <option key={a} value={a}>
              {a === "" ? "All actions" : a}
            </option>
          ))}
        </select>
      </div>

      {rows === null ? (
        <p className="mt-4 text-neutral-500">Loading…</p>
      ) : rows.length === 0 ? (
        <p className="mt-4 text-neutral-500">No audit entries yet.</p>
      ) : (
        <div className="card mt-4 overflow-x-auto p-0">
          <table className="w-full min-w-[680px] text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 text-xs tracking-wide text-neutral-400 uppercase dark:border-neutral-800">
                <th className="sticky left-0 z-20 bg-white px-4 py-3 font-bold dark:bg-neutral-900">When</th>
                <th className="px-4 py-3 font-bold">Admin</th>
                <th className="px-4 py-3 font-bold">Action</th>
                <th className="px-4 py-3 font-bold">Entity</th>
                <th className="px-4 py-3 font-bold">Detail</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr
                  key={r.id}
                  className="border-b border-neutral-100 last:border-0 dark:border-neutral-800/60"
                >
                  <td className="sticky left-0 z-10 bg-white px-4 py-3 whitespace-nowrap text-neutral-500 dark:bg-neutral-900">
                    {timeAgo(r.created_at)}
                  </td>
                  <td className="px-4 py-3">
                    {r.admin_name}
                    <span className="block text-xs text-neutral-400">
                      {r.admin_email}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className="pill pill-blue">{r.action}</span>
                  </td>
                  <td className="px-4 py-3 text-neutral-500">
                    {r.entity_type} · {r.entity_id.slice(0, 8)}…
                  </td>
                  <td className="max-w-72 min-w-52 px-4 py-3 text-neutral-500">
                    {r.detail ? (
                      <code className="text-xs break-words">
                        {JSON.stringify(r.detail)}
                      </code>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AdminGate>
  );
}
