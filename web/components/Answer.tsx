"use client";

import { CalendarClock, Check, Download, ExternalLink, HeartHandshake, Info, ListChecks, MapPin, Phone, ScrollText, ShieldAlert, ShieldCheck, WifiOff } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Accordion, Card, Fold, Tab, TabList, TabPanel, Tabs } from "@/components/ui/parts";
import type { Law, Line, Reply } from "@/lib/api";
import { cn } from "@/lib/utils";

export const TOPICS: Record<string, string> = {
  domestic_violence: "Violence at home", dowry: "Dowry", sexual_offences: "Sexual offences", workplace_harassment: "Harassment at work",
  procedure: "Police and legal help", general: "General",
};
const PHASES: Record<string, string> = {
  immediate_action: "Right now", police_administrative: "Report it", evidentiary_documentation: "Evidence", legal_notice: "Legal help",
  forum_filing: "Apply or file", limitation_appeal: "Time limits and appeals",
};

export function Lines({ lines, urgent = false }: { lines: Line[]; urgent?: boolean }) {
  return (
    <ul className="flex flex-wrap gap-2">
      {lines.map((l) => (
        <li key={l.number}>
          <a href={`tel:${l.number}`} className={cn("flex min-h-12 items-center gap-2.5 rounded-2xl border bg-card px-4 py-2", urgent ? "border-urgent-line hover:bg-urgent-bg" : "hover:bg-muted")}>
            <Phone aria-hidden className={cn("size-4", urgent ? "text-urgent" : "text-rose")} />
            <span><b className="block leading-tight tabular-nums">{l.number}</b><span className="block text-xs text-soft">{l.name}</span></span>
          </a>
        </li>
      ))}
    </ul>
  );
}

export function Urgent({ text, lines }: { text: string[]; lines: Line[] }) {
  if (!lines.length) return null;
  return (
    <section role="alert" className="rounded-3xl border-2 border-urgent-line bg-urgent-bg p-5 text-urgent">
      {(text.length ? text : ["For anyone under 18:"]).map((t) => <p key={t} className="mb-3 flex gap-2 font-semibold"><ShieldAlert aria-hidden className="mt-0.5 size-5 shrink-0" />{t}</p>)}
      <div className="text-ink"><Lines lines={lines} urgent /></div>
    </section>
  );
}

/** Fixed advice for risky plans, such as facing him alone. */
export const Safety = ({ text }: { text: string }) => text && (
  <section className="flex gap-3 rounded-3xl border-2 border-rose bg-card p-5">
    <HeartHandshake aria-hidden className="mt-0.5 size-5 shrink-0 text-rose" /><p><b className="block">Your safety first</b>{text}</p>
  </section>
);

export function Laws({ laws }: { laws: Law[] }) {
  return (
    <Accordion type="multiple" className="grid gap-2">
      {laws.map((l) => (
        <Fold key={l.id} value={l.id} head={
          <>
            <span className="block text-[0.95rem] font-semibold">{l.name}</span>
            <span className="block text-sm text-soft">{l.title}</span>
            {l.old_law && <Tag>Older law, for incidents before 1 July 2024</Tag>}
            {l.missing && <Tag>May apply, if: {l.missing}</Tag>}
          </>
        }>
          {l.why && <p className="mb-3">{l.why}</p>}
          <p className="mb-1 text-xs font-semibold text-soft">{l.official ? "Official text" : "Not checked against an official source"}</p>
          <p className="max-h-72 overflow-auto whitespace-pre-wrap rounded-xl bg-muted p-3" tabIndex={0}>{l.text}</p>
          {l.url && <a href={l.url} target="_blank" rel="noreferrer" className="mt-3 inline-flex items-center gap-1.5 font-semibold text-rose underline-offset-4 hover:underline">Open the source<ExternalLink aria-hidden className="size-3.5" /></a>}
        </Fold>
      ))}
    </Accordion>
  );
}
const Tag = ({ children }: { children: React.ReactNode }) => <span className="mt-2 inline-block rounded-lg bg-note-bg px-2 py-0.5 text-xs font-medium text-note">{children}</span>;
const Note = ({ children, icon: Icon = Info }: { children: React.ReactNode; icon?: typeof Info }) => (
  <p className="flex gap-2.5 rounded-2xl bg-note-bg p-4 text-sm text-note"><Icon aria-hidden className="mt-0.5 size-4 shrink-0" /><span>{children}</span></p>
);

