"use client";

import { Check, FileText, LoaderCircle, PenLine, RotateCcw, SendHorizontal } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Answer, Laws, Lines, Safety, Urgent } from "@/components/Answer";
import Draft from "@/components/Draft";
import Made from "@/components/Made";
import { useMode } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Card, inputStyle } from "@/components/ui/parts";
import type { Early, FollowUp } from "@/lib/api";
import { planOf, useChats, waiting, type Chat, type Turn } from "@/lib/chats";

const STAGES: [string, string][] = [
  ["danger", "Check if you are safe"], ["privacy", "Hide personal details"], ["understand", "Read your story"], ["search", "Find the laws"],
  ["fit", "See which laws fit"], ["write", "Write your steps"], ["check", "Check them against the law"],
];
const MORE = ["When is my deadline?", "What should I save as evidence?", "Where do I go first?", "Write a complaint letter for me"];
const TOOLS: Record<string, string> = {
  search_law: "searched the laws", calculate_deadline: "worked out the time limit", find_authority: "looked up where to go",
  evidence_checklist: "opened the evidence checklist", draft_document: "prepared a letter",
};

export default function Conversation({ chat, onEdit }: { chat: Chat; onEdit: () => void }) {
  const { add } = useChats();
  const { offline } = useMode();
  const [text, setText] = useState("");
  const newest = useRef<HTMLDivElement>(null);
  const last = chat.turns[chat.turns.length - 1], busy = waiting(last), plan = planOf(chat.turns);
  useEffect(() => { newest.current?.scrollIntoView({ block: "start" }); }, [chat.turns.length, busy]);

  function send(message: string) {
    if (!message.trim() || busy) return;
    add(chat, message.trim(), offline);
    setText("");
  }
  return (
    <div className="grid gap-8">
      <h1 className="sr-only">Your chat</h1>
      {chat.turns.map((t) => (
        <div key={t.id} ref={t === last ? newest : undefined} className="grid scroll-mt-20 gap-5">
          <div className="grid gap-1">
            <Said>{t.text}</Said>
            {chat.turns.length === 1 && !busy && <Button look="quiet" size="sm" className="justify-self-end" onClick={onEdit}><PenLine aria-hidden />Change my story</Button>}
          </div>
          <Shown chat={chat} turn={t} newest={t === last} />
        </div>
      ))}

      <>
        {plan && !busy && (
          <div className="-mb-4 flex flex-wrap gap-2">{MORE.map((x) => <Button key={x} look="soft" size="sm" onClick={() => send(x)}>{x}</Button>)}</div>
        )}
        <form className="sticky bottom-16 z-10 lg:bottom-4" onSubmit={(e) => { e.preventDefault(); send(text); }}>
          <label htmlFor="ask" className="sr-only">Your message</label>
          <div className="flex items-end gap-2 rounded-3xl border bg-card p-2 shadow-[0_8px_30px_-12px_var(--glow)] focus-within:border-rose">
            <textarea id="ask" rows={1} autoComplete="off" maxLength={2000} value={text} onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(text); } }}
              placeholder={plan ? "Ask a follow-up question" : "Write a message"}
              className="field-sizing-content max-h-40 min-h-11 flex-1 resize-none bg-transparent px-3 py-2.5 outline-none placeholder:text-soft" />
            <Button type="submit" size="icon" aria-label="Send" className="shrink-0" disabled={busy || !text.trim()}><SendHorizontal aria-hidden /></Button>
          </div>
        </form>
      </>
    </div>
  );
}

function Shown({ chat, turn: t, newest }: { chat: Chat; turn: Turn; newest: boolean }) {
  const { redo, add, tick } = useChats();
  const { offline, setOffline, status } = useMode();
  const [extra, setExtra] = useState("");
  const r = t.reply;
  if (t.error) return (
    <div role="alert" className="grid gap-4">
      {t.help && <Urgent text={t.help.urgent} lines={t.help.helplines} />}
      <div className="rounded-3xl bg-urgent-bg p-5 font-semibold text-urgent">{t.error}</div>
      {newest && <Button look="line" size="sm" className="justify-self-start" onClick={() => redo(chat, t, offline)}><RotateCcw aria-hidden />Try again</Button>}
    </div>
  );
  if (t.answer) return <FollowUpAnswer a={t.answer} />;
  if (!r) return t.kind === "ask"
    ? <p role="status" className="animate-pulse text-sm text-soft">Working on it…</p>
    : <>{t.help && <Urgent text={t.help.urgent} lines={t.help.helplines} />}<Stages done={t.done} offline={t.noAi} small={!!t.early} onSkip={() => redo(chat, t, true)} />{t.early && <EarlyLaws early={t.early} />}</>;
  return (
    <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }} className="grid gap-6">
      <Urgent text={r.urgent} lines={r.helplines} />
      <Safety text={r.safety} />
      {r.message && <Card><p className="whitespace-pre-wrap">{r.message}</p>{r.contacts.length > 0 && <div className="mt-4"><Lines lines={r.contacts} /></div>}</Card>}
      {r.related.length > 0 && (
        <section><h2 className="text-lg font-bold">Laws that may be related</h2><p className="mb-3 text-sm text-soft">The AI couldn’t finish, so these haven’t been fully checked against your story.</p><Laws laws={r.related} /></section>
      )}
      <Answer reply={r} ticked={t.ticked ?? []} onTick={(n) => tick(chat, t, n)} onUseAi={newest && t.noAi && status === "ai" ? () => { setOffline(false); redo(chat, t, false); } : undefined} />
      {newest && r.questions.length > 0 && r.answer && (
        <Card className="bg-muted">
          <form onSubmit={(e) => { e.preventDefault(); add(chat, extra.trim(), offline, "story"); }}>
            <p className="font-semibold">{r.ask}</p>
            <ul className="my-3 list-disc pl-5">{r.questions.map((q) => <li key={q}>{q}</li>)}</ul>
            <label htmlFor="extra" className="sr-only">Your answer</label>
            <textarea id="extra" rows={2} maxLength={1000} className={inputStyle} value={extra} onChange={(e) => setExtra(e.target.value)} />
            <Button type="submit" className="mt-3" disabled={!extra.trim()}>Update my plan</Button>
          </form>
        </Card>
      )}
    </motion.div>
  );
}

