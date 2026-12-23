"use client";

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { sendFollowUp, sendStory, type Early, type FollowUp, type Help, type Reply } from "@/lib/api";

/** One message and what came back. A "story" gets a full plan; an "ask" is a follow-up on that plan. */
export type Turn = {
  id: number; kind: "story" | "ask"; text: string; noAi: boolean;
  done: string[]; help?: Help; early?: Early; reply?: Reply; answer?: FollowUp; error?: string;
  ticked?: number[]; // steps she has marked as done
};
export type Chat = { id: number; on: string; turns: Turn[] };
export const waiting = (t: Turn) => !t.reply && !t.answer && !t.error;
export const planOf = (turns: Turn[]) => turns.findLast((t) => t.reply?.answer)?.reply;

// Kept in this tab only (sessionStorage), never on a server or across visits: someone else may use her phone.
const KEY = "chats";
const MOST = 20;
let erased = false; // after Quick exit, a late answer must not be saved again
export function eraseChats() {
  erased = true;
  try { sessionStorage.removeItem(KEY); } catch { /* storage is blocked, so nothing was saved */ }
}
const read = (): Chat[] => {
  try {
    const saved: Chat[] = JSON.parse(sessionStorage.getItem(KEY) ?? "[]");
    return saved.map((c) => ({ ...c, turns: c.turns.map((t) => (waiting(t) ? { ...t, error: "This was interrupted. Please try again." } : t)) }));
  } catch { return []; }
};

type Store = {
  chats: Chat[]; open: Chat | undefined;
  show: (id: number | null) => void; remove: (id?: number) => void;
  start: (text: string, on: string, noAi: boolean) => void;
  add: (chat: Chat, text: string, noAi: boolean, kind?: Turn["kind"]) => void;
  redo: (chat: Chat, turn: Turn, noAi: boolean) => void;
  tick: (chat: Chat, turn: Turn, step: number) => void;
};
const Context = createContext<Store>(null!);
export const useChats = () => useContext(Context);

export function ChatProvider({ children }: { children: ReactNode }) {
  const [chats, setChats] = useState<Chat[]>([]);
  const [openId, show] = useState<number | null>(null);
  const now = useRef<Chat[]>([]); // always the newest list, for answers that arrive later
  const runs = useRef(new Map<number, number>()); // only the latest try of a message may change it

  function put(next: Chat[]) {
    now.current = next;
    setChats(next);
    if (erased) return;
    try { if (next.length) sessionStorage.setItem(KEY, JSON.stringify(next)); else sessionStorage.removeItem(KEY); } catch { /* full or blocked: the chats still work until the page closes */ }
  }
  useEffect(() => { put(read()); }, []);

  async function run(chatId: number, turnId: number, noAi: boolean) {
    const mine = (runs.current.get(turnId) ?? 0) + 1;
    runs.current.set(turnId, mine);
    const set = (change: (t: Turn) => Partial<Turn>) => {
      if (runs.current.get(turnId) !== mine) return;
      put(now.current.map((c) => (c.id !== chatId ? c : { ...c, turns: c.turns.map((t) => (t.id === turnId ? { ...t, ...change(t) } : t)) })));
    };
    set(() => ({ noAi, done: [], help: undefined, early: undefined, reply: undefined, answer: undefined, error: undefined, ticked: [] }));
    const chat = now.current.find((c) => c.id === chatId)!;
    const at = chat.turns.findIndex((t) => t.id === turnId);
    const { kind, text } = chat.turns[at], before = chat.turns.slice(0, at);
    const stories = before.filter((t) => t.kind === "story").map((t) => t.text);
    try {
      if (kind === "ask") {
        // Offline, the story alone becomes the letter. With AI, earlier questions help it follow the conversation.
        const context = (noAi ? stories : before.map((t) => t.text)).join("\n").slice(0, 7900);
        const answer = await sendFollowUp(context, text, chat.on || planOf(before)?.incident_date || null, noAi);
        set(() => ({ answer }));
      } else {
        const all = [...stories, text].join("\n");
        const reply = await sendStory(all.length > 6000 ? text : all, chat.on || null, noAi, (name) => set((t) => ({ done: [...t.done, name] })), (help) => set(() => ({ help })), ({ laws, safety }) => set(() => ({ early: { laws, safety } })));
        set(() => ({ reply, early: undefined }));
      }
    } catch (e) { set(() => ({ error: (e as Error).message })); }
  }

  const turn = (text: string, kind: Turn["kind"], noAi: boolean): Turn => ({ id: Date.now() + Math.random(), kind, text, noAi, done: [] });
  const store: Store = {
    chats, open: chats.find((c) => c.id === openId), show,
    remove: (id) => { put(id === undefined ? [] : now.current.filter((c) => c.id !== id)); if (id === undefined || id === openId) show(null); },
    start: (text, on, noAi) => {
      const t = turn(text, "story", noAi);
      put([{ id: t.id, on, turns: [t] }, ...now.current].slice(0, MOST));
      show(t.id);
      run(t.id, t.id, noAi);
    },
    add: (chat, text, noAi, kind = planOf(chat.turns) ? "ask" : "story") => {
      const t = turn(text, kind, noAi);
      put(now.current.map((c) => (c.id === chat.id ? { ...c, turns: [...c.turns, t] } : c)));
      run(chat.id, t.id, noAi);
    },
    redo: (chat, t, noAi) => { run(chat.id, t.id, noAi); },
    tick: (chat, turn, step) => put(now.current.map((c) => (c.id !== chat.id ? c : {
      ...c, turns: c.turns.map((t) => (t.id !== turn.id ? t : { ...t, ticked: t.ticked?.includes(step) ? t.ticked.filter((n) => n !== step) : [...(t.ticked ?? []), step] })),
    }))),
  };
  return <Context value={store}>{children}</Context>;
}