function asText(reply: Reply): string {
  const a = reply.answer!;
  const names = Object.fromEntries(a.laws.map((l) => [l.id, l.name]));
  return [
    "MY PLAN", "", a.summary, "",
    ...a.steps.flatMap((s) => [`${s.step_number}. ${s.title}`, `   ${s.description}`, ...(s.deadline ? [`   Time limit: ${s.deadline}`] : []), ...(s.source_ids.length ? [`   Law: ${s.source_ids.map((i) => names[i]).filter(Boolean).join("; ")}`] : []), ""]),
    "LAWS", ...a.laws.map((l) => `- ${l.name}${l.url ? ` (${l.url})` : ""}`), "",
    "Free legal aid: 15100. Emergency: 112. Women Helpline: 181.", "Legal information, not legal advice.",
  ].join("\n");
}
export function saveFile(text: string, name: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Answer({ reply, onUseAi }: { reply: Reply; onUseAi?: () => void }) {
  const [tab, setTab] = useState("plan");
  const a = reply.answer;
  if (!a) return null;
  const names = Object.fromEntries(a.laws.map((l) => [l.id, l.name]));
  const limits = a.steps.filter((s) => s.deadline);
  const facts = [["Type of case", TOPICS[a.topic] ?? "General"], ["Steps you can take", a.steps.length], ["Laws and judgments", a.laws.length]];

  return (
    <div className="grid gap-5" lang={reply.language === "hindi" ? "hi" : undefined}>
      <Card>
        <p className="text-lg leading-relaxed">{a.summary}</p>
        <dl className="mt-5 grid gap-x-6 gap-y-3 border-t pt-5 sm:grid-cols-3">
          {facts.map(([k, v]) => <div key={k} className="flex items-baseline justify-between gap-2 sm:block"><dt className="text-xs text-soft">{k}</dt><dd className="font-bold">{v}</dd></div>)}
        </dl>
      </Card>
      {reply.offline ? (
        <Note icon={WifiOff}>
          {onUseAi ? "This is a ready-made plan. You chose offline mode, so nothing was sent to the AI. " : "The AI is busy, so this is a ready-made plan. Try again in a few minutes for an answer written for your story. "}
          {onUseAi && <button type="button" className="font-semibold underline" onClick={onUseAi}>Use the AI instead</button>}
        </Note>
      ) : !reply.double_checked && <Note>The second check of this answer couldn’t run. Please confirm it with free legal aid: 15100.</Note>}

      <Tabs value={tab} onValueChange={setTab}>
        <TabList aria-label="Your answer">
          <Tab value="plan"><ListChecks aria-hidden />Action plan</Tab>
          <Tab value="laws"><ScrollText aria-hidden />Laws</Tab>
          <Tab value="limits"><CalendarClock aria-hidden />Deadlines</Tab>
          <Tab value="checks"><ShieldCheck aria-hidden />Checks</Tab>
        </TabList>

        <TabPanel value="plan">
          <ol>
            {a.steps.map((s, i) => (
              <li key={s.step_number} className="relative pb-7 pl-14 last:pb-0">
                {i < a.steps.length - 1 && <span aria-hidden className="absolute bottom-0 left-[1.1875rem] top-11 w-0.5 bg-line" />}
                <span aria-hidden className="absolute left-0 top-0 grid size-10 place-items-center rounded-full bg-blush font-bold text-on-blush">{s.step_number}</span>
                <p className="text-xs font-semibold text-rose">{PHASES[s.phase]}</p>
                <h3 className="text-[1.0625rem] font-bold">{s.title}</h3>
                <p className="mt-1">{s.description}</p>
                {s.authority && !/^(you|aap|self|आप|स्वयं)/i.test(s.authority) && <p className="mt-2 flex gap-2 text-sm text-soft"><MapPin aria-hidden className="mt-1 size-3.5 shrink-0" />{s.authority}</p>}
                {s.deadline && <p className="mt-2 flex gap-2 text-sm font-medium text-urgent"><CalendarClock aria-hidden className="mt-1 size-3.5 shrink-0" />{s.deadline}</p>}
                {s.source_ids.some((x) => names[x]) && (
                  <button type="button" onClick={() => setTab("laws")} className="mt-2 flex gap-2 rounded text-left text-sm text-soft underline-offset-4 hover:text-ink hover:underline">
                    <ScrollText aria-hidden className="mt-1 size-3.5 shrink-0" />{s.source_ids.map((x) => names[x]).filter(Boolean).join("; ")}
                  </button>
                )}
              </li>
            ))}
          </ol>
        </TabPanel>
        <TabPanel value="laws"><p className="mb-3 text-sm text-soft">Open a law to see why it’s here and read its text.</p><Laws laws={a.laws} /></TabPanel>
        <TabPanel value="limits">
          {limits.length ? (
            <ul className="grid gap-2">{limits.map((s) => <li key={s.step_number} className="rounded-2xl border bg-card p-4"><b>{s.title}</b><p className="text-sm">{s.deadline}</p></li>)}</ul>
          ) : <p>We don’t have a checked time limit for these steps. That doesn’t mean there is none, so ask legal aid soon: 15100.</p>}
          <p className="mt-3 text-sm text-soft">Dates are estimates. Confirm them with a lawyer.</p>
        </TabPanel>
        <TabPanel value="checks">
          <ul className="grid gap-3">
            {(reply.offline
              ? ["No AI wrote this plan: every step is fixed text", "Each legal step is linked to a law in our collection", "Only laws in force on the incident date are listed for the offence"]
              : ["Laws that weren’t in our collection were removed", "Section and phone numbers were checked by code", "Time limits come from a fixed table, not from the AI", ...(reply.double_checked ? ["A second AI check compared the steps with the law’s text and looked for risky advice"] : [])]
            ).concat(reply.hidden.length ? [`Hidden before the AI read your story: ${reply.hidden.join(", ")}`] : []).map((x) => (
              <li key={x} className="flex gap-3"><Check aria-hidden className="mt-1 size-4 shrink-0 text-good" />{x}</li>
            ))}
          </ul>
          <p className="mt-4 text-sm text-soft">No lawyer has reviewed this answer.</p>
        </TabPanel>
      </Tabs>
      <Button look="line" className="justify-self-start" onClick={() => saveFile(asText(reply), "notes.txt")}><Download aria-hidden />Download my plan</Button>
    </div>
  );
}
