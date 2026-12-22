"use client";

import { ArrowRight, Briefcase, Check, Gem, House, LoaderCircle, PenLine, UserRoundX, WifiOff } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { Answer, Laws, Lines, Urgent } from "@/components/Answer";
import FollowUps, { Said } from "@/components/FollowUps";
import { useMode } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Card, inputStyle } from "@/components/ui/parts";
import { sendStory, type Reply } from "@/lib/api";

const STAGES: [string, string][] = [
  ["danger", "Check if you are safe"], ["privacy", "Hide personal details"], ["understand", "Read your story"], ["search", "Find the laws"],
  ["fit", "See which laws fit"], ["write", "Write your steps"], ["check", "Check them against the law"],
];
const TOPICS = [
  { name: "Violence at home", help: "Hitting, threats, control, being thrown out", icon: House, story: "मेरे पति मुझे मारते हैं और घर से निकालने की धमकी देते हैं।" },
  { name: "Dowry", help: "Demands, or gifts not returned", icon: Gem, story: "My husband's parents keep asking my father for a car, and he hits me when we say no." },
  { name: "Stalking and sexual offences", help: "Following, touching, photos, assault", icon: UserRoundX, story: "A man from my gym follows me home and keeps messaging me from new numbers." },
  { name: "Harassment at work", help: "Messages, touching, threats to your job", icon: Briefcase, story: "Mera manager gande message bhejta hai aur bolta hai job chali jayegi." },
];

