# Kitchen Ops — Multi-Agent Demo

A 5-minute showcase of multi-agent patterns for a Kitchen Operations SaaS audience. Built on **LangGraph** with **Claude Opus 4.7 + Opus 4.6 + Sonnet 4.6 + Gemini 2.5 Flash** mixed agent-by-agent (right model for each task), all routed through **Google Vertex AI**, surfaced via **Streamlit**.

> 📜 **For presenters:** see [`DEMO_SCRIPT.md`](./DEMO_SCRIPT.md) — full architecture diagrams, scene-by-scene narration, Q&A, and fallbacks.

## Three scenes

| Scene | Pattern | LangGraph primitive | What it shows |
|---|---|---|---|
| 🍕 **Onboarding** | Parallel fan-out | `Send` API | Menu photo → vision (Gemini) → 4 enrichers in parallel → merger → published menu |
| 📋 **Daily Ops** | Sequential + HITL | `interrupt()` / resume | Forecast → prep → inventory → PO draft → manager approval gate → commit |
| 📈 **Sales Ops** | Parallel monitors | Multi-edge fan-out | Review responder + slow-daypart promo + menu engineer, lit up live |

## Architecture (high level)

```mermaid
flowchart LR
    UI["Streamlit UI<br/>3 scenes · live agent timeline · per-agent panels"] --> LG["LangGraph<br/>StateGraph · Send · interrupt · SqliteSaver"]
    LG --> GM["get_model(role)"]
    GM --> V["Vertex AI<br/>(ADC auth, location=global)"]
    V --> M["Claude Opus 4.7 / Opus 4.6 / Sonnet 4.6<br/>Gemini 2.5 Flash"]
    LG <--> DB[("SQLite<br/>app data + graph state")]
```

## Right model for each task

The `ROLE_TO_MODEL` dict in [`kitchen_ops/models.py`](./kitchen_ops/models.py) is the multi-model pitch in code. Swap any role to a different model with a one-line edit.

| Tier | Model (via Vertex) | Roles |
|---|---|---|
| Highest stakes | **Claude Opus 4.7** | `procurement_agent`, `orchestrator` |
| Deep reasoning | **Claude Opus 4.6** | `menu_engineer` |
| General agents | **Claude Sonnet 4.6** | `demand_forecaster`, `prep_planner`, `price_benchmarker`, `description_writer`, `review_responder`, `promo_agent` |
| Vision + classification | **Gemini 2.5 Flash** | `vision_extractor`, `allergen_tagger`, `category_classifier`, `inventory_checker`, `sentiment_classifier` |

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

# Authenticate to GCP (one time, interactive). Both Claude and Gemini route through Vertex.
gcloud auth application-default login

cp .env.example .env
# edit .env to set GOOGLE_CLOUD_PROJECT (and optionally GOOGLE_CLOUD_LOCATION; default is global)

python -m data.seed --reset       # builds SQLite, ~6k synthetic sales
streamlit run app/streamlit_app.py # opens at localhost:8501
```

### Vertex AI prerequisites

- A GCP project with the **Vertex AI API** enabled
- **Anthropic Claude models** enabled in Vertex Model Garden ([Claude Sonnet 4.6, Opus 4.6, Opus 4.7](https://console.cloud.google.com/vertex-ai/publishers/anthropic/model-garden))
- Default location `global` works for both Claude and Gemini (no regional pricing premium for Claude)
- Current Anthropic-on-Vertex model IDs: <https://platform.claude.com/docs/en/api/claude-on-vertex-ai>

### Run on a Compute Engine VM

The Streamlit server binds to `0.0.0.0:8501`. To reach it from your laptop, port-forward over SSH:

```bash
gcloud compute ssh YOUR_INSTANCE --zone=YOUR_ZONE -- -L 8501:localhost:8501 -N
# then open http://localhost:8501 on your laptop
```

## Offline mode

Set `KITCHEN_OPS_OFFLINE=1` in `.env` to use canned per-role outputs and skip all API calls. Same UI, deterministic results — useful for live demos when conference Wi-Fi is unreliable.

## Layout

```
kitchen_ops/
├── models.py            # get_model(role) — single point of model selection
├── agents/              # prompts + LLM bindings, one file per scene
├── graphs/              # one StateGraph per scene + checkpointer factory
├── tools/               # DB-touching helpers any agent can call
├── schema.py + db.py    # SQLModel tables + engine
└── offline_stub.py      # canned per-role outputs for OFFLINE mode

app/
├── streamlit_app.py     # home: architecture diagrams + agent assignment
├── pages/{1,2,3}_*.py   # one page per scene
└── components/          # shared agent-timeline component

data/
├── seed.py              # deterministic seed builder (planted demo moments)
└── seed/menu_photo.jpg  # sample menu image for Scene 1
```

## Tests

```bash
pytest tests/test_graphs_smoke.py -v
```

Four smoke tests covering provider routing + each graph end-to-end. Runs in OFFLINE mode (no GCP needed for CI).

## License

[MIT](./LICENSE)