/** Shown while the steps are written. The steps wait for the final check. */
const EarlyLaws = ({ early }: { early: Early }) => (
  <motion.section initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }} className="grid gap-5">
    <Safety text={early.safety} />
    <div>
      <h2 className="text-lg font-bold">Laws that may protect you</h2>
      <p className="mb-3 text-sm text-soft">You can read these now. Your steps appear once they’re checked.</p>
      <Laws laws={early.laws} />
    </div>
  </motion.section>
);

function FollowUpAnswer({ a }: { a: FollowUp }) {
  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="grid gap-3">
      <Urgent text={a.urgent} lines={a.helplines} />
      <Safety text={a.safety} />
      <div className="max-w-[40rem] rounded-3xl rounded-tl-lg border bg-card p-5">
        <p className="whitespace-pre-wrap">{a.text}</p>
        {a.contacts.length > 0 && <div className="mt-3"><Lines lines={a.contacts} /></div>}
        {a.tools.length > 0 && <p className="mt-3 text-xs text-soft">The assistant {[...new Set(a.tools)].map((x) => TOOLS[x] ?? x).join(", ")}{a.offline && " without AI"}.</p>}
      </div>
      {a.laws.length > 0 && <details><summary className="text-sm font-semibold text-rose">Laws it looked at</summary><div className="mt-3"><Laws laws={a.laws} /></div></details>}
      {!!a.trace?.ai_calls && <details><summary className="text-sm font-semibold text-soft">How this answer was made</summary><Card className="mt-3"><Made trace={a.trace} /></Card></details>}
      {a.draft && <Draft start={a.draft} />}
    </motion.div>
  );
}

/** Small once there are laws to read, so the laws are on screen. */
function Stages({ done, offline, small, onSkip }: { done: string[]; offline: boolean; small: boolean; onSkip: () => void }) {
  const now = STAGES.findIndex(([k]) => !done.includes(k));
  return (
    <Card>
      {!offline && <div aria-hidden className="mb-4 h-2 overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-rose transition-[width] duration-700" style={{ width: `${(100 * (now < 0 ? STAGES.length : now + 0.5)) / STAGES.length}%` }} /></div>}
      <p role="status" className="mb-4 text-lg font-bold">{offline ? "Putting your plan together" : `Working on your plan: ${(STAGES[now]?.[1] ?? "Almost ready").toLowerCase()}`}</p>
      {!offline && (
        <>
          {!small && <ol className="grid gap-2.5 sm:grid-cols-2">
            {STAGES.map(([k, name], i) => (
              <li key={k} className={`flex items-center gap-3 transition-colors ${i > now && now >= 0 ? "text-soft" : ""}`}>
                <span className={`grid size-6 place-items-center rounded-full ${i < now || now < 0 ? "bg-rose text-on-rose" : "bg-muted text-rose"}`}>
                  {i < now || now < 0 ? <Check aria-hidden className="size-3.5" /> : i === now ? <LoaderCircle aria-hidden className="size-4 animate-spin" /> : null}
                </span>{name}
              </li>
            ))}
          </ol>}
          <div className={`flex flex-wrap items-center justify-between gap-3 ${small ? "" : "mt-5 border-t pt-4"}`}>
            <p className="text-sm text-soft">This often takes 10 to 25 seconds.</p>
            <Button look="soft" size="sm" onClick={onSkip}><FileText aria-hidden />Show a ready-made plan now</Button>
          </div>
        </>
      )}
    </Card>
  );
}

const Said = ({ children }: { children: ReactNode }) => (
  <p className="max-w-[85%] justify-self-end whitespace-pre-wrap rounded-3xl rounded-tr-lg bg-blush px-5 py-3 text-on-blush">{children}</p>
);
