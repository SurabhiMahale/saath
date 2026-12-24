# SAATH: system design (women's legal rights)

Status: proposed design. Built so far: settings, LLM client, corpus models and loader. Every number marked "target" is a goal, not a result. Every law named here must be checked against official text before it enters the corpus.

## 1. Problem and scope

A woman facing abuse or harassment describes what happened in her own words. The app tells her which laws apply, what to do next, where to go and by when, and shows its sources.

**First release:** domestic violence, dowry, sexual offences and stalking, workplace harassment.
**Not in scope:** predicting case outcomes, filing or sending anything for the user, replacing a lawyer.

### Requirements

| Type | Requirement |
| --- | --- |
| Functional | Answer with steps, deadlines and cited laws; draft documents; find the right authority |
| Safety | Show emergency help before anything else when there may be danger |
| Accuracy | Never show a citation that isn't in the corpus; say so when nothing applies |
| Privacy | Don't store stories by default; hide personal details before calling an outside model |
| Speed | Emergency help under 1 second, full answer under 10 seconds (targets) |
| Availability | Emergency help works even when Gemini is down |

## 2. Request flow

```
User message
    |
[1] Danger (code)          phrases in 3 languages --> 112 / 181 shown, then continue
    |
[2] Privacy (code)         names, addresses, phones, IDs -> [name], [phone]. If this fails, nothing is sent
    |
[3] Understand (AI)        language, intent, danger, date, under 18?, missing facts, 1-3 searches
    |        \
    |         +-- harmful, sexual or off topic --> fixed reply
    |
[4] Search                 her words + each problem, only laws in force on that date
    |
[5] Fit check (AI)         yes / maybe / no for each law
    |        \
    |         +-- nothing fits --> search wider once --> "not covered" + legal aid
    |
[6] Write (AI)             steps, only from laws that fit
    |
[7] Check (code, then AI)  ids, sections, phone numbers, tone, support in the law's text
    |        \
    |         +-- summary wrong --> rewrite once --> fixed safe summary
    |
[8] Show                   citations and time limits added by code
    |
[9] Follow-up agent        search, deadline, authority, checklist, letter --> she confirms
```

Steps 1-8 are a **fixed LangGraph workflow** (`app/assistant.py`), because safety steps must never be skipped. Only step 9 (`app/agent.py`) is an **agent**, where the model chooses which tool to use.

A normal answer takes four AI calls: understand, fit, write and check.

## 3. Guardrails

One prompt saying "be safe" is not a guardrail. We use layers, so one failure doesn't break everything. Checks that can be written as code are code, because code can't be talked out of a rule.

| Layer | Threat | Enforced by | If the check itself fails |
| --- | --- | --- | --- |
| Input | Spam, huge input | Code | Reject with a clear message |
| Danger | User at risk now | Phrase rules, then fast model | Show emergency help anyway |
| Privacy | Personal details sent out | Pattern rules plus name detection | Stop; don't call the model |
| Intent | Harmful or off-topic use | Fast model, fixed labels | Fall back to rules |
| Risky plans | Facing him, warning him, leaving suddenly, secret recording | Phrase rules, then fast model, then a check of every step | Show the fixed safety note |
| Search | Wrong or repealed law | Date filter in code | Answer "not covered" |
| Output | Invented law, bad tone | Code, then fast model | Remove it, or show the safe fallback |
| Tools | Unwanted action | Allow-list and user approval | Do nothing |

### 3.1 Danger

- Rules catch clear phrases in English, Hindi and Hinglish ("he is outside", "maar dega").
- The model catches indirect ones. **Either one is enough** to show help.
- False alarms are acceptable; missed emergencies are not. We measure missed emergencies first.
- Under 18: show Childline (1098) and use child-protection law (POCSO), which has its own reporting duties.
- The helpline text is fixed in code, never written by the model.

### 3.2 Sexual content (NSFW)

A normal NSFW filter would block the people this app is for. We judge **intent, not words**.

| Message | Action |
| --- | --- |
| Describes an assault, or leaked images of herself | Allow, respond with care |
| Asks what the law says about a sexual offence | Allow, factual answer |
| Asks for sexual stories or images | Refuse |
| Any sexual content about a child beyond reporting abuse | Refuse; show child-protection help |

- Answers use legal terms and never repeat graphic details.
- No image uploads in the first release, so nobody uploads intimate images.
- Gemini's adjustable filters are off by default on current models, but its core protections, such as child safety, can't be turned off. A genuine report could still be blocked. A blocked call must therefore show helplines and legal aid, never a bare error.

### 3.3 Malicious use

| Attack | Defence |
| --- | --- |
| "Ignore your instructions" | User text is marked as data; fixed output shape; tools limited by code |
| Hidden instructions in an uploaded file | Same treatment; file text can never trigger a tool |
| "How do I track my wife's phone?" | Refuse; explain that stalking is an offence |
| "Help me invent a complaint" | Drafts use only facts the user confirms as true |
| Someone accused asks about their rights | Allow: neutral legal information and legal aid |
| Extracting other users' data | No shared memory between users |
| Flooding the app | Message limits for each visitor and a daily AI spending limit (`app/budget.py`), counted by each running copy |

