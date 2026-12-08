/**
 * Image placeholder for a product: a soft-coloured block carrying the
 * product's initial. No external images exist for the demo catalog, so
 * this keeps cards/detail pages looking finished without hotlinking.
 * The colour is a deterministic hash of the product name.
 */
const PALETTES = [
  "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
  "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  "bg-sky-100 text-sky-700 dark:bg-sky-950 dark:text-sky-300",
  "bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  "bg-violet-100 text-violet-700 dark:bg-violet-950 dark:text-violet-300",
  "bg-teal-100 text-teal-700 dark:bg-teal-950 dark:text-teal-300",
];

export default function ProductTile({
  name,
  quantityLabel,
  size = "md",
}: {
  name: string;
  quantityLabel?: string | null;
  size?: "sm" | "md" | "lg" | "card";
}) {
  let hash = 0;
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) >>> 0;
  const palette = PALETTES[hash % PALETTES.length];
  const dims =
    size === "lg"
      ? "h-56 text-7xl"
      : size === "sm"
        ? "h-14 w-14 shrink-0 rounded-lg text-xl"
        : size === "card"
          ? "h-32 text-4xl"
          : "h-36 text-5xl";
  return (
    <div
      aria-hidden
      className={`flex flex-col items-center justify-center gap-1 rounded-xl font-bold ${palette} ${dims}`}
    >
      <span>{name.trim().charAt(0).toUpperCase() || "?"}</span>
      {size !== "sm" && quantityLabel && (
        <span className="text-xs font-medium opacity-70">{quantityLabel}</span>
      )}
    </div>
  );
}
