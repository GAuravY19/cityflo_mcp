# Cityflo route-review MCP server

## Run

Use the project virtual environment:

```powershell
.\venv\Scripts\python.exe -m cityflo_mcp.server --transport stdio
```

The server exposes:

- `analyze_route_review` — full route verdicts and worst-three ranking.
- `get_route_evidence` — one route's verdict and supporting trip evidence.
- `get_data_quality` — validation findings and excluded trip IDs.

`analyze_route_review` uses Gemini ops-event interpretation by default. Add a
`GEMINI_API_KEY` to `.env` for that mode. For deterministic local testing
without Gemini, call it with `use_llm_context=false`.

Every `analyze_route_review` call overwrites `DECISION.md`. It also recreates
`decisions.jsonl`; pass `transcript_decisions` with exact quote/anchor objects
when transcript-backed ledger entries are available. The server deliberately
does not invent transcript quotes.

The pipeline is:

```text
load → validate → preprocess → raw lateness → ops events → event adjustments
→ route aggregation → verdicts/ranking → MCP response
```