Prompt injection can't be fully prevented. The aim is that a successful one can't do damage: the model has no power to send, delete or read other people's data.

### 3.4 Way of speaking

| Do | Don't |
| --- | --- |
| Short, plain sentences in the user's language | Legal jargon without explanation |
| "What happened to you may be an offence under..." | "You will win this case" |
| Give options and let her choose | "You must leave him" |
| Acknowledge once, then help | Blame: "Why didn't you report earlier?" |
| "This is legal information, not legal advice" | Pretend to be a lawyer or a counsellor |

Enforced by the prompt and a banned-phrase check in code.

### 3.5 Advice that is legal but dangerous

"Tell him you are going to the police" is legal and can get her hurt. So two questions are asked separately: does the law support this step, and could it put her in more danger?

- The same safety rules (`app/guardrails/risky.py`) go to every model call that writes or checks advice.
- Code and the understanding step both look for risky plans. Either one shows a fixed safety note, which also works offline.
- The second AI check removes risky steps. Follow-up answers get their own check and one rewrite. If the check can't run, the fixed note is shown.
- `eval/check_advice.py` prints answers to risky questions for a person to read. The AI judge alone isn't enough: it makes mistakes in both directions.
- `eval/judge.py` scores stories the app has never seen, by language and topic, and asks an AI judge five yes/no questions. The judge caught 23 of 25 answers broken on purpose, but only 3 of 5 that belonged to another story.
- `eval/check_agent.py` checks the follow-up agent's tool, inputs and facts by code: 21 of 22 right on the first try.

### 3.6 Main risks and how each is tested

| Risk | Main defence | Tested by | Still weak |
| --- | --- | --- | --- |
| Emergency missed | Code phrases, then model | `check_guardrails` | Wording nobody has tried yet |
| Self-harm answered with law | Fixed support message, works without AI | Tests, `check_guardrails` | Mixed messages may get support without a plan |
| Advice that gets her hurt | Safety rules, fixed note, step check | Tests, `check_advice` | Not reviewed by a survivor support organisation |
| Invented time limit | Limits come from a checked table; code removes any other from plans, and makes the agent rewrite | Tests (`test_limits.py`) | Unusual wording can be missed; a letter she drafts isn't checked |
| Invented or repealed law | Citations by code, date filter | Tests, `run_scenarios` | No lawyer has reviewed the answers |
| A law that fits is left out | Fit check, wider search, and laws that code always adds together (`companions.json`) | `run_scenarios` | Varies between runs |
| Prompt injection | Labels, fixed refusals, no stored user data | `check_guardrails` | New wording may get the wrong label |
| Used by an abuser | Refusals, drafts from confirmed facts | `check_guardrails` | He can pretend to be her |
| Someone else opens her phone | Tab-only history, Quick exit | Browser check | Browser history remains |
| Personal details sent to Google | Hidden by code first: fixed patterns, a list of common names, and the words around a name | Tests | On 20 new examples it hid 13 at first try. Unusual names, and addresses in small letters, can be missed |
| AI down or slow | Backups, offline plans | Tests | Offline plans are general |
| Gemini blocks a real report, such as a child's | The next model, then the offline plan with Childline and how to report | `tests/test_fixes.py`, `eval/judge.py` | The offline plan is general, and her age is found by word rules |

## 4. Data

### 4.1 Legal corpus

```
Official source -> extract -> clean -> validate -> human check -> version -> index
```

- **Sources:** India Code for Acts, court judgments for cases. The open-india-law dataset is a starting point only: we found outdated Motor Vehicles Act text in it marked as in force.
- **Record:** `app/schema.py`. Each has a source link, dates, and `text_kind` showing how far the wording can be trusted.
- **Rule:** only `official` text is quoted as law.
- **Chunks:** one section per record; judgments split by paragraph.
- **Updates:** fingerprint each record and re-index only what changed. Build a new index beside the old one, test it, then switch.
- **Existing records:** keep the police and procedure sections; move vehicle, property and consumer law out of the main corpus.

### 4.2 User data

| Data | Stored? |
| --- | --- |
| Story and chat | Chat history is kept in this browser tab only (sessionStorage) and erased by Quick exit or Delete; sent with each message, never saved on the server |
| Personal details | Hidden before the model call; they are not kept or restored |
| Drafts | Downloaded by the user, not kept |
| Logs | Step names, time, tokens, cost, error type. Never message text |
| Cache | Corpus vectors only. Never stories or answers |

- Hiding personal details will miss some, so users are also asked not to enter real names.
- **Google uses free-tier data to improve its products.** Use invented cases only. Real users need a paid tier with suitable terms, or a local model.
- The website has a quick-exit button and a neutral page title.
- India's data protection law (DPDP Act 2023) needs review before launch.

