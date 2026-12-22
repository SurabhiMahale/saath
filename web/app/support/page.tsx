import { Building2, Phone } from "lucide-react";
import data from "@/data/support.json";

export default function Support() {
  return (
    <>
      <h1 className="text-3xl font-bold tracking-tight">Find support</h1>
      <p className="mt-3 max-w-xl text-lg text-soft">Real people who can help, for free. You don’t need proof or a lawyer to call.</p>
      <h2 className="mt-8 text-lg font-bold">Call someone</h2>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2">
        {data.helplines.map((h) => (
          <li key={h.number}>
            <a href={`tel:${h.number}`} className="flex h-full items-start gap-4 rounded-3xl border bg-card p-4 transition-colors hover:border-rose hover:bg-blush/40">
              <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-blush text-on-blush"><Phone aria-hidden className="size-5" /></span>
              <span><b className="block text-xl tabular-nums">{h.number}</b><span className="block font-semibold">{h.name}</span><span className="text-sm text-soft">{h.use_for}</span></span>
            </a>
          </li>
        ))}
      </ul>
      <h2 className="mt-10 text-lg font-bold">Go to someone</h2>
      <ul className="mt-3 divide-y rounded-3xl border bg-card px-5">
        {data.authorities.map((a) => (
          <li key={a.title} className="flex gap-4 py-4"><Building2 aria-hidden className="mt-1 size-5 shrink-0 text-rose" /><span><b className="block">{a.title}</b><span className="text-soft">{a.when}</span></span></li>
        ))}
      </ul>
    </>
  );
}
