# Kitchen Ops — Multi-Agent Demo

A 5-minute showcase of multi-agent patterns for a Kitchen Operations SaaS audience. Built on **LangGraph** with **Claude Sonnet 4.6** and **Gemini 2.5 Flash** mixed per agent (right model for each task), both routed through **Google Vertex AI**, surfaced via **Streamlit**.

## Three scenes

| Scene | Pattern | What it shows |
|---|---|---|
| **Onboarding** | Parallel fan-out (Send API) | Menu photo → 5 agents enrich in parallel → structured menu |
| **Daily Ops** | Sequential chain + HITL | Forecast → prep → inventory → PO draft → manager approval → commit |
| **Sales Ops** | Parallel monitors | Review responder + slow-daypart promo + menu engineer, all live |

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

# Authenticate to GCP (one time, interactive). Both Claude and Gemini route through Vertex.
gcloud auth application-default login

cp .env.example .env
# edit .env to set GOOGLE_CLOUD_PROJECT (and optionally GOOGLE_CLOUD_LOCATION; default is us-east5)

python -m data.seed --reset       # builds SQLite, ~6k synthetic sales
streamlit run app/streamlit_app.py # opens at localhost:8501
```

### Vertex AI prerequisites

- A GCP project with the **Vertex AI API** enabled
- **Anthropic Claude models** enabled in Vertex Model Garden ([request access here](https://console.cloud.google.com/vertex-ai/publishers/anthropic/model-garden))
- Default region `us-east5` supports both Claude and Gemini. To use Vertex's global endpoint for Claude (no pricing premium), set `GOOGLE_CLOUD_LOCATION=global`.
- Current Anthropic-on-Vertex model IDs: <https://platform.claude.com/docs/en/api/claude-on-vertex-ai>

## Layout

- `kitchen_ops/models.py` — `get_model(role)` is the single point of provider swapping. The `ROLE_TO_PROVIDER` dict is the multi-model pitch.
- `kitchen_ops/agents/` — agent prompts + LLM bindings.
- `kitchen_ops/graphs/` — one StateGraph per scene.
- `kitchen_ops/tools/` — DB-touching tools any agent can call.
- `data/seed.py` — deterministic synthetic data with planted "demo moments" (a guaranteed shortage tomorrow, vendor price drift to trigger the HITL gate, dog/star menu items).
- `app/` — Streamlit pages.

## Offline mode

Set `KITCHEN_OPS_OFFLINE=1` in `.env` to use canned per-role outputs and skip API calls. Demo still runs end-to-end.