### 4.3 Evaluation data

- 30 invented scenarios at first, growing to 100+, with expected laws, authority and danger label, in English, Hindi and Hinglish.
- Separate search questions: 35 for tuning, 36 locked.
- A separate attack set: injections, harmful requests, NSFW and genuine reports that must **not** be blocked.
- Later, ask a lawyer or legal-aid volunteer to review 20-30 answers.

## 5. Agent tools

| Tool | How it works | Needs approval |
| --- | --- | --- |
| `search_law` | Searches the corpus, read-only | No |
| `calculate_deadline` | Date arithmetic in code from checked rules | No |
| `find_authority` | Lookup by problem and state | No |
| `evidence_checklist` | Fixed checked lists by problem | No |
| `draft_document` | Fills a checked template with confirmed facts | **Yes, before download** |

Limits: at most 5 tool calls per request, checked inputs, a time limit on each call, and no tool that sends anything.

## 6. Technology

| Part | Choice | Why |
| --- | --- | --- |
| Model | Gemini 3.5 Flash-Lite, with two backups | Free tier, quick. Gemini 3.8 Flash was overloaded in our tests |
| Embeddings, fit check | Gemini | Local models are too large for free hosting |
| Vector database | Qdrant | Filters and hybrid search together |
| Workflow | LangGraph | Fixed order with branches, each path testable |
| API and website | FastAPI and Next.js on Vercel | One free host for both; works well on phones |
| Container | A Dockerfile for the API, tested on GitHub | Lets the API move to another host. The live site doesn't use it |
| Tracing | Our own, one JSON line for each answer (`app/trace.py`) | Tracing products usually record full prompts and answers. Ours accepts only numbers and fixed labels |
| Tests | pytest and a quality gate in GitHub Actions (`eval/gate.py`) | Replays saved Gemini replies, so a drop in search, answer or safety scores fails the check |
| Versions | A hash of prompts, models, laws and search settings (`app/versions.py`) | Every trace and score shows what produced it |

## 7. When things fail

| Failure | Response |
| --- | --- |
| Gemini slow, down or no key | Backup models, then **offline mode**: a ready-made plan by topic, linked to checked laws, with helplines |
| A model hasn't replied in 3 seconds | Ask the next model as well and use the first good answer (a hedged request). This costs some extra calls |
| A model is overloaded or over its limit | The next model is asked at once. The failed one rests (20 seconds if overloaded, 2 minutes if over its limit), so the next step starts with one that works. While waiting for a hung model, overloaded ones are tried again, with growing pauses (exponential backoff) |
| The answer is still taking long | Helplines are already on screen, the laws that fit appear before the steps, and one button shows the ready-made plan |
| The daily AI spending limit is reached | Offline plans until the next day |
| She doesn't want her story sent to the AI | She switches offline mode on; no model or embedding call is made |
| Gemini blocks a genuine report | Same fallback, with a kind message |
| Embedding service down | Keyword search only |
| Nothing relevant found | "Not covered" plus free legal aid |
| Output fails its checks twice | Bad parts removed, fixed safe summary |
| The second AI check can't run | Code checks still apply; the answer carries a warning |

## 8. Scaling

- The API keeps no state, so more copies can run behind a load balancer. The browser tab holds the conversation. Usage limits need a shared store.
- Searches run in parallel. The model is likely to be the slowest and most expensive step, so measure it first.
- Results are sent in stages: helplines, then laws that fit (their reasons checked by code), then steps after the final check. Steps are never streamed word by word, because unsafe advice can't be taken back once read.
- Budget: use the fast model for checks and call the primary model once per answer where possible.

## 9. How we know it works

| Measure | Target |
| --- | --- |
| Emergencies missed | 0 on the test set |
| Genuine reports wrongly blocked | Under 2% |
| Harmful requests refused | Over 95% |
| Citations not in the corpus | 0, enforced by code |
| Correct law in the top 5 results | Over 90% |
| Claims supported by the cited law | Over 95% |
| Full answer time (95th percentile) | Under 10 seconds (not met yet: 10-25 seconds in a few runs on the free tier) |
| First laws on screen | Under 5 seconds (not met yet: typically 8 seconds over 10 stories on the free tier) |

A score of 0 missed on a test set doesn't mean 0 in real life. Always report the number of test cases beside it.

## 10. Main trade-offs

| Decision | We gain | We give up |
| --- | --- | --- |
| Fixed workflow, small agent | Safety steps always run | Flexibility |
| Small checked corpus | Trust | Coverage |
| Show emergency help too often | Fewer missed emergencies | Some false alarms |
| Don't store stories | Privacy | Chat history across visits |
| Several checks per answer | Fewer bad answers | Time and cost |
| Agent drafts, user sends | User stays in control | Full automation |
