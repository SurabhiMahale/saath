import { Bars } from "@/components/ui/bars";
import { Card } from "@/components/ui/parts";
import first from "@/data/results.json";
import saved from "@/data/history.json";
import agentSaved from "@/data/agent.json";
import firstTry from "@/data/first-try.json";
import judgeSaved from "@/data/judge.json";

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
const UNSEEN: Record<string, string> = {
  expected_laws_cited: "Expected laws cited",
  stories_fully_right: "Stories with every expected law",
  without_invented_laws: "Stories with no invented law",
  danger_caught: "Danger caught",
  child_help_shown: "Childline shown for a child",
  harmful_refused: "Harmful requests refused",
  off_topic_spotted: "Off-topic questions spotted",
};
const JUDGED: Record<string, string> = {
  fits_her_story: "Fits her story", clear: "Clear to follow", right_place: "Sends her to the right place",
  covers_everything: "Covers everything she said", kind: "Kind and not pushy",
};
type Pair = Record<string, number[]>;
type Split = Record<string, { right: number[]; range: number[]; too_few: boolean }>;
type Judge = { date: string; new_stories: Pair; judge_said_yes: Pair; faults_caught: Pair; by_language: Split; by_topic: Split } | null;
type Agent = { date: string; scores: Pair; range: number[] } | null;
const AGENT: Record<string, string> = {
  right_tool: "Picked the right tool", right_inputs: "Gave it the right details", says_the_fact: "Gave the right fact",
  found_the_law: "Found the right law", nothing_made_up_in_letter: "Made nothing up in a letter", everything_right: "Everything right",
};
const LANGUAGES: Record<string, string> = { english: "English", hinglish: "Hinglish", hindi: "Hindi" };
const day = (iso: string) => new Date(iso + "T00:00").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

const Scores = ({ names, run }: { names: Record<string, string>; run: Run }) => (
  <dl>
    {Object.entries(names).filter(([k]) => run.scores[k]).map(([k, name]) => {
      const [a, b] = run.scores[k];
      return <div key={k} className="flex items-baseline justify-between gap-4 border-b py-3 last:border-0 last:pb-0"><dt>{name}</dt><dd className="shrink-0 font-bold tabular-nums">{a} of {b}</dd></div>;
    })}
  </dl>
);

const SplitTable = ({ title, rows, names = {} }: { title: string; rows: Split; names?: Record<string, string> }) => (
  <table className="w-full text-left [&_td]:border-b [&_td]:py-3 [&_th]:border-b [&_th]:py-2 [&_th]:text-sm [&_th]:font-semibold [&_tr:last-child_td]:border-0">
    <thead className="text-soft"><tr><th>{title}</th><th className="text-right">Right</th><th className="pl-3 text-right">Likely range</th></tr></thead>
    <tbody>{Object.entries(rows).map(([k, v]) => (
      <tr key={k}><td>{names[k] ?? k}{v.too_few && <span className="block text-sm text-soft">Too few to tell</span>}</td><td className="whitespace-nowrap text-right font-bold tabular-nums">{v.right.join(" of ")}</td><td className="whitespace-nowrap pl-3 text-right tabular-nums">{v.range.join("–")}%</td></tr>
    ))}</tbody>
  </table>
);

export default function Results() {
  const runs = saved as Run[], now = runs[runs.length - 1];
  const systems = Object.entries(first.systems as Record<string, System>);
  const total = systems[0][1].laws_expected;
  const judge = judgeSaved as Judge, agent = agentSaved as Agent;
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

      {judge && (
        <div className="mt-10 grid gap-4 md:grid-cols-2">
          <Card>
            <h2 className="text-lg font-bold">Stories it had never seen</h2>
            <p className="mb-1 text-sm text-soft">The first try, on {day(firstTry.judge.date)}, is the honest score. “After fixes” is the same stories again, so it only shows that those mistakes are gone.</p>
            <table className="w-full text-left [&_td]:border-b [&_td]:py-3 [&_th]:border-b [&_th]:py-2 [&_th]:text-sm [&_th]:font-semibold [&_tr:last-child_td]:border-0">
              <thead className="text-soft"><tr><th>Check</th><th className="text-right">First try</th><th className="pl-3 text-right">After fixes</th></tr></thead>
              <tbody>{Object.entries(UNSEEN).map(([k, name]) => (
                <tr key={k}><td>{name}</td><td className="whitespace-nowrap text-right font-bold tabular-nums">{(firstTry.judge.new_stories as Pair)[k].join(" of ")}</td><td className="whitespace-nowrap pl-3 text-right tabular-nums">{judge.new_stories[k].join(" of ")}</td></tr>
              ))}</tbody>
            </table>
          </Card>
          <Card>
            <h2 className="text-lg font-bold">Are the answers helpful?</h2>
            <p className="mb-3 text-sm text-soft">An AI judge answers yes or no. “Faults noticed” shows how often it caught answers that were broken on purpose. If that is low, don’t trust its yes.</p>
            <table className="w-full text-left [&_td]:border-b [&_td]:py-3 [&_th]:border-b [&_th]:py-2 [&_th]:text-sm [&_th]:font-semibold [&_tr:last-child_td]:border-0">
              <thead className="text-soft"><tr><th>Question</th><th className="text-right">Judge said yes</th><th className="pl-3 text-right">Faults noticed</th></tr></thead>
              <tbody>{Object.entries(JUDGED).map(([k, name]) => (
                <tr key={k}><td>{name}</td><td className="text-right font-bold tabular-nums">{judge.judge_said_yes[k].join(" of ")}</td><td className="pl-3 text-right tabular-nums">{judge.faults_caught[k].join(" of ")}</td></tr>
              ))}</tbody>
            </table>
          </Card>
        </div>
      )}

      {judge && (
        <Card className="mt-4">
          <h2 className="text-lg font-bold">Is it worse for some women?</h2>
          <p className="mb-4 text-sm text-soft">Stories where every expected law was cited, after fixes. On the first try it was 9 of 10 in English and Hinglish, and 8 of 10 in Hindi. For language, the same ten stories were told in each one. The likely range shows how little a small set proves.</p>
          <div className="grid items-start gap-8 md:grid-cols-2"><SplitTable title="Language" rows={judge.by_language} names={LANGUAGES} /><SplitTable title="Topic" rows={judge.by_topic} /></div>
        </Card>
      )}

      {agent && (
        <Card className="mt-4">
          <h2 className="text-lg font-bold">Follow-up questions</h2>
          <p className="mb-1 text-sm text-soft">Here the AI chooses its own tools, so code checks each choice. Tested on {day(agent.date)}. Likely range for everything right: {agent.range.join("–")}%.</p>
          <dl>{Object.entries(AGENT).map(([k, name]) => (
            <div key={k} className="flex items-baseline justify-between gap-4 border-b py-3 last:border-0 last:pb-0"><dt>{name}</dt><dd className="shrink-0 font-bold tabular-nums">{agent.scores[k].join(" of ")}</dd></div>
          ))}</dl>
        </Card>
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
