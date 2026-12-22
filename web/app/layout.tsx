import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import Shell from "@/components/Shell";
import "./globals.css";

// A neutral title, so the browser tab gives nothing away.
export const metadata: Metadata = { title: "Information", description: "Legal information", robots: { index: false } };
export const viewport: Viewport = {
  width: "device-width", initialScale: 1,
  themeColor: [{ media: "(prefers-color-scheme: light)", color: "#f8f4f5" }, { media: "(prefers-color-scheme: dark)", color: "#1a1719" }],
};

// Runs before the page is drawn, so the wrong theme never flashes.
const theme = `try{var t=localStorage.getItem("theme")}catch(e){}if(t?t==="dark":matchMedia("(prefers-color-scheme: dark)").matches)document.documentElement.classList.add("dark")`;

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: theme }} /></head>
      <body><Shell>{children}</Shell></body>
    </html>
  );
}
