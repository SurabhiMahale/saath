"use client";

import { CalendarDays, ChevronDown, ChevronLeft, ChevronRight } from "lucide-react";
import { Popover as P } from "radix-ui";
import { useRef, useState } from "react";
import { DayPicker } from "react-day-picker";
import { Button } from "@/components/ui/button";

const ICONS = { left: ChevronLeft, right: ChevronRight, up: ChevronDown, down: ChevronDown };
const YEARS = 60; // how far back she can go
const ROOM = 420; // pixels the calendar needs below the chip

/** A chip that opens a calendar. `value` is YYYY-MM-DD, or "" for no date. Future days can't be picked. */
export function DateChip({ value, onChange, label, describedBy }: { value: string; onChange: (value: string) => void; label: string; describedBy?: string }) {
  const [open, setOpen] = useState(false);
  const chip = useRef<HTMLButtonElement>(null);
  const day = value ? new Date(value + "T00:00") : undefined, today = new Date();
  const pick = (d?: Date) => { onChange(d ? d.toLocaleDateString("en-CA") : ""); setOpen(false); };
  const toggle = (next: boolean) => {
    // On a phone, move the chip up first, so the calendar opens below it and never covers Quick exit.
    if (next && chip.current && innerHeight - chip.current.getBoundingClientRect().bottom < ROOM) chip.current.scrollIntoView({ block: "start" });
    setOpen(next);
  };
  return (
    <P.Root open={open} onOpenChange={toggle}>
      <P.Trigger ref={chip} type="button" aria-describedby={describedBy}
        className="flex min-h-11 items-center gap-2 rounded-full bg-muted px-4 text-sm text-soft transition-colors hover:bg-blush hover:text-on-blush data-[state=open]:bg-blush data-[state=open]:text-on-blush">
        <CalendarDays aria-hidden className="size-4 shrink-0 text-rose" />{label}
        {day && <b className="text-ink">{day.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}</b>}
      </P.Trigger>
      <P.Portal>
        <P.Content align="start" sideOffset={8} collisionPadding={{ top: 76, bottom: 12, left: 12, right: 12 }} aria-label="Choose a date"
          className="z-50 max-h-(--radix-popover-content-available-height) overflow-y-auto rounded-3xl border bg-card p-4 max-[345px]:p-2 text-ink shadow-[0_18px_50px_-16px_var(--glow)] data-[state=open]:animate-in data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95">
          <DayPicker mode="single" autoFocus selected={day} defaultMonth={day ?? today} onSelect={pick} disabled={{ after: today }}
            captionLayout="dropdown" startMonth={new Date(today.getFullYear() - YEARS, 0)} endMonth={today} reverseYears weekStartsOn={1}
            components={{ Chevron: ({ orientation = "down" }) => { const Icon = ICONS[orientation]; return <Icon aria-hidden className="size-4" />; } }}
            classNames={{
              months: "relative", month_caption: "flex h-10 items-center pr-20", dropdowns: "flex gap-1",
              dropdown_root: "relative rounded-full hover:bg-muted focus-within:outline-3 focus-within:outline-rose", dropdown: "absolute inset-0 w-full cursor-pointer bg-card text-ink opacity-0",
              caption_label: "flex h-10 items-center gap-1 px-3 text-sm font-bold", nav: "absolute right-0 top-0 z-10 flex",
              button_previous: "grid size-10 place-items-center rounded-full text-soft hover:bg-muted hover:text-ink aria-disabled:opacity-30",
              button_next: "grid size-10 place-items-center rounded-full text-soft hover:bg-muted hover:text-ink aria-disabled:opacity-30",
              month_grid: "mt-2 border-collapse", weekday: "size-10 text-xs font-semibold text-soft", day: "p-0 text-center",
              day_button: "size-10 rounded-full text-sm tabular-nums transition-colors hover:not-disabled:bg-blush hover:not-disabled:text-on-blush disabled:opacity-30",
              today: "font-extrabold text-rose", selected: "[&>button]:bg-rose [&>button]:font-bold [&>button]:text-on-rose", outside: "opacity-40",
            }} />
          <div className="mt-2 flex justify-between border-t pt-2">
            <Button look="quiet" size="sm" disabled={!value} onClick={() => pick()}>Clear</Button>
            <Button look="soft" size="sm" onClick={() => pick(today)}>Today</Button>
          </div>
        </P.Content>
      </P.Portal>
    </P.Root>
  );
}
