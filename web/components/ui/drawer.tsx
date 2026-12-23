"use client";

import { X } from "lucide-react";
import { Dialog as D } from "radix-ui";
import { useRef, type ReactNode } from "react";

/** A panel that slides in: from the right on a computer, from the bottom on a phone.
    It isn't modal and stays below the header, so Quick exit always works with one tap. */
export function Drawer({ open, onClose, title, note, children }: { open: boolean; onClose: () => void; title: string; note?: string; children: ReactNode }) {
  const from = useRef<Element | null>(null); // the button that opened it gets the keyboard focus back
  return (
    <D.Root modal={false} open={open} onOpenChange={(o) => !o && onClose()}>
      <D.Portal>
        {open && <div aria-hidden className="fixed inset-0 top-[4.1rem] z-30 bg-black/40 animate-in fade-in-0" />}
        <D.Content aria-describedby={undefined} onOpenAutoFocus={() => { from.current = document.activeElement; }}
          onCloseAutoFocus={(e) => { e.preventDefault(); (from.current as HTMLElement | null)?.focus(); }}
          className="fixed inset-x-0 bottom-0 z-50 flex max-h-[80dvh] flex-col rounded-t-3xl border bg-card shadow-2xl outline-none duration-300 data-[state=closed]:animate-out data-[state=closed]:slide-out-to-bottom data-[state=open]:animate-in data-[state=open]:slide-in-from-bottom sm:bottom-3 sm:top-[4.8rem] sm:left-auto sm:right-3 sm:max-h-none sm:w-[27rem] sm:rounded-3xl sm:data-[state=closed]:slide-out-to-bottom-0 sm:data-[state=closed]:slide-out-to-right sm:data-[state=open]:slide-in-from-bottom-0 sm:data-[state=open]:slide-in-from-right">
          <div className="flex items-start justify-between gap-4 border-b p-5">
            <div><D.Title className="text-lg font-bold">{title}</D.Title>{note && <p className="mt-0.5 text-sm text-soft">{note}</p>}</div>
            <D.Close aria-label="Close" className="-mr-2 -mt-1 grid size-10 shrink-0 place-items-center rounded-full text-soft hover:bg-muted hover:text-ink"><X aria-hidden className="size-5" /></D.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto p-5">{children}</div>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
