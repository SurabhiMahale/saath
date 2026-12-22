# SAATH

*Saath* (साथ) means "together" in Hindi.

Legal information for women in India facing abuse or harassment: which laws apply, what to do next and where to go, with checked sources. A rebuild of the SolveMyCase team capstone with a new focus.

**Demo only.** Use invented stories: free Gemini may use what you send. No lawyer has reviewed the answers.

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

`vercel.json` sets up the website and the Python API together.

## Other commands

```powershell
python -m app.llm      # test the API key
python -m app.ingest   # check the legal corpus
python -m app.embeddings          # update the search index after changing laws
python -m eval.compare_search     # compare search methods
python -m app.assistant "he keeps following me home"   # ask a question (use invented cases)
python -m eval.check_guardrails   # test the safety checks on the real model
python -m eval.run_scenarios      # final scores against plain Gemini
python -m app.mcp_server          # share the read-only tools with other AI apps
pytest                 # run the tests
```

## Progress

See [plan.md](plan.md) for what each phase covers and [docs/system-design.md](docs/system-design.md) for the design.

- [x] Phase 1: setup and config
- [x] Phase 2: legal corpus
- [x] Phase 3: embeddings and vector database
- [x] Phase 4: hybrid search
- [x] Phase 5: baseline RAG and first test set
- [x] Phase 6: input guardrails, intake and query rewriting
- [x] Phase 7: reranking and applicability
- [x] Phase 8: answer and output guardrails
- [x] Phase 9: LangGraph workflow
- [x] Phase 10: evaluation
- [ ] Phase 11: API, website and hosting (built, not deployed yet)
- [x] Phase 12: agent and MCP server

Later features, including document upload, are in the [future roadmap](plan.md#future-roadmap).
