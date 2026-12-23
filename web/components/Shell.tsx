"use client";

import { BarChart3, CloudOff, History, HeartHandshake, LogOut, MessageCircleHeart, Moon, Phone, Scale, Sparkles, Sun, Wifi, WifiOff } from "lucide-react";
import { MotionConfig } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import ChatList from "@/components/ChatList";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/parts";
import { ChatProvider, eraseChats, useChats } from "@/lib/chats";
import { cn } from "@/lib/utils";

type Status = "checking" | "ai" | "no-key" | "down";
type Mode = { offline: boolean; setOffline: (on: boolean) => void; status: Status };
const ModeContext = createContext<Mode>({ offline: false, setOffline: () => {}, status: "checking" });
export const useMode = () => useContext(ModeContext);

const PAGES = [
  { href: "/", name: "Get help", icon: MessageCircleHeart, project: false },
  { href: "/support", name: "Find support", icon: HeartHandshake, project: false },
  { href: "/how-it-works", name: "How it works", icon: Sparkles, project: true },
  { href: "/results", name: "Results", icon: BarChart3, project: true },
];

export default function Shell({ children }: { children: ReactNode }) {
  const [chosen, setChosen] = useState(false);
  const [status, setStatus] = useState<Status>("checking");
  const path = usePathname();

  useEffect(() => {
    fetch("/api/health").then((r) => (r.ok ? r.json() : Promise.reject())).then((h) => setStatus(h.ai_key ? "ai" : "no-key"), () => setStatus("down"));
    // If she presses Back after leaving, reload so the old conversation isn't restored from memory.
    const shown = (e: PageTransitionEvent) => e.persisted && window.location.reload();
    window.addEventListener("pageshow", shown);
    return () => window.removeEventListener("pageshow", shown);
  }, []);

  const mode = { offline: chosen || status === "no-key", setOffline: setChosen, status };
  const links = (mobile: boolean, project?: boolean) =>
    PAGES.filter((p) => project === undefined || p.project === project).map(({ href, name, icon: Icon }) => {
      const here = path === href;
      return (
        <Link key={href} href={href} aria-current={here ? "page" : undefined}
          className={cn(
            "flex items-center font-semibold transition-colors [&_svg]:size-5",
            mobile ? "flex-1 flex-col gap-0.5 py-2 text-[0.7rem]" : "min-h-11 gap-3 rounded-2xl px-4 text-[0.95rem]",
            here ? (mobile ? "text-rose" : "bg-blush text-on-blush") : "text-soft hover:text-ink", !mobile && !here && "hover:bg-muted",
          )}>
          <Icon aria-hidden />{name}
        </Link>
      );
    });

  return (
    <ModeContext value={mode}><ChatProvider>
      <MotionConfig reducedMotion="user">
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-xl focus:bg-card focus:p-3">Skip to content</a>
        <div className="flex">
          <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col gap-6 overflow-y-auto border-r bg-card p-4 lg:flex">
            <div className="px-1 pt-1"><Brand /></div>
            <nav aria-label="Main" className="grid gap-1">{links(false, false)}</nav>
            <ChatList />
            <div className="mt-auto grid gap-4">
              <nav aria-label="About this project" className="grid gap-1 border-t pt-4"><p className="px-4 pb-1 text-xs font-semibold text-soft">About this project</p>{links(false, true)}</nav>
              <StatusCard /><p className="px-1 text-xs text-soft">Legal information, not legal advice. Demo with invented stories only.</p>
            </div>
          </aside>
          <div className="min-w-0 flex-1 overflow-x-clip pb-24 lg:pb-8">
            <header className="sticky top-0 z-20 flex items-center gap-1 border-b bg-page/90 px-3 sm:gap-2 py-2.5 backdrop-blur sm:px-8">
              <div className="lg:hidden"><Brand small /></div>
              <p className="ml-auto flex items-center gap-1 text-sm font-semibold lg:ml-0">
                <span className="hidden text-soft sm:inline">In danger?</span>
                {["112", "181"].map((n) => (
                  <a key={n} href={`tel:${n}`} aria-label={n === "112" ? "Call emergency, 112" : "Call the Women Helpline, 181"} className="inline-flex min-h-11 items-center gap-1 whitespace-nowrap rounded-full px-1.5 text-urgent sm:gap-1.5 sm:px-2.5 hover:bg-urgent-bg">
                    <Phone aria-hidden className="size-3.5" />{n}
                  </a>
                ))}
              </p>
              <div className="flex items-center gap-1 lg:ml-auto"><ThemeButton /><Leave /></div>
            </header>
            <main id="main" className="mx-auto max-w-[52rem] px-4 py-6 sm:px-8 sm:py-10">{path === "/" && <PhoneChats />}{children}</main>
            <footer className="mx-auto max-w-[52rem] px-4 text-xs text-soft sm:px-8">
              <div className="mb-6 lg:hidden"><StatusCard /></div>
              <p>Free lawyer: call <a className="underline" href="tel:15100">15100</a> (NALSA legal aid). “Quick exit” deletes your chats here and opens Google, but can’t clear your browser history. Use a private window, or a device only you can open.</p>
            </footer>
          </div>
        </div>
        <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-20 flex border-t bg-card pb-[env(safe-area-inset-bottom)] lg:hidden">{links(true)}</nav>
      </MotionConfig>
    </ChatProvider></ModeContext>
  );
}

