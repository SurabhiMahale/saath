import { cn } from "@/lib/utils";

export type Bar = { name: string; value: number; label: string; strong?: boolean };

/** Horizontal bars, one row each, with every value written beside its bar. `max` is the value of a full-width bar. */
export function Bars({ rows, max, title }: { rows: Bar[]; max: number; title: string }) {
  return (
    <ul aria-label={title} className="grid gap-3">
      {rows.map((r) => (
        <li key={r.name} title={`${r.name}: ${r.label}`} className="grid gap-x-4 gap-y-1 sm:grid-cols-[11rem_1fr] sm:items-center">
          <span className={cn("text-sm", r.strong ? "font-bold" : "text-soft")}>{r.name}</span>
          <span className="flex items-center gap-3">
            <span aria-hidden className="h-4 min-w-0 flex-1 border-l-2">
              <span className={cn("block h-full min-w-0.5 rounded-r-[4px]", r.strong ? "bg-rose" : "bg-soft/50")} style={{ width: `${Math.min(100, (100 * r.value) / (max || 1))}%` }} />
            </span>
            <span className={cn("w-20 shrink-0 text-sm tabular-nums", r.strong && "font-bold")}>{r.label}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}
