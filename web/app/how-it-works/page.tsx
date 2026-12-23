const STEPS: [string, string][] = [
  ["Danger check", "Code looks for danger phrases in English, Hinglish and Hindi, and shows helplines even if the AI is down."],
  ["Privacy", "Phone numbers, emails, ID numbers and common name patterns are hidden before the AI reads anything."],
  ["Understand", "One quick AI call finds the language, intent, date and each separate problem. Harmful requests get a fixed refusal."],
  ["Search", "Laws are found by meaning, plus exact words when a section is named. Only laws in force on the incident date can appear."],
  ["Fit check", "The AI compares each law with the facts. If nothing fits, it searches once more, then says it isn’t covered."],
  ["Write", "The AI writes the steps from the laws that passed. Time limits come from a checked table, never from the AI."],
  ["Final check", "Code removes invented laws, wrong sections and unknown phone numbers. A second AI call checks each step against the law’s text."],
];
const CHOICES: [string, string][] = [
  ["Why a fixed workflow?", "An agent can decide to skip a step. Safety checks must always run, so code sets the order. An agent handles only follow-up questions, with five tools and at most five calls."],
  ["Why not only keyword search?", "People don’t use legal words. On 36 separate test questions, keywords found the right law in the top five 56% of the time, against 97% for the chosen method."],
  ["Where are my chats kept?", "Only in this browser tab, because someone else may use your phone. Quick exit or Delete all erases them. There is no account or database of stories. Masked text is sent to Google’s Gemini, whose free service may use it, which is why this demo asks for invented stories."],
  ["What if the AI is down?", "Offline mode takes over: keywords pick the topic, and she gets a ready-made plan linked to checked laws, in her language. She can also switch it on herself, so nothing goes to the AI."],
  ["What can’t it do?", "It covers a small set of laws, can miss names, and hasn’t been reviewed by a lawyer. It never files or sends anything."],
];

export default function How() {
  return (
    <>
      <h1 className="text-3xl font-bold tracking-tight">How it works</h1>
      <p className="mt-3 max-w-xl text-lg text-soft">Seven steps in a fixed order. The AI writes the words, but code decides what it may use and what you see.</p>
      <ol className="mt-8">
        {STEPS.map(([t, d], i) => (
          <li key={t} className="relative pb-6 pl-14 last:pb-0">
            {i < STEPS.length - 1 && <span aria-hidden className="absolute bottom-0 left-[1.1875rem] top-11 w-0.5 bg-line" />}
            <span aria-hidden className="absolute left-0 top-0 grid size-10 place-items-center rounded-full bg-blush font-bold text-on-blush">{i + 1}</span>
            <h2 className="pt-1.5 font-bold">{t}</h2>
            <p className="text-soft">{d}</p>
          </li>
        ))}
      </ol>
      <h2 className="mt-10 text-xl font-bold">Design choices</h2>
      <dl className="mt-4 grid gap-3 sm:grid-cols-2">
        {CHOICES.map(([q, a]) => <div key={q} className="rounded-3xl border bg-card p-5"><dt className="font-bold">{q}</dt><dd className="mt-1 text-sm text-soft">{a}</dd></div>)}
      </dl>
      <p className="mt-8 text-sm text-soft">Built with Python, FastAPI, LangGraph, Qdrant, Gemini, Next.js, Tailwind and Radix. Laws from India Code; court extracts from an open archive of Supreme Court judgments.</p>
    </>
  );
}
