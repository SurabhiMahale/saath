# SolveMyCase: system design (women's legal rights)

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
[1] Input checks (code)       length, rate limit, language
    |
[2] Danger check (code) ----- danger ---> show 112 / 181 now, then continue
    |
[3] Hide personal details     names, phones, addresses -> [PERSON_1], [PHONE_1]
    |
[4] Classify (fast model)     topic, intent, danger, incident date, under 18?
    |        |        |
    |        |        +-- harmful request --> refuse, offer safe help
    |        +----------- off topic --------> polite redirect
    |
[5] Rewrite and search        dense + keyword, filtered by incident date
    |
[6] Rerank, check it applies  nothing applies --> "not covered" + legal aid
    |
[7] Write the answer          primary model, sources only, fixed JSON shape
    |
[8] Output checks (code + fast model)
    |     citations exist | claims supported | tone | no leaked details
    |     fail --> one repair attempt --> safe fallback
    |
[9] Restore details, show answer
    |
[10] Agent tools on request   deadline, authority, draft --> user approves
```

Steps 1-9 are a **fixed workflow**, because safety steps must never be skipped. Only step 10 is an **agent**, where the model chooses which tool to use.

## 3. Guardrails

One prompt saying "be safe" is not a guardrail. We use layers, so one failure doesn't break everything. Checks that can be written as code are code, because code can't be talked out of a rule.

| Layer | Threat | Enforced by | If the check itself fails |
| --- | --- | --- | --- |
| Input | Spam, huge input | Code | Reject with a clear message |
| Danger | User at risk now | Phrase rules, then fast model | Show emergency help anyway |
| Privacy | Personal details sent out | Pattern rules plus name detection | Stop; don't call the model |
| Intent | Harmful or off-topic use | Fast model, fixed labels | Fall back to rules |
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
| Flooding the app | Rate and cost limits per session |

Prompt injection can't be fully prevented. The aim is that a successful one can't do damage: the model has no power to send, delete or read other people's data.

### 3.4 Way of speaking

| Do | Don't |
| --- | --- |
| Short, plain sentences in the user's language | Legal jargon without explanation |
| "What happened to you may be an offence under..." | "You will win this case" |
| Give options and let her choose | "You must leave him" |
| Acknowledge once, then help | Blame: "Why didn't you report earlier?" |
| "This is legal information, not legal advice" | Pretend to be a lawyer or a counsellor |

Enforced by the prompt, a banned-phrase check in code, and a tone score in evaluation.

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
| Story and chat | Only in the browser tab; sent with each message, never saved on the server |
| Personal details | Hidden before the model call; the lookup table lasts for one request |
| Drafts | Downloaded by the user, not kept |
| Logs | Step names, time, tokens, cost, error type. Never message text |
| Cache | Corpus vectors only. Never stories or answers |

- Hiding personal details will miss some, so users are also asked not to enter real names.
- **Google uses free-tier data to improve its products.** Use invented cases only. Real users need a paid tier with suitable terms, or a local model.
- The website has a quick-exit button and a neutral page title.
- India's data protection law (DPDP Act 2023) needs review before launch.

### 4.3 Evaluation data

- 30-40 invented scenarios at first, growing to 100+, with expected laws, authority and danger label, in English, Hindi and Hinglish.
- Split into a set for tuning and a locked set for final scores.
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
| Main model | Gemini 3.8 Flash | Stable, has a free tier |
| Fast model | Gemini 3.5 Flash-Lite | Cheap checks and classification |
| Embeddings, reranking | Gemini | Local models are too large for free hosting |
| Vector database | Qdrant | Filters and hybrid search together |
| Workflow | LangGraph | Branches, pausing for approval |
| API and website | FastAPI and Next.js on Vercel | One free host for both; works well on phones |
| Tracing | Langfuse or OpenTelemetry | With message text turned off |
| Tests | pytest in GitHub Actions | Blocks changes that lower scores |

## 7. When things fail

| Failure | Response |
| --- | --- |
| Gemini slow or down | Time limit and one retry, then helplines plus matching law sections without an AI summary |
| Gemini blocks a genuine report | Same fallback, with a kind message |
| Embedding service down | Keyword search only |
| Nothing relevant found | "Not covered" plus free legal aid |
| Output fails its checks twice | Safe fallback, never the unchecked answer |

## 8. Scaling

- The API keeps no state, so more copies can run behind a load balancer. The browser tab holds the conversation. Usage limits need a shared store.
- Searches run in parallel. The model is likely to be the slowest and most expensive step, so measure it first.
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
| Full answer time (95th percentile) | Under 10 seconds |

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
