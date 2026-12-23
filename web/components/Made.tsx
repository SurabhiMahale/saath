"use client";

import { Bars } from "@/components/ui/bars";
import type { Trace } from "@/lib/api";

const STEPS: Record<string, string> = {
  understand: "Read your story", search: "Found laws", fit: "Checked which fit", write: "Wrote the steps", check: "Checked the steps",
  agent: "Chose tools and wrote", tools: "Ran the tools", review: "Checked for risky advice",
};

/** How long each step took, and what the AI used. The numbers come from the trace, which never holds her words. */
export default function Made({ trace }: { trace: Trace }) {
  const totals = new Map<string, number>(); // a step can run twice, after a wider search or a rewrite
  for (const s of trace.steps) if (STEPS[s.name]) totals.set(s.name, (totals.get(s.name) ?? 0) + s.seconds);
  const rows = [...totals].map(([k, v]) => ({ name: STEPS[k], value: v, label: `${v.toFixed(1)} s`, strong: true }));
  const facts = [
    ["Total time", `${trace.seconds.toFixed(1)} s`],
    ...(trace.first_laws ? [["First laws shown after", `${trace.first_laws.toFixed(1)} s`]] : []),
    ["AI calls", trace.ai_calls],
    ["Tokens", trace.tokens.toLocaleString("en-IN")],
    ["Cost at paid prices", trace.cost === null ? "Unknown" : `$${trace.cost.toFixed(4)}`],
    ...(trace.laws_kept ? [["Laws found, then kept", `${trace.laws_found}, then ${trace.laws_kept}`]] : []),
    ["App version", trace.release],
  ];
  return (
    <div className="grid gap-5">
      <Bars title="Seconds for each step" rows={rows} max={Math.max(...rows.map((r) => r.value), 0.1)} />
      <dl className="grid grid-cols-2 gap-4 border-t pt-4 sm:grid-cols-3">
        {facts.map(([k, v]) => <div key={k}><dt className="text-xs text-soft">{k}</dt><dd className="font-semibold tabular-nums">{v}</dd></div>)}
      </dl>
      {trace.limits_removed > 0 && <p className="text-sm text-soft">The AI wrote a time limit we couldn’t prove, so code removed it.</p>}
      <p className="text-xs text-soft">Model: {trace.models.join(", ") || "none"}. The demo uses Google’s free plan.</p>
    </div>
  );
}
