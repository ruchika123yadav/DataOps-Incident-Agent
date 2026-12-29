# DataOps Incident Agent

A bounded AI agent that investigates pipeline incidents using read-only SQL tools rather than unconstrained LLM-generated SQL.

![Tool-calling workflow](docs/architecture.svg)

## Features
- LangGraph state machine: plan → tool → report, with a clarification branch.
- Four tools: recent failures, pipeline health, reconciliation gaps and run lookup.
- LangChain native tool calling and JSON-planner fallback for local LLMs; strict Pydantic argument validation.
- A guided offline mode, read-only SQLite, parameterized SQL and an inspectable execution trace.

## Start the investigation console
```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```
Open http://localhost:8000. Try **Investigate R-103** or **Reconcile counts**. The sample database is initialized from `data/schema.sql` (synthetic operations snapshot).

### Use free local tool-calling AI
Install [Ollama](https://ollama.com/download), run `ollama pull qwen2.5:7b`, start Ollama and choose **Local LLM tools**. Change `LOCAL_MODEL` for a smaller tool-capable model or configure `LOCAL_LLM_URL` for a compatible local server. Guided mode needs no LLM.

```bash
python -m unittest discover -s tests -v
```

| Question | Tool |
|---|---|
| Show recent failures | recent_failures |
| Reconcile row counts | reconcile_batches |
| Investigate R-103 | lookup_run |

No SQL supplied by the model is executed, no operational data is mutated, and the report is derived from returned rows. This is a narrow diagnostic agent, not an unrestricted autonomous remediation system.

Docker (offline mode): `docker build -t dataops-incident-agent . && docker run --rm -p 8000:8000 dataops-incident-agent`. A local LLM in a separate container/host requires setting its reachable base URL.

[Real local-model smoke test](docs/local_model_smoke.json): Qwen2.5-1.5B with the JSON-plan fallback selected R-103, executed the authorized lookup and returned the failed billing run. Native tool calling remains available for compatible models.
