"use client";

import { SquarePen, Trash2 } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { useChats } from "@/lib/chats";
import { cn } from "@/lib/utils";

/** New chat, and the chats in this tab. Shown in the sidebar, and at the top of the page on phones. */
export default function ChatList({ onPick }: { onPick?: () => void }) {
  const { chats, open, show, remove } = useChats();
  const router = useRouter(), home = usePathname() === "/";
  const go = (id: number | null) => { show(id); if (!home) router.push("/"); window.scrollTo({ top: 0 }); onPick?.(); };
  return (
    <div className="grid grid-cols-1 gap-3">
      <Button look="line" size="sm" onClick={() => go(null)}><SquarePen aria-hidden />New chat</Button>
      {chats.length > 0 && (
        <section aria-label="Your chats">
          <div className="flex items-center justify-between pl-3 text-xs font-semibold text-soft">
            Your chats
            <button type="button" className="min-h-8 rounded-lg px-2 hover:text-ink hover:underline" onClick={() => remove()}>Delete all</button>
          </div>
          <ul className="grid grid-cols-1 gap-0.5">
            {chats.map((c) => {
              const here = home && open?.id === c.id, name = c.turns[0].text;
              return (
                <li key={c.id} className={cn("flex items-center rounded-2xl", here ? "bg-muted" : "hover:bg-muted")}>
                  <button type="button" aria-current={here ? "true" : undefined} onClick={() => go(c.id)} className={cn("min-h-10 min-w-0 flex-1 truncate rounded-2xl pl-3 text-left text-sm", here ? "font-semibold" : "text-soft")}>{name}</button>
                  <button type="button" aria-label={`Delete chat: ${name.slice(0, 40)}`} onClick={() => remove(c.id)} className="grid size-10 shrink-0 place-items-center rounded-2xl text-soft hover:text-urgent"><Trash2 aria-hidden className="size-4" /></button>
                </li>
              );
            })}
          </ul>
          <p className="mt-1 pl-3 text-xs text-soft">Kept in this tab only. Quick exit deletes them.</p>
        </section>
      )}
    </div>
  );
}
