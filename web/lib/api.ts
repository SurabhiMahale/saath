export type Line = { number: string; name: string; use_for: string };
export type Help = { urgent: string[]; helplines: Line[] };
export type Law = {
  id: string; name: string; title: string; text: string; official: boolean; old_law: boolean;
  url: string | null; why: string; missing: string | null;
};
export type Step = { step_number: number; title: string; description: string; authority: string; deadline: string | null; source_ids: string[]; phase: string };
/** Laws that fit, sent while the steps are still being written and checked. */
export type Early = { laws: Law[]; safety: string };
/** How an answer was made: times and counts only. */
export type Trace = {
  seconds: number; first_laws?: number | null; steps: { name: string; seconds: number }[]; ai_calls: number; tokens: number; cost: number | null; models: string[];
  laws_found: number; laws_kept: number; limits_removed: number; release: string;
};
export type Reply = {
  language: string; urgent: string[]; helplines: Line[]; safety: string; message: string; contacts: Line[]; questions: string[]; ask: string;
  hidden: string[]; double_checked: boolean; offline: boolean; incident_date: string | null; related: Law[]; trace?: Trace | null;
  answer: { summary: string; topic: string; steps: Step[]; laws: Law[] } | null;
};
export type DraftFields = {
  kind: string; what_happened: string; when: string; where: string; other_person: string; witnesses_or_proof: string;
  my_name?: string; my_contact?: string; office?: string;
};
export type FollowUp = {
  urgent: string[]; helplines: Line[]; safety: string; text: string; contacts: Line[]; tools: string[]; offline: boolean; laws: Law[]; draft: DraftFields | null; trace?: Trace | null;
};

const OFFLINE = "We can’t connect right now. In danger, call 112 or 181. For free legal help, call 15100.";

async function post(path: string, body: unknown): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error(OFFLINE);
  }
  if (r.ok) return r;
  const detail = await r.json().then((d) => d.detail, () => null);
  throw new Error(typeof detail === "string" ? detail : r.status === 422 ? "Please shorten your message and try again." : OFFLINE);
}

/** Sends the story. `onStep` runs as each step finishes on the server. */
export async function sendStory(message: string, on: string | null, offline: boolean, onStep: (name: string) => void, onHelp: (help: Help) => void, onLaws: (early: Early) => void): Promise<Reply> {
  const r = await post("/api/chat", { message, on, offline });
  const reader = r.body!.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      const rows = (rest + value).split("\n");
      rest = rows.pop()!;
      for (const row of rows.filter(Boolean)) {
        const event = JSON.parse(row);
        if (event.step) onStep(event.step);
        if (event.help) onHelp(event.help);
        if (event.laws) onLaws(event);
        if (event.reply) return event.reply;
        if (event.error) throw new Error(event.error);
      }
    }
  } catch (e) {
    throw e instanceof Error && e.message.includes("112") ? e : new Error(OFFLINE);
  }
  throw new Error(OFFLINE);
}

export const sendFollowUp = async (story: string, message: string, on: string | null, offline: boolean): Promise<FollowUp> =>
  (await post("/api/followup", { story, message, on, offline })).json();

export const makeDraft = async (fields: DraftFields): Promise<string> =>
  (await (await post("/api/draft", { fields, confirmed: true })).json()).text;
