"""Summarise saved traces. Run: python -m app.trace_report [file]"""

import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

from app.trace import ROOT, Trace


def percentile(values: list[float], share: float) -> float:
    """The smallest value that at least this share of the values don't exceed."""
    ordered = sorted(values)
    return ordered[max(math.ceil(len(ordered) * share) - 1, 0)]


def report(traces: list[Trace]) -> str:
    if not traces:
        return "No traces yet. Send the app a message first."
    out = [f"{len(traces)} answers"]
    out.append("Outcomes: " + ", ".join(f"{k} {n}" for k, n in Counter(t.outcome for t in traces).most_common()))
    out.append("Releases: " + ", ".join(f"{k} ({n})" for k, n in Counter(t.release for t in traces).most_common()))
    out.append(f"\n{'Seconds':<14}{'typical':>9}{'slow (p95)':>12}")
    for kind in ("plan", "followup"):
        if times := [t.seconds for t in traces if t.kind == kind]:
            out.append(f"{kind:<14}{percentile(times, 0.5):>9.1f}{percentile(times, 0.95):>12.1f}")
    if first := [t.first_laws for t in traces if t.first_laws is not None]:
        out.append(f"{'first laws':<14}{percentile(first, 0.5):>9.1f}{percentile(first, 0.95):>12.1f}")
    steps = defaultdict(list)
    for t in traces:
        for s in t.steps:
            steps[s.name].append(s.seconds)
    for name, times in sorted(steps.items(), key=lambda x: -percentile(x[1], 0.5)):
        out.append(f"  {name:<12}{percentile(times, 0.5):>9.1f}{percentile(times, 0.95):>12.1f}")

    calls = [c for t in traces for c in t.calls if c.kind == "chat"]
    good, failed = [c for c in calls if not c.error], [c for c in calls if c.error]
    out.append(f"\nAI calls: {len(good)} worked, {len(failed)} failed, {sum(t.unfinished_calls for t in traces)} left unfinished")
    if good:
        out.append(f"Answered by a backup model: {sum(c.backup for c in good) / len(good):.0%}")
    if failed:
        out.append("Errors: " + ", ".join(f"{k} {n}" for k, n in Counter(f"{c.model} {c.error}" for c in failed).most_common()))
    used = [t for t in traces if t.calls]
    if used:
        tokens = [float(sum(c.tokens_in + c.tokens_out for c in t.calls)) for t in used]
        out.append(f"Tokens for each answer that used AI: typical {percentile(tokens, 0.5):,.0f}, slow {percentile(tokens, 0.95):,.0f}".replace("slow", "high"))
        costs = [c for t in used if (c := t.cost()) is not None]
        if costs:
            out.append(f"Estimated cost at paid prices: ${percentile(costs, 0.5):.4f} typical, ${sum(costs):.4f} in total, not counting unfinished calls")
    plans = [t for t in traces if t.laws_found]
    if plans:
        out.append(f"Laws: {sum(t.laws_found for t in plans) / len(plans):.1f} found and {sum(t.laws_kept for t in plans) / len(plans):.1f} kept on average")
    out.append(f"Unproven time limits removed: {sum(t.limits_removed for t in traces)}. Rewrites: {sum(t.rewrites for t in traces)}")
    return "\n".join(out)


def read(path: Path) -> list[Trace]:
    return [Trace.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line] if path.exists() else []


if __name__ == "__main__":
    print(report(read(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "logs" / "traces.jsonl")))
