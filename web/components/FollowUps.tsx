"use client";

import { SendHorizontal } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { Laws, Lines, Urgent } from "@/components/Answer";
import Draft from "@/components/Draft";
import { Button } from "@/components/ui/button";
import { inputStyle } from "@/components/ui/parts";
import { sendFollowUp, type FollowUp } from "@/lib/api";

const MORE = ["When is my deadline?", "What should I save as evidence?", "Where do I go first?", "Write a complaint letter for me"];
const TOOLS: Record<string, string> = {
  search_law: "searched the laws", calculate_deadline: "worked out the time limit", find_authority: "looked up where to go",
  evidence_checklist: "opened the evidence checklist", draft_document: "prepared a letter",
};

export default function FollowUps({ story, on, offline }: { story: string; on: string | null; offline: boolean }) {
  const [ask, setAsk] = useState("");
  const [waiting, setWaiting] = useState("");
  const [talk, setTalk] = useState<{ q: string; a: FollowUp }[]>([]);
  const [error, setError] = useState("");
  const last = useRef<HTMLDivElement>(null);
  useEffect(() => { if (talk.length) last.current?.scrollIntoView({ block: "start" }); }, [talk]);

  async function send(question: string) {
    if (!question.trim() || waiting) return;
    setError(""); setWaiting(question); setAsk("");
    // Offline, the story alone becomes the letter; with AI, earlier questions help it follow the conversation.
    const context = offline ? story : [story, ...talk.map((t) => t.q)].join("\n");
    try {
      const a = await sendFollowUp(context.slice(0, 7900), question, on, offline);
      setTalk((t) => [...t, { q: question, a }]);
    } catch (e) { setError((e as Error).message); setAsk(question); }
    setWaiting("");
  }

  return (
    <section aria-labelledby="more" className="border-t pt-8">
      <h2 id="more" className="text-xl font-bold">Ask a follow-up</h2>
      <div className="grid gap-6 not-empty:mt-4">
        {talk.map(({ q, a }, i) => (
          <motion.div key={i} ref={i === talk.length - 1 ? last : undefined} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="grid scroll-mt-24 gap-3">
            <Said>{q}</Said>
            <Urgent text={a.urgent} lines={a.helplines} />
            <div className="max-w-[40rem] rounded-3xl rounded-tl-lg border bg-card p-5">
              <p className="whitespace-pre-wrap">{a.text}</p>
              {a.contacts.length > 0 && <div className="mt-3"><Lines lines={a.contacts} /></div>}
              {a.tools.length > 0 && <p className="mt-3 text-xs text-soft">The assistant {[...new Set(a.tools)].map((x) => TOOLS[x] ?? x).join(", ")}{a.offline && " without AI"}.</p>}
            </div>
            {a.laws.length > 0 && <details><summary className="text-sm font-semibold text-rose">Laws it looked at</summary><div className="mt-3"><Laws laws={a.laws} /></div></details>}
            {a.draft && <Draft start={a.draft} />}
          </motion.div>
        ))}
        {waiting && <Said>{waiting}</Said>}
      </div>
      <p role="status" className="my-3 text-sm text-soft">{waiting && <span className="animate-pulse">Working on it…</span>}</p>
      {error && <p role="alert" className="mb-3 font-semibold text-urgent">{error}</p>}
      <div className="mb-3 flex flex-wrap gap-2">{MORE.map((x) => <Button key={x} look="soft" size="sm" disabled={!!waiting} onClick={() => send(x)}>{x}</Button>)}</div>
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); send(ask); }}>
        <label htmlFor="ask" className="sr-only">Your question</label>
        <input id="ask" autoComplete="off" maxLength={2000} placeholder="Type your question" className={inputStyle} value={ask} onChange={(e) => setAsk(e.target.value)} />
        <Button type="submit" size="icon" aria-label="Ask" className="shrink-0" disabled={!!waiting || !ask.trim()}><SendHorizontal aria-hidden /></Button>
      </form>
    </section>
  );
}

export const Said = ({ children }: { children: React.ReactNode }) => (
  <p className="max-w-[85%] justify-self-end whitespace-pre-wrap rounded-3xl rounded-tr-lg bg-blush px-5 py-3 text-on-blush">{children}</p>
);
