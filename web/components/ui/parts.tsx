"use client";

import { Accordion as A, Switch as S, Tabs as T } from "radix-ui";
import { ChevronDown } from "lucide-react";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export const Card = ({ className, ...rest }: ComponentProps<"section">) => (
  <section className={cn("rounded-3xl border bg-card p-5 sm:p-6", className)} {...rest} />
);

export const inputStyle =
  "w-full min-h-11 rounded-2xl border bg-page px-4 py-2.5 text-ink placeholder:text-soft focus:border-rose focus:outline-none focus:ring-3 focus:ring-blush";

export const Tabs = T.Root;
export const TabPanel = ({ className, ...rest }: ComponentProps<typeof T.Content>) => (
  <T.Content className={cn("mt-5 animate-in fade-in-0 slide-in-from-bottom-1 duration-300", className)} {...rest} />
);
export const TabList = (props: ComponentProps<typeof T.List>) => (
  <T.List className="grid grid-cols-2 gap-1 rounded-3xl bg-muted p-1 sm:grid-cols-4" {...props} />
);
export const Tab = (props: ComponentProps<typeof T.Trigger>) => (
  <T.Trigger
    className="flex min-h-11 items-center justify-center gap-2 rounded-[1.25rem] px-2 text-sm font-semibold text-soft transition-colors hover:text-ink data-[state=active]:bg-card data-[state=active]:text-ink data-[state=active]:shadow-sm data-[state=active]:[&_svg]:text-rose [&_svg]:size-4"
    {...props}
  />
);

export const Accordion = A.Root;
export const Fold = ({ value, head, children }: { value: string; head: React.ReactNode; children: React.ReactNode }) => (
  <A.Item value={value} className="rounded-2xl border bg-card">
    <A.Header>
      <A.Trigger className="group flex w-full items-start justify-between gap-3 rounded-2xl p-4 text-left hover:bg-muted/60">
        <span className="min-w-0">{head}</span>
        <ChevronDown aria-hidden className="mt-1 size-4 shrink-0 text-soft transition-transform group-data-[state=open]:rotate-180" />
      </A.Trigger>
    </A.Header>
    <A.Content className="overflow-hidden data-[state=closed]:animate-accordion-up data-[state=open]:animate-accordion-down">
      <div className="border-t p-4 text-sm">{children}</div>
    </A.Content>
  </A.Item>
);

export const Switch = (props: ComponentProps<typeof S.Root>) => (
  <S.Root className="h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent bg-soft/60 transition-colors data-[state=checked]:bg-rose" {...props}>
    <S.Thumb className="block size-5 rounded-full bg-white shadow transition-transform data-[state=checked]:translate-x-5" />
  </S.Root>
);
