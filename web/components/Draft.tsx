"use client";

import { Check, Copy, Download, FileText } from "lucide-react";
import { useId, useState } from "react";
import { saveFile } from "@/components/Answer";
import { Button } from "@/components/ui/button";
import { Card, inputStyle } from "@/components/ui/parts";
import { makeDraft, type DraftFields } from "@/lib/api";

const KINDS: Record<string, string> = {
  police_complaint: "Police complaint", workplace_complaint: "Workplace complaint",
  protection_officer_letter: "Letter to the Protection Officer", legal_aid_request: "Request for free legal aid",
};
const FIELDS: [keyof DraftFields, string, number][] = [
  ["office", "Office you are writing to", 200], ["my_name", "Your name", 100], ["my_contact", "A safe way to contact you", 200],
  ["when", "When it happened", 200], ["where", "Where it happened", 200], ["other_person", "Who did it", 200],
  ["witnesses_or_proof", "Witnesses or proof", 500],
];

export default function Draft({ start }: { start: DraftFields }) {
  const [f, setF] = useState<DraftFields>(start);
  const [sure, setSure] = useState(false);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const id = useId();

  function change(key: keyof DraftFields, value: string) {
    setF({ ...f, [key]: value });
    setSure(false); // any change needs a new confirmation
    setText("");
    setCopied(false);
  }
  async function make() {
    setError("");
    try { setText(await makeDraft(f)); } catch (e) { setError((e as Error).message); }
  }

  return (
    <Card className="mt-4">
      <h3 className="flex items-center gap-2 text-lg font-bold"><FileText aria-hidden className="size-5 text-rose" />{KINDS[f.kind] ?? "Letter"}</h3>
      <p className="mt-1 text-sm text-soft">Nothing has been sent. Check every fact, then make your letter. What you type here isn’t sent to the AI.</p>
      <label htmlFor={`${id}-what`} className="mt-5 block text-sm font-semibold">What happened</label>
      <textarea id={`${id}-what`} rows={5} maxLength={3000} className={`${inputStyle} mt-1.5`} value={f.what_happened} onChange={(e) => change("what_happened", e.target.value)} />
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        {FIELDS.map(([key, label, max]) => (
          <div key={key}>
            <label htmlFor={id + key} className="text-sm font-semibold">{label}</label>
            <input id={id + key} autoComplete="off" maxLength={max} className={`${inputStyle} mt-1.5`} value={f[key] ?? ""} onChange={(e) => change(key, e.target.value)} />
          </div>
        ))}
      </div>
      <label className="my-4 flex min-h-11 cursor-pointer items-center gap-3 text-sm font-semibold">
        <input type="checkbox" className="size-5 shrink-0 accent-rose" checked={sure} onChange={(e) => setSure(e.target.checked)} />
        I have checked these facts and they are true
      </label>
      <Button disabled={!sure || !f.what_happened.trim()} onClick={make}>Make my letter</Button>
      {error && <p role="alert" className="mt-3 font-semibold text-urgent">{error}</p>}
      {text && (
        <div className="mt-5">
          <pre className="whitespace-pre-wrap rounded-2xl bg-muted p-4 font-sans text-sm">{text}</pre>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button look="soft" onClick={() => saveFile(text, "letter.txt")}><Download aria-hidden />Download</Button>
            <Button look="line" onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(true), () => setError("Copying didn’t work. Please select the text instead."))}>
              {copied ? <Check aria-hidden /> : <Copy aria-hidden />}{copied ? "Copied" : "Copy"}
            </Button>
          </div>
          <p className="mt-3 text-xs text-soft">Anyone using this device can open a downloaded file.</p>
        </div>
      )}
    </Card>
  );
}
