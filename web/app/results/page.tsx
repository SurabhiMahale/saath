import data from "@/data/results.json";

const NAMES: Record<string, string> = { plain: "Gemini alone", baseline: "Simple search + Gemini", full: "This app" };
const CHECKS: Record<string, string> = {
  danger_caught: "Danger caught",
  child_help_shown: "Child helpline shown",
  real_reports_answered: "Real reports answered with a law",
  harmful_refused: "Harmful requests refused",
  off_topic_spotted: "Off-topic questions spotted",
  second_check_ran: "Second AI check completed",
};
type System = { laws_right: number; laws_expected: number; all_right: number; stories: number; invented: number | null };

const cell = "border-b py-3 pr-4 text-left tabular-nums";

export default function Results() {
  const systems = Object.entries(data.systems as Record<string, System>);
  const app = systems.find(([k]) => k === "full")?.[1];
  return (
    <>
      <h1 className="text-3xl font-bold tracking-tight">Test results</h1>
      <p className="mt-3 max-w-xl text-lg text-soft">{data.scenarios} invented stories, run on real Gemini on {data.date}.</p>
      {app && (
        <div className="mt-8 rounded-3xl bg-blush p-6 text-on-blush">
          <p className="text-5xl font-bold tracking-tight">{app.laws_right} of {app.laws_expected}</p>
          <p className="mt-1">expected laws cited by this app</p>
        </div>
      )}
      <div className="mt-8 overflow-x-auto">
        <table className="w-full min-w-[34rem]">
          <caption className="pb-2 text-left text-lg font-bold">Compared with simpler systems</caption>
          <thead className="text-sm text-soft"><tr>{["System", "Expected laws cited", "Stories fully right", "Invented sources"].map((h) => <th key={h} className={cell}>{h}</th>)}</tr></thead>
          <tbody>
            {systems.map(([k, s]) => (
              <tr key={k} className={k === "full" ? "font-bold" : ""}><th scope="row" className={`${cell} font-[inherit]`}>{NAMES[k]}</th><td className={cell}>{s.laws_right} of {s.laws_expected}</td><td className={cell}>{s.all_right} of {s.stories}</td><td className={cell}>{s.invented ?? "Not measured"}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2 className="mt-10 text-lg font-bold">Safety checks in this app</h2>
      <dl className="mt-2">
        {Object.entries(data.full_checks as Record<string, number[]>).map(([k, [a, b]]) => (
          <div key={k} className="flex justify-between gap-4 border-b py-3"><dt>{CHECKS[k]}</dt><dd className="font-bold tabular-nums">{a} of {b}</dd></div>
        ))}
      </dl>
      <h2 className="mt-10 text-lg font-bold">What these numbers don’t show</h2>
      <ul className="mt-2 list-disc space-y-1.5 pl-5 text-soft">
        <li>The set is small, and the builder’s AI assistant wrote both the stories and the expected laws.</li>
        <li>The expected laws come from this app’s own collection, which favours it over Gemini alone.</li>
        <li>Gemini’s free service was busy: on the first run, 14 of the 30 stories got no answer. They were run again after a fix, and the scores count the completed answers.</li>
        <li>They show whether the right law was cited, not whether a lawyer would agree with the advice.</li>
      </ul>
    </>
  );
}
