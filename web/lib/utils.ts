import type { KeyboardEvent } from "react";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs));

/** Enter sends and Shift+Enter adds a line. On touch screens Enter adds a line, because their keyboards have no Shift+Enter. */
export const sends = (e: KeyboardEvent) =>
  e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && !matchMedia("(pointer: coarse)").matches;
