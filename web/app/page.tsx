"use client";

import { ArrowRight, Briefcase, Gem, House, UserRoundX, WifiOff } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import Conversation from "@/components/Conversation";
import { useMode } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { useChats } from "@/lib/chats";

const TOPICS = [
  { name: "Violence at home", help: "Hitting, threats, control, being thrown out", icon: House, story: "मेरे पति मुझे मारते हैं और घर से निकालने की धमकी देते हैं।" },
  { name: "Dowry", help: "Demands, or gifts not returned", icon: Gem, story: "My husband's parents keep asking my father for a car, and he hits me when we say no." },
  { name: "Stalking and sexual offences", help: "Following, touching, photos, assault", icon: UserRoundX, story: "A man from my gym follows me home and keeps messaging me from new numbers." },
  { name: "Harassment at work", help: "Messages, touching, threats to your job", icon: Briefcase, story: "Mera manager gande message bhejta hai aur bolta hai job chali jayegi." },
];

export default function Home() {
  const { offline, setOffline, status } = useMode();
  const { open, start, remove } = useChats();
  const [text, setText] = useState("");
  const [on, setOn] = useState("");
  const [today, setToday] = useState<string>();
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => setToday(new Date().toLocaleDateString("en-CA")), []); // the page is built ahead of time, on another day

  if (open) return <Conversation key={open.id} chat={open} onEdit={() => { setText(open.turns[0].text); setOn(open.on); remove(open.id); setTimeout(() => box.current?.focus()); }} />;
  return (
    <>
      <div className="relative">
        <div aria-hidden className="pointer-events-none absolute -inset-x-8 -top-24 -z-10 h-80 bg-[radial-gradient(closest-side,var(--glow),transparent)] opacity-70" />
        <h1 className="text-3xl font-bold tracking-tight sm:text-[2.6rem]">Tell us what happened</h1>
        <p className="mt-3 max-w-xl text-lg text-soft">Find out which Indian laws may protect you, what you can do next, and where to go.</p>
      </div>

      <form className="mt-7 rounded-3xl border bg-card p-3 shadow-[0_12px_40px_-20px_var(--glow)] focus-within:border-rose" onSubmit={(e) => { e.preventDefault(); if (text.trim()) { start(text.trim(), on, offline); setText(""); setOn(""); } }}>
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
}