function PhoneChats() {
  const { chats } = useChats();
  const [show, setShow] = useState(false);
  if (!chats.length) return null;
  return (
    <div className="mb-5 lg:hidden">
      <Button look="line" size="sm" aria-expanded={show} onClick={() => setShow(!show)}><History aria-hidden />Chats ({chats.length})</Button>
      {show && <div className="mt-3 rounded-3xl border bg-card p-4"><ChatList onPick={() => setShow(false)} /></div>}
    </div>
  );
}

function Brand({ small = false }: { small?: boolean }) {
  return (
    <Link href="/" className="flex items-center gap-2.5 font-bold tracking-tight">
      <span className="grid size-9 shrink-0 place-items-center rounded-2xl bg-rose text-on-rose"><Scale aria-hidden className="size-5" /></span>
      <span className={cn("leading-tight", small && "sr-only min-[27rem]:not-sr-only")}>
        <span className="block whitespace-nowrap text-lg tracking-wide">SAATH</span>
        <span className={cn("block text-xs font-medium tracking-normal text-soft", small && "hidden sm:block")}>Legal AI for women</span>
      </span>
    </Link>
  );
}

function StatusCard() {
  const { offline, setOffline, status } = useMode();
  const [Icon, title, text] =
    status === "down" ? [CloudOff, "Can’t connect", "Call the numbers above, or open Find support."] as const
    : offline ? [WifiOff, "Offline mode", status === "no-key" ? "The AI isn’t available right now. You get ready-made plans." : "Nothing goes to the AI. You get ready-made plans."] as const
    : status === "checking" ? [Wifi, "Connecting", "One moment."] as const
    : [Wifi, "AI connected", "Answers are written for your story."] as const;
  return (
    <div className="rounded-3xl border bg-page p-4 text-sm">
      <p className="flex items-center gap-2 font-semibold"><Icon aria-hidden className={cn("size-4", status === "ai" && !offline ? "text-good" : "text-rose")} />{title}</p>
      <p className="mt-1 text-xs text-soft">{text}</p>
      {status === "ai" && (
        <label className="mt-3 flex min-h-8 cursor-pointer items-center justify-between gap-3 text-xs font-semibold">Offline mode<Switch checked={offline} onCheckedChange={setOffline} /></label>
      )}
    </div>
  );
}

function ThemeButton() {
  function flip() {
    const dark = document.documentElement.classList.toggle("dark");
    try { localStorage.setItem("theme", dark ? "dark" : "light"); } catch { /* private window: the choice just isn't kept */ }
  }
  return (
    <Button look="quiet" size="icon" onClick={flip} aria-label="Switch between light and dark theme">
      <Moon aria-hidden className="dark:hidden" /><Sun aria-hidden className="hidden dark:block" />
    </Button>
  );
}

function Leave() {
  return (
    <Button size="sm" className="min-h-11 bg-ink px-3 text-page sm:px-4 hover:not-disabled:bg-ink/85" title="Deletes your chats, hides this page and opens Google" aria-label="Quick exit: deletes your chats, hides this page and opens Google" onClick={() => { document.body.style.display = "none"; eraseChats(); window.location.replace("https://www.google.com/search?q=weather"); }}>
      <LogOut aria-hidden /><span className="whitespace-nowrap">Quick exit</span>
    </Button>
  );
}
