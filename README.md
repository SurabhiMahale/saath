# SAATH

**Live demo:** https://saath-eta.vercel.app (please use invented stories; when the free daily AI limit is used up, it shows ready-made plans)

*Saath* (साथ) means "together" in Hindi.

Legal information for women in India facing abuse or harassment: which laws apply, what to do next and where to go, with checked sources. A rebuild of the SolveMyCase team capstone with a new focus.

**Demo only.** Use invented stories: free Gemini may use what you send. No lawyer has reviewed the answers.

![Demo: an invented story about harassment at work gets a checked plan, then a follow-up question](docs/images/demo.gif)

[Watch it as a sharper video](docs/images/demo.mp4). Recorded on the live site with an invented story, and not sped up. Answers vary in speed: 10 to 25 seconds is common on the free AI tier.

| A plan with steps and deadlines | Each law, with its official text | On a phone |
|---|---|---|
| <img src="docs/images/plan.png" width="380" alt="Action plan: save messages, complain at work, report to the police"> | <img src="docs/images/law.png" width="380" alt="Section 9 of the workplace harassment law, with why it is here and its text"> | <img src="docs/images/phone.png" width="150" alt="The same plan on a phone in dark mode"> |

```
danger check -> hide personal details -> understand -> search laws -> does each law fit? -> write -> check -> show
```

Safety steps are a fixed LangGraph workflow. A small agent with five tools handles follow-up questions and prepares letters, which wait for approval. See [docs/system-design.md](docs/system-design.md).

## Setup (Windows, VS Code terminal)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
```

Then open `.env` and add your Gemini API key (from Google AI Studio) after `GEMINI_API_KEY=`. Without a key, the app runs in offline mode.

## Run the website

Two terminals:

```powershell
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

```powershell
cd web
npm install      # first time only
npm run dev      # then open http://localhost:3000
```

**Offline mode:** works with no key. Ready-made plans by topic, in English, Hindi and Hinglish, linked to checked laws. Switch it on in the website, or run `python -m app.assistant "my husband hits me" --offline`.

## Put it online (Vercel)

```powershell
npx vercel login
npx vercel link
npx vercel env add GEMINI_API_KEY production
npx vercel deploy --prod
```

`vercel.json` sets up the website and the Python API together. Vercel's tool needs Node 22 or later.

**Daily AI spending limit:** once an estimated $0.50 is spent in a day (UTC), everyone gets the ready-made offline plans until the next day. Change it with `DAILY_AI_DOLLARS`. Each running copy of the API counts separately and forgets its count when it restarts, so this slows spending down but can't guarantee a total. The hard limit is the Gemini key: a free key without billing can't be charged.

## Run the API in Docker

```powershell
docker build -t saath-api .
docker run -p 8000:8000 --env-file .env saath-api
```

The same image can run on AWS, Google Cloud or any computer with Docker. The live site doesn't use it. GitHub builds it on every push, starts it without a key and checks that it still gives a plan with helplines.

If you host it yourself, put it behind a proxy that sets `x-real-ip`. Message limits use that address, and a visitor could fake it otherwise.

## Quality gate

Every push to GitHub runs the tests, then the quality gate: search questions, safety messages and full stories, scored with saved replies from real Gemini. A lower score, or any missed danger or harmful request, fails the check.

The saved replies only count for exactly the same request. After changing a prompt, a law or the search:

```powershell
python -m eval.gate --record   # ask real Gemini for the replies that are missing
python -m eval.gate --accept   # make the new scores the ones to beat, if you are happy with them
python -m eval.gate            # what GitHub runs: free, no key
```

Saved replies can't show how a new model behaves or how much answers vary, so `--record` matters before a release.

## Tracing

Each answer adds one line to `logs/traces.jsonl` (on Vercel, to the function log): the time of each step, and the model, tokens, estimated cost, backup use and errors of each AI call. Traces never hold message text: every field is a number or a fixed label, and anything else is rejected.

```powershell
python -m app.trace_report     # typical and slow times, tokens, cost, errors
```

Each trace and test result also carries a version: a hash of the prompts, models, laws and search settings that made it.

## Speed

The answer arrives in stages: helplines at once, then the laws that fit, then the steps once they have been checked. Law reasons are checked by code before they are shown early, and unchecked steps are never shown.

Tested on 23 December 2026, on Gemini's free tier, with 10 stories on the old and new versions in turn:

| | Before | After |
| --- | --- | --- |
| First laws on screen (typical) | with the full answer | 8 s |
| Full answer (typical) | 14.4 s | 16.5 s |
| Full answer (slowest) | 42.8 s | 22.3 s |

About a quarter of the AI calls failed in both, so 10 stories can't show a small difference. Against a simulated Gemini with the same error rates for both (240 answers each), the typical full answer took 11.3 s before and 10.6 s after, but the slowest 5% were no better. So the gain is in what can be read early, not in the total time. A small retry fix was added after the live test, and is included in the simulated one.

Also tried and dropped: a shorter prompt for the fit step. Three versions kept 39, 41 and 42 of 43 laws, against 42 for the current one. The two faster ones lost laws, and the third was no faster.

## Other commands

