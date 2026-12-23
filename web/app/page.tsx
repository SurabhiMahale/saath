"use client";

import { ArrowRight, Briefcase, CalendarDays, EyeOff, Gem, House, LogOut, ScrollText, UserRoundX, WifiOff } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import Conversation from "@/components/Conversation";
import { useMode } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { useChats } from "@/lib/chats";

const TOPICS = [
  { name: "Violence at home", help: "Hitting, threats, control", icon: House, story: "मेरे पति मुझे मारते हैं और घर से निकालने की धमकी देते हैं।" },
  { name: "Dowry", help: "Demands, or gifts kept", icon: Gem, story: "My husband's parents keep asking my father for a car, and he hits me when we say no." },
  { name: "Stalking and assault", help: "Following, touching, photos", icon: UserRoundX, story: "A man from my gym follows me home and keeps messaging me from new numbers." },
  { name: "Harassment at work", help: "Messages, touching, threats", icon: Briefcase, story: "Mera manager gande message bhejta hai aur bolta hai job chali jayegi." },
];
const PROMISES = [
  { icon: ScrollText, name: "You see the law itself", text: "Each legal step links to the law it comes from, so you can read it yourself." },
  { icon: EyeOff, name: "We don’t keep your story", text: "Chats stay in this tab. There is no account and no database of stories." },
  { icon: LogOut, name: "Leave in one tap", text: "Quick exit deletes your chats here and opens Google." },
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
      <div className="relative pt-2 sm:pt-8 sm:text-center">
        <div aria-hidden className="pointer-events-none absolute -inset-x-8 -top-24 -z-10 h-96 bg-[radial-gradient(closest-side,var(--glow),transparent)] opacity-80" />
        <h1 className="text-[2.1rem] font-extrabold tracking-tight sm:text-5xl">Tell us what happened.</h1>
        <p className="mt-3 max-w-xl text-lg text-soft sm:mx-auto">Find out which Indian laws may protect you, what you can do next, and where to go.</p>
      </div>

      <form className="mt-8 rounded-[1.75rem] border bg-card p-3 shadow-[0_18px_50px_-24px_var(--glow)] transition-colors focus-within:border-rose" onSubmit={(e) => { e.preventDefault(); if (text.trim()) { start(text.trim(), on, offline); setText(""); setOn(""); } }}>
        <label htmlFor="story" className="sr-only">What happened?</label>
        <textarea ref={box} id="story" rows={4} maxLength={6000} autoComplete="off" value={text} onChange={(e) => setText(e.target.value)}
          placeholder="Write in English, Hindi or Hinglish. Say what happened, when, and who did it, without real names."
          className="field-sizing-content block max-h-96 min-h-32 w-full resize-none bg-transparent p-3 text-[1.0625rem] outline-none placeholder:text-soft" />
        <div className="flex flex-wrap items-center justify-between gap-3 px-1 pt-2">
          <label htmlFor="on" className="flex min-h-11 flex-wrap items-center gap-x-2 rounded-2xl bg-muted px-4 text-sm max-sm:w-full max-sm:py-2 text-soft">
            <CalendarDays aria-hidden className="size-4" />Last happened (optional)
            <input id="on" type="date" max={today} value={on} onChange={(e) => setOn(e.target.value)} className="min-h-9 bg-transparent font-semibold text-ink" />
          </label>
          <Button type="submit" className="max-sm:w-full" disabled={!text.trim()}>Get my plan<ArrowRight aria-hidden /></Button>
        </div>
      </form>
      <p className="mt-4 text-sm text-soft sm:text-center">
        {offline
          ? <><WifiOff aria-hidden className="mr-1.5 inline size-4 align-[-3px]" />Offline mode is on: ready-made plans, and nothing goes to the AI.</>
          : <><b className="text-ink">This is a demo.</b> Use an invented story. It goes to Google’s AI, and no lawyer has reviewed the answers. {status === "ai" && <button type="button" className="font-semibold text-rose underline underline-offset-4" onClick={() => setOffline(true)}>Use offline mode</button>}</>}
      </p>

      <h2 className="mt-12 text-lg font-bold">Try an example story</h2>
      <div className="mt-3 grid grid-cols-2 gap-3 md:grid-cols-4">
        {TOPICS.map(({ name, help, icon: Icon, story: s }) => (
          <button key={name} type="button" onClick={() => { setText(s); box.current?.focus(); box.current?.scrollIntoView({ block: "center" }); }}
            className="group flex flex-col items-start rounded-3xl border bg-card p-4 text-left transition-[border-color,translate] duration-200 hover:-translate-y-0.5 hover:border-rose">
            <span className="grid size-10 place-items-center rounded-2xl bg-blush text-on-blush transition-colors group-hover:bg-rose group-hover:text-on-rose"><Icon aria-hidden className="size-5" /></span>
            <b className="mt-3 block leading-snug">{name}</b><span className="mt-0.5 text-sm leading-snug text-soft">{help}</span>
          </button>
        ))}
      </div>

      <ul className="mt-10 grid gap-6 border-t pt-8 md:grid-cols-3">
        {PROMISES.map(({ icon: Icon, name, text: t }) => (
          <li key={name}><Icon aria-hidden className="size-5 text-rose" /><b className="mt-2 block">{name}</b><span className="text-sm text-soft">{t}</span></li>
        ))}
      </ul>
    </>
  );
}
