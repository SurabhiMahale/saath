import { ArrowDown, Bot, Code2, CornerLeftUp } from "lucide-react";
import { Card } from "@/components/ui/parts";
import { cn } from "@/lib/utils";

type Step = { name: string; text: string; ai: boolean; again?: string };
const STEPS: Step[] = [
  { name: "Danger check", ai: false, text: "Looks for danger phrases in English, Hinglish and Hindi, and shows helplines even if the AI is down." },
  { name: "Privacy", ai: false, text: "Hides phone numbers, emails, ID numbers, and many names and addresses, before the AI reads anything." },
  { name: "Understand", ai: true, text: "Finds the language, intent, date and each separate problem. Harmful requests stop here with a fixed refusal." },
  { name: "Search", ai: false, text: "Finds laws by meaning, plus exact words when a section is named. Only laws in force on the incident date can appear." },
  { name: "Fit check", ai: true, text: "Compares each law with the facts and drops those that don’t fit.", again: "Nothing fits? Search once more, wider." },
  { name: "Write", ai: true, text: "Writes the steps, using only the laws that passed." },
  { name: "Final check", ai: false, text: "Removes invented laws, wrong sections, unknown phone numbers and time limits we can’t prove. A second AI call then checks each step against the law’s text.", again: "Too little left? Rewrite once." },
];
const CHOICES: [string, string][] = [
  ["Why a fixed workflow?", "An agent can decide to skip a step. Safety checks must always run, so code sets the order. An agent handles only follow-up questions, with five tools and at most five calls."],
  ["Why not only keyword search?", "People don’t use legal words. On 36 separate test questions, keywords found the right law in the top five 56% of the time, against 97% for the chosen method."],
  ["Where are my chats kept?", "Only in this browser tab, because someone else may use your phone. Quick exit or Delete all erases them. There is no account or database of stories. For each answer we save only times, token counts and labels, never your words. Masked text is sent to Google’s Gemini, whose free service may use it, which is why this demo asks for invented stories."],
  ["How do you catch a bad change?", "Saved AI answers are replayed on every push. If a prompt or law changes, the saved answers stop counting and the tests must run on real AI again. A lower score fails the check."],
  ["Why do results appear in stages?", "Helplines come first, then the laws that fit, then the steps. The laws can be read while the steps are being written, and no step is shown before its final check, because unsafe advice can’t be taken back once it’s read."],
  ["What if the AI is down?", "Offline mode takes over: keywords pick the topic, and she gets a ready-made plan linked to checked laws, in her language. She can also switch it on herself, so nothing goes to the AI."],
  ["What can’t it do?", "It covers a small set of laws, can miss names, and hasn’t been reviewed by a lawyer. It never files or sends anything."],
];

export default function How() {
  return (
    <>
      <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">How it works</h1>
      <p className="mt-3 max-w-xl text-lg text-soft">Seven steps in a fixed order. The AI writes the words, but code decides what it may use and what you see.</p>
      <p className="mt-6 flex gap-5 text-sm font-semibold"><Who ai={false} /><Who ai /></p>
      <ol className="mt-4">
        {STEPS.map((s, i) => (
          <li key={s.name}>
            {i > 0 && <ArrowDown aria-hidden className="my-1.5 ml-7 size-4 text-soft" />}
            <Card className={cn("flex gap-4 p-4 sm:p-5", s.ai && "border-rose/50 bg-blush/50")}>
              <span aria-hidden className={cn("grid size-10 shrink-0 place-items-center rounded-2xl", s.ai ? "bg-rose text-on-rose" : "bg-muted text-ink")}>{s.ai ? <Bot className="size-5" /> : <Code2 className="size-5" />}</span>
              <div>
                <h2 className="font-bold">{i + 1}. {s.name}<span className="sr-only">, done {s.ai ? "by AI" : "by code"}</span></h2>
                <p className="text-soft">{s.text}</p>
                {s.again && <p className="mt-2 flex items-center gap-1.5 text-sm font-semibold text-rose"><CornerLeftUp aria-hidden className="size-4 shrink-0" />{s.again}</p>}
              </div>
            </Card>
          </li>
        ))}
      </ol>
      <h2 className="mt-12 text-xl font-bold">Design choices</h2>
      <dl className="mt-4 grid gap-x-8 gap-y-6 sm:grid-cols-2">
        {CHOICES.map(([q, a]) => <div key={q} className="border-t pt-4"><dt className="font-bold">{q}</dt><dd className="mt-1 text-[0.95rem] text-soft">{a}</dd></div>)}
      </dl>
      <p className="mt-10 text-sm text-soft">Built with Python, FastAPI, LangGraph, Qdrant, Gemini, Next.js, Tailwind and Radix. Laws from India Code; court extracts from an open archive of Supreme Court judgments.</p>
    </>
  );
}

const Who = ({ ai }: { ai: boolean }) => <span className="flex items-center gap-2">{ai ? <Bot aria-hidden className="size-4 text-rose" /> : <Code2 aria-hidden className="size-4" />}{ai ? "Done by AI" : "Done by code"}</span>;
