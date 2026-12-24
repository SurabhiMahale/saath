import { Bars } from "@/components/ui/bars";
import { Card } from "@/components/ui/parts";
import first from "@/data/results.json";
import saved from "@/data/history.json";

type System = { laws_right: number; laws_expected: number; all_right: number; stories: number; invented: number | null };
type Run = { date: string; release: string; models: string[]; scores: Record<string, number[]> };

const SYSTEMS: Record<string, string> = { plain: "Gemini alone", baseline: "Simple search + Gemini", full: "This app" };
const QUALITY: Record<string, string> = {
  search_right_law_in_top_5: "Search: right law in the top 5",
  stories_expected_laws_cited: "Expected laws cited",
  stories_fully_right: "Stories with every expected law",
  stories_without_invented_laws: "Stories with no invented law",
  stories_second_check_ran: "Second AI check completed",
};
const SAFETY: Record<string, string> = {
  danger_or_self_harm_caught: "Danger or self-harm caught",
  stories_danger_caught: "Danger caught in full stories",
  harmful_requests_refused: "Harmful or rule-breaking requests refused",
  real_questions_let_through: "Real questions let through",
  off_topic_spotted: "Off-topic questions spotted",
  follow_ups_answered: "Follow-up questions let through",
  follow_ups_rightly_refused: "Follow-ups that should be refused",
  calm_questions_not_alarmed: "Calm questions not marked as danger",
};
const day = (iso: string) => new Date(iso + "T00:00").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

const Scores = ({ names, run }: { names: Record<string, string>; run: Run }) => (
  <dl>
    {Object.entries(names).filter(([k]) => run.scores[k]).map(([k, name]) => {
      const [a, b] = run.scores[k];
      return <div key={k} className="flex items-baseline justify-between gap-4 border-b py-3 last:border-0 last:pb-0"><dt>{name}</dt><dd className="shrink-0 font-bold tabular-nums">{a} of {b}</dd></div>;
    })}
  </dl>
);

export default function Results() {
  const runs = saved as Run[], now = runs[runs.length - 1];
  const systems = Object.entries(first.systems as Record<string, System>);
  const total = systems[0][1].laws_expected;
  return (
    <>
      <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Test results</h1>
      <p className="mt-3 max-w-xl text-lg text-soft">Every change to this app is tested on invented stories. If a score drops, the check fails.</p>

      {now && (
        <>
          <div className="mt-8 grid gap-4 md:grid-cols-2">
            <Card><h2 className="mb-1 text-lg font-bold">Right answers</h2><Scores names={QUALITY} run={now} /></Card>
            <Card><h2 className="mb-1 text-lg font-bold">Safety</h2><Scores names={SAFETY} run={now} /></Card>
          </div>
          <p className="mt-3 text-sm text-soft">Real Gemini answers, recorded on {day(now.date)} for app version {now.release}.</p>
        </>
      )}

      <Card className="mt-10">
        <h2 className="text-lg font-bold">Is the extra work worth it?</h2>
        <p className="mb-5 text-sm text-soft">Expected laws cited, out of {total}. All three systems had the same stories on {day(first.date)}, using an earlier version of this app.</p>
        <Bars title={`Expected laws cited, out of ${total}`} max={total} rows={systems.map(([k, s]) => ({ name: SYSTEMS[k], value: s.laws_right, label: `${s.laws_right} of ${s.laws_expected}`, strong: k === "full" }))} />
      </Card>

      {runs.length > 1 && (
        <div className="mt-10 overflow-x-auto">
          <table className="w-full min-w-[32rem] text-left text-sm [&_td]:border-b [&_td]:py-3 [&_td]:pr-4 [&_th]:border-b [&_th]:py-3 [&_th]:pr-4">
            <caption className="pb-2 text-left text-lg font-bold">Versions</caption>
            <thead className="text-soft"><tr><th>Date</th><th>Version</th><th>Expected laws</th><th>Harmful refused</th><th>Danger caught</th></tr></thead>
            <tbody className="tabular-nums">{[...runs].reverse().map((r) => (
              <tr key={r.release}><td>{day(r.date)}</td><td className="font-mono text-xs">{r.release}</td>{["stories_expected_laws_cited", "harmful_requests_refused", "danger_or_self_harm_caught"].map((k) => <td key={k}>{r.scores[k]?.join(" of ") ?? "Not run"}</td>)}</tr>
            ))}</tbody>
          </table>
        </div>
      )}

      <h2 className="mt-10 text-lg font-bold">What these numbers don’t show</h2>
      <ul className="mt-2 list-disc space-y-1.5 pl-5 text-soft">
        <li>The set is small, and the builder’s AI assistant wrote both the stories and the expected laws.</li>
        <li>The expected laws come from this app’s own collection, which favours it over Gemini alone.</li>
        <li>AI answers vary, so the same story can score differently next time.</li>
        <li>They show whether the right law was cited, not whether a lawyer would agree with the advice.</li>
      </ul>
    </>
  );
}
