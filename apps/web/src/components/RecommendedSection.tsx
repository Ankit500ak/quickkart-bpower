"use client";

import { useEffect, useState } from "react";
import ProductCard from "@/components/ProductCard";
import { api, type Recommendation } from "@/lib/api";

/**
 * "Recommended for you" — renders GET /api/v1/recommendations.
 * Logged-in users with order history get personalised picks; guests
 * get the popularity + savings ranking. Every card shows the engine's
 * reason under it, so the basis is never hidden. The section hides
 * itself entirely if the endpoint fails or returns nothing.
 */
export default function RecommendedSection({
  limit = 10,
  className = "",
}: {
  limit?: number;
  className?: string;
}) {
  const [items, setItems] = useState<Recommendation[] | null>(null);
  const [personalized, setPersonalized] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .recommendations(limit)
      .then((r) => {
        if (!cancelled) {
          setItems(r.results);
          setPersonalized(r.personalized);
        }
      })
      .catch(() => {
        if (!cancelled) setItems([]);
      });
    return () => {
      cancelled = true;
    };
  }, [limit]);

  if (items === null) {
    return (
      <section className={className} aria-label="Recommended for you">
        <h2 className="section-title">Recommended for you</h2>
        <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {[0, 1, 2, 3, 4].map((i) => (
            <div
              key={i}
              className="h-64 animate-pulse rounded-2xl bg-neutral-200/70 dark:bg-neutral-800"
            />
          ))}
        </div>
      </section>
    );
  }
  if (items.length === 0) return null;

  return (
    <section className={className} aria-label="Recommended for you">
      <h2 className="section-title">Recommended for you</h2>
      <p className="section-sub">
        {personalized
          ? "Picked from your order history, what goes well together, and today's best savings — the reason is on every card."
          : "What shoppers order most, and where the biggest savings are — the reason is on every card."}
      </p>
      <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
        {items.map((p) => (
          <ProductCard key={p.id} product={p} reason={p.reason} />
        ))}
      </div>
    </section>
  );
}