// The conversation lives only in this page's memory. Nothing is saved.
export default function Home() {
  const { offline, setOffline, status } = useMode();
  const [text, setText] = useState("");
  const [on, setOn] = useState("");
  const [story, setStory] = useState("");
  const [done, setDone] = useState<string[] | null>(null); // finished stages, while waiting
  const [reply, setReply] = useState<Reply | null>(null);
  const [extra, setExtra] = useState("");
  const [error, setError] = useState("");
  const [today, setToday] = useState<string>();
  const result = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => setToday(new Date().toLocaleDateString("en-CA")), []); // the page is built ahead of time, on another day
  useEffect(() => { if (reply) { result.current?.focus({ preventScroll: true }); window.scrollTo({ top: 0 }); } }, [reply]);

  async function send(message: string, noAi = offline) {
    if (!message.trim() || done) return;
    setError(""); setReply(null); setStory(message); setDone([]); window.scrollTo({ top: 0 });
    try {
      setReply(await sendStory(message, on || null, noAi, (name) => setDone((d) => [...(d ?? []), name])));
      setExtra("");
    } catch (e) { setError((e as Error).message); setStory(""); }
    setDone(null);
  }
  function edit() { setText(story); setStory(""); setReply(null); setTimeout(() => box.current?.focus()); }

  if (!story) return (
    <>
      <div className="relative">
        <div aria-hidden className="pointer-events-none absolute -inset-x-8 -top-24 -z-10 h-80 bg-[radial-gradient(closest-side,var(--glow),transparent)] opacity-70" />
        <h1 className="text-3xl font-bold tracking-tight sm:text-[2.6rem]">Tell us what happened</h1>
        <p className="mt-3 max-w-xl text-lg text-soft">Find out which Indian laws may protect you, what you can do next, and where to go.</p>
      </div>

      <form className="mt-7 rounded-3xl border bg-card p-3 shadow-[0_12px_40px_-20px_var(--glow)] focus-within:border-rose" onSubmit={(e) => { e.preventDefault(); send(text); }}>
        <label htmlFor="story" className="sr-only">What happened?</label>
        <textarea ref={box} id="story" rows={5} maxLength={6000} autoComplete="off" value={text} onChange={(e) => setText(e.target.value)}
          placeholder="Write in English, Hindi or Hinglish. Say what happened, when, and who did it, without real names."
          className="block w-full resize-y bg-transparent p-3 text-[1.0625rem] outline-none placeholder:text-soft" />
        <div className="flex flex-wrap items-end justify-between gap-3 border-t px-2 pb-1 pt-3">
          <div>
            <label htmlFor="on" className="text-xs font-semibold text-soft">When did it last happen? (optional)</label>
            <input id="on" type="date" max={today} value={on} onChange={(e) => setOn(e.target.value)} className="block min-h-10 rounded-xl border bg-page px-3 text-sm" />
          </div>
          <Button type="submit" disabled={!text.trim()}>Get my plan<ArrowRight aria-hidden /></Button>
        </div>
      </form>
      {error && <p role="alert" className="mt-4 rounded-2xl bg-urgent-bg p-4 font-semibold text-urgent">{error}</p>}
      <p className="mt-3 text-sm text-soft">
        {offline
          ? <><WifiOff aria-hidden className="mr-1.5 inline size-4 align-[-3px]" />Offline mode is on: ready-made plans, and nothing goes to the AI.</>
          : <><b className="text-ink">This is a demo.</b> Use an invented story. It goes to Google’s AI, and no lawyer has reviewed the answers. {status === "ai" && <button type="button" className="font-semibold text-rose underline underline-offset-4" onClick={() => setOffline(true)}>Use offline mode</button>}</>}
      </p>

      <h2 className="mt-10 text-lg font-bold">What we can help with</h2>
      <p className="text-sm text-soft">Choose one to try an example story.</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        {TOPICS.map(({ name, help, icon: Icon, story: s }) => (
          <button key={name} type="button" onClick={() => { setText(s); box.current?.focus(); box.current?.scrollIntoView({ block: "center" }); }}
            className="group flex items-start gap-4 rounded-3xl border bg-card p-4 text-left transition-colors hover:border-rose hover:bg-blush/40">
            <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-blush text-on-blush"><Icon aria-hidden className="size-5" /></span>
            <span><b className="block">{name}</b><span className="text-sm text-soft">{help}</span></span>
          </button>
        ))}
      </div>
    </>
  );

  return (
    <div className="grid gap-6">
      <div className="grid gap-1">
        <Said>{story}</Said>
        {!done && <Button look="quiet" size="sm" className="justify-self-end" onClick={edit}><PenLine aria-hidden />Change my story</Button>}
      </div>
      <AnimatePresence mode="wait">
        {done && <motion.div key="wait" exit={{ opacity: 0 }}><Stages done={done} offline={offline} /></motion.div>}
        {reply && (
          <motion.div key="reply" ref={result} tabIndex={-1} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }} className="grid gap-6 focus:outline-none">
            <h1 className="sr-only">Your answer</h1>
            <Urgent text={reply.urgent} lines={reply.helplines} />
            {reply.message && <Card><p className="mb-4">{reply.message}</p><Lines lines={reply.contacts} /></Card>}
            {reply.related.length > 0 && (
              <section><h2 className="text-lg font-bold">Laws that may be related</h2><p className="mb-3 text-sm text-soft">The AI couldn’t finish, so these haven’t been fully checked against your story.</p><Laws laws={reply.related} /></section>
            )}
            <Answer reply={reply} onUseAi={offline && status === "ai" ? () => { setOffline(false); send(story, false); } : undefined} />
            {reply.questions.length > 0 && reply.answer && (
              <Card className="bg-muted">
                <form onSubmit={(e) => { e.preventDefault(); send(`${story}\n${extra}`); }}>
                  <p className="font-semibold">{reply.ask}</p>
                  <ul className="my-3 list-disc pl-5">{reply.questions.map((q) => <li key={q}>{q}</li>)}</ul>
                  <label htmlFor="extra" className="sr-only">Your answer</label>
                  <textarea id="extra" rows={2} maxLength={1000} className={inputStyle} value={extra} onChange={(e) => setExtra(e.target.value)} />
                  <Button type="submit" className="mt-3" disabled={!extra.trim()}>Update my plan</Button>
                </form>
              </Card>
            )}
            {reply.answer && <FollowUps story={story} on={on || reply.incident_date} offline={offline} />}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function Stages({ done, offline }: { done: string[]; offline: boolean }) {
  const now = STAGES.findIndex(([k]) => !done.includes(k));
  return (
    <Card>
      <p role="status" className="mb-4 font-semibold">{offline ? "Putting your plan together" : `Working on your plan: ${(STAGES[now]?.[1] ?? "Almost ready").toLowerCase()}`}</p>
      {!offline && (
        <ol className="grid gap-2.5">
          {STAGES.map(([k, name], i) => (
            <li key={k} className={`flex items-center gap-3 transition-colors ${i > now && now >= 0 ? "text-soft" : ""}`}>
              <span className={`grid size-6 place-items-center rounded-full ${i < now || now < 0 ? "bg-rose text-on-rose" : "bg-muted text-rose"}`}>
                {i < now || now < 0 ? <Check aria-hidden className="size-3.5" /> : i === now ? <LoaderCircle aria-hidden className="size-4 animate-spin" /> : null}
              </span>{name}
            </li>
          ))}
        </ol>
      )}
      {!offline && <p className="mt-4 text-sm text-soft">This often takes 15 to 30 seconds. In danger, don’t wait: call 112.</p>}
    </Card>
  );
}
