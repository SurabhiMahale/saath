# SolveMyCase

A full rebuild and extension of the SolveMyCase capstone: step-by-step guidance on Indian legal disputes, grounded in retrieved laws and judgments.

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
python -m app.llm
```

## Progress

See [plan.md](plan.md) for what each phase covers.

- [x] Phase 1: project setup and config
- [ ] Phase 2: data models and legal corpus
- [ ] Phase 3: embeddings and vector index
- [ ] Phase 4: hybrid search
- [ ] Phase 5: baseline RAG answer
- [ ] Phase 6: guardrail and query rewriting
- [ ] Phase 7: reranking and applicability check
- [ ] Phase 8: planner and citation check
- [ ] Phase 9: LangGraph pipeline
- [ ] Phase 10: evaluation
- [ ] Phase 11: API, UI and deployment
- [ ] Phase 12: follow-up agent and MCP server
- [ ] Phase 13: document upload and multilingual input
