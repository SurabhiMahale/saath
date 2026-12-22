# SolveMyCase

Legal information for women in India facing abuse or harassment: which laws apply, what to do next and where to go, with checked sources. Work in progress: a rebuild of the SolveMyCase team capstone with a new focus.

## Setup (Windows, VS Code terminal)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Then open `.env` and add your Gemini API key (from Google AI Studio) after `GEMINI_API_KEY=`. Without a key, the app runs in offline mode.

## Run

```powershell
python -m app.llm      # test the API key
python -m app.ingest   # check the legal corpus
python -m app.embeddings          # update the search index after changing laws
python -m eval.compare_search     # compare search methods
pytest                 # run the tests
```

## Progress

See [plan.md](plan.md) for what each phase covers and [docs/system-design.md](docs/system-design.md) for the design.

- [x] Phase 1: setup and config
- [ ] Phase 2: legal corpus (in progress)
- [x] Phase 3: embeddings and vector database
- [x] Phase 4: hybrid search
- [ ] Phase 5: baseline RAG and first test set
- [ ] Phase 6: input guardrails, intake and query rewriting
- [ ] Phase 7: reranking and applicability
- [ ] Phase 8: answer and output guardrails
- [ ] Phase 9: LangGraph workflow
- [ ] Phase 10: evaluation
- [ ] Phase 11: API, website and hosting
- [ ] Phase 12: agent and MCP server

Later features, including Hindi and document upload, are in the [future roadmap](plan.md#future-roadmap).
