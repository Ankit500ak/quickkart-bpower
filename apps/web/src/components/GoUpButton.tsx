"use client";

import { useEffect, useState } from "react";
import { ArrowUpIcon } from "@/components/icons";

/**
 * Back-to-top ("go up") button: fixed bottom-right, appears only after
 * the page has scrolled ~600px, smooth-scrolls to the top on click.
 * Rendered once from the root layout so it works on every page.
 * z-40 keeps it above page content but below modal overlays (z-50).
 */
export default function GoUpButton() {
  const [visible, setVisible] = useState(
    () => typeof window !== "undefined" && window.scrollY > 600
  );

  useEffect(() => {
    const onScroll = () => setVisible(window.scrollY > 600);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <button
      type="button"
      aria-label="Back to top"
      onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      className={`fixed right-5 bottom-5 z-40 flex h-11 w-11 items-center justify-center rounded-full bg-cart text-white shadow-lg transition-all duration-200 hover:bg-cart-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cart ${
        visible
          ? "translate-y-0 opacity-100"
          : "pointer-events-none translate-y-3 opacity-0"
      }`}
    >
      <ArrowUpIcon className="h-5 w-5" />
    </button>
  );
}