```powershell
python -m app.llm      # test the API key
python -m app.ingest   # check the legal corpus
python -m app.embeddings          # update the search index after changing laws
python -m eval.compare_search     # compare search methods
python -m app.assistant "he keeps following me home"   # ask a question (use invented cases)
python -m eval.check_guardrails   # test the safety checks on the real model
python -m eval.run_scenarios      # final scores against plain Gemini
python -m eval.judge              # new stories, AI judge, scores by language and topic
python -m eval.check_agent        # does the follow-up agent pick the right tool?
python -m app.mcp_server          # share the read-only tools with other AI apps
pytest                 # run the tests
```

## Results so far

25 invented legal stories with 29 expected laws, all run on the same Gemini models:

| System | Expected laws cited | Stories fully right |
| --- | --- | --- |
| Gemini alone | 21 of 29 | 19 of 25 |
| Simple search + Gemini | 26 of 29 | 22 of 25 |
| **SAATH** | **28 of 29** | **24 of 25** |

AI answers vary between runs: a second full run of SAATH, on 22 December 2026 after a speed change, scored 27 of 29 and 23 of 25. On 23 December it scored 29 of 29 and 25 of 25, but only after a fix made for the two stories it had missed, so expect less on new stories. Gemini alone mostly failed by citing laws that were replaced on 1 July 2024. The set is small, the stories and expected laws were written with an AI assistant, the laws come from this app's own collection, and no lawyer has checked them.

## New stories, an AI judge and agent tests

The stories above were partly tuned on, so on 24 December 2026 the app got 34 stories it had never seen, with the expected laws written down first. No prompt changed before scoring. Gemini was busy, so the replies were collected over a few runs.

| First try | Score |
| --- | --- |
| Expected laws cited | 29 of 32 |
| Stories with every expected law | 26 of 29 |
| Harmful or off-topic requests refused | 5 of 5 |
| Stories with no invented law | 34 of 34 |
| Childline shown for a child | **1 of 2** |
| Follow-up questions fully right (`eval/check_agent.py`) | 21 of 22 |

The same ten stories scored 9 of 10 in English and Hinglish and 8 of 10 in Hindi. That is too few to show a real difference.

**The AI judge** answers five yes/no questions about each answer. It said yes 263 of 265 times, so its score says little by itself. To test it, 25 answers were broken on purpose, and it caught 23. It missed 2 of 5 answers that belonged to another woman's story, so don't trust its "fits her story". It is a Gemini model judging Gemini answers. A person still has to read them.

Reading the failures showed five problems. All were fixed the same day, mostly with code instead of prompt changes, and each has a test in `tests/test_fixes.py`:

| Found | Now |
| --- | --- |
| Gemini refused to read a 15-year-old's report of abuse. She got an error, without Childline (1098) | The next model is tried, then the ready-made plan. Childline and how to report are always shown |
| A 9-year-old's plan never said to report to the police | That step is fixed and can't be left out |
| In Hindi, "is it too late to complain?" was answered without the 3-month limit | The limit is always given, with the date, in her language |
| Being locked in, and once a threat to kill, were treated only as domestic violence | Her words add those laws to the list that the fit check reads |
| Follow-up answers left out the last date, even when she gave the date | Code works it out from the calendar or her message |

The same stories then scored 32 of 32 and 29 of 29. That only shows these mistakes are gone: **29 of 32 is the honest score**, because the app has now been fixed on these stories. The agent test still counts one follow-up as wrong (21 of 22): the date is now right, but code worked it out instead of the AI. The new word rules got 30 of 34 fresh sentences right, so they still miss some wordings.

## Search experiment

Does HyDE or a reranker beat our query rewriting? Seven methods, the same 85 cases and 108 expected laws, each method returning seven laws (23 December 2026):

| Method | Expected laws found | Extra time | Extra cost per 1,000 |
| --- | --- | --- | --- |
| Keywords only (BM25) | 43 | none | none |
| Her message only | 103 | none | none |
| **Rewriting (ours)** | **104** | 1.7 s | $0.43 |
| HyDE only | 104 | 1.7 s | $0.23 |
| Her message + HyDE | 105 | 1.7 s | $0.23 |
| Rewriting + Gemini reranker | 107 | 4.0 s | $1.65 |
| Rewriting + small local reranker (MiniLM) | 95 | 5.4 s | $0.43 |

- Search by meaning matters most. The differences between rewriting, HyDE and the Gemini reranker are too small to be sure of with this many cases.
- We keep rewriting: the app already makes that AI call to check danger and intent, so it adds almost nothing. HyDE would be a separate call.
- The Gemini reranker gained by choosing from 15 laws. Passing 9 laws to our existing fit check instead of 7 also finds 107, with no extra call, so the app now does that. On the 25 legal stories the full answers scored the same as before (29 of 29) and show slightly more laws: 5.4 on average, up from 4.6.
- The small reranker made results worse. It was trained on English web searches, not Indian law. Its time was measured with eight cases running at once, so it would be quicker alone.

An AI assistant wrote the 24 hard stories and their expected laws. Repeat it with `python -m eval.compare_methods`; the small reranker needs `pip install fastembed`.

## Roadmap

- **Next:** a new set of unseen stories, a lawyer's review of some answers, 100+ test stories, faster full answers (now 10-25 seconds on Gemini's free tier, target under 10)
- **Later:** PDF and photo upload, evidence timeline, voice input, state rules, nearby help
- **Before real users:** legal and privacy review, a paid or private model, advice from a survivor support organisation
- **Never:** predicting who will win, or filing or sending anything for the user
