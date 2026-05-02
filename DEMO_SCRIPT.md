# Kitchen Ops Demo — Presenter Script

**Length:** ~5–6 minutes (Scene 3 latency is the main variable)
**Audience:** Customer's product / engineering team — they're a Kitchen Operations SaaS vendor
**Goal:** Show three multi-agent patterns they could embed in their product, pitched as *"right model for each task"* across **two providers AND three Claude tiers**, all routed through Google Vertex AI.

---

## Architecture

### High-level stack

```mermaid
flowchart TB
    UI["Streamlit UI<br/>3 scene tabs · live agent timeline · per-agent output panels"]
    LG["LangGraph runtime<br/>StateGraph · Send API · interrupt() / resume · SqliteSaver checkpointer"]
    GM["get_model(role) — single point of model selection<br/>kitchen_ops/models.py · ROLE_TO_MODEL dict"]
    V["Google Vertex AI<br/>ChatAnthropicVertex + ChatVertexAI · ADC auth · location=global"]
    M["Models<br/>Claude Opus 4.7 · Opus 4.6 · Sonnet 4.6 · Gemini 2.5 Flash"]
    DB[("SQLite<br/>menu · sales · inventory · vendors · reviews · POs · LangGraph state")]

    UI --> LG
    LG --> GM
    GM --> V
    V --> M
    LG <--> DB

    classDef ui fill:#fef3c7,stroke:#9ca3af
    classDef rt fill:#dbeafe,stroke:#9ca3af
    classDef vx fill:#fed7aa,stroke:#9ca3af
    classDef db fill:#e5e7eb,stroke:#9ca3af
    class UI ui
    class LG,GM rt
    class V,M vx
    class DB db
```

### Scene 1 — Onboarding (parallel fan-out via Send API)

```mermaid
flowchart LR
    S(["START"]) --> V["Vision Extractor<br/>Gemini 2.5 Flash"]
    V -.Send.-> P["Price Benchmarker<br/>Sonnet 4.6"]
    V -.Send.-> D["Description Writer<br/>Sonnet 4.6"]
    V -.Send.-> A["Allergen Tagger<br/>Gemini 2.5 Flash"]
    V -.Send.-> C["Category Classifier<br/>Gemini 2.5 Flash"]
    P --> M["Merger<br/>(Python)"]
    D --> M
    A --> M
    C --> M
    M --> PR["Persister<br/>(Python)"]
    PR --> E(["END"])

    classDef opus47 fill:#60a5fa,stroke:#9ca3af
    classDef opus46 fill:#93c5fd,stroke:#9ca3af
    classDef sonnet fill:#dbeafe,stroke:#9ca3af
    classDef gemini fill:#fed7aa,stroke:#9ca3af
    classDef pure fill:#e5e7eb,stroke:#9ca3af
    classDef term fill:#f3f4f6,stroke:#9ca3af
    class V,A,C gemini
    class P,D sonnet
    class M,PR pure
    class S,E term
```

### Scene 2 — Daily Ops (sequential chain + HITL interrupt)

```mermaid
flowchart LR
    S(["START"]) --> F["Demand Forecaster<br/>Sonnet 4.6"]
    F --> PP["Prep Planner<br/>Sonnet 4.6"]
    PP --> AG["Aggregate Needs<br/>(Python)"]
    AG --> CI["Inventory Checker<br/>(Python)"]
    CI -. no shortage .-> E(["END"])
    CI -- shortage --> Q["Get Quotes<br/>(Python)"]
    Q --> PO["Procurement Agent<br/>Opus 4.7"]
    PO --> G{"⏸ Approval Gate<br/>interrupt()<br/>fires if total > $500<br/>or drift > 10%"}
    G -- approved --> CM["Commit PO<br/>(Python)"]
    G -. rejected .-> E
    CM --> E

    classDef opus47 fill:#60a5fa,stroke:#9ca3af
    classDef sonnet fill:#dbeafe,stroke:#9ca3af
    classDef pure fill:#e5e7eb,stroke:#9ca3af
    classDef hitl fill:#fef3c7,stroke:#9ca3af
    classDef term fill:#f3f4f6,stroke:#9ca3af
    class F,PP sonnet
    class PO opus47
    class AG,CI,Q,CM pure
    class G hitl
    class S,E term
```

### Scene 3 — Sales Ops (parallel monitors)

```mermaid
flowchart LR
    S(["START"]) -.-> R["Review Responder<br/>Sonnet 4.6"]
    S -.-> P["Promo Agent<br/>Sonnet 4.6"]
    S -.-> M["Menu Engineer<br/>Opus 4.6"]
    R --> SM["Summarize<br/>(Python)"]
    P --> SM
    M --> SM
    SM --> E(["END"])

    classDef opus46 fill:#93c5fd,stroke:#9ca3af
    classDef sonnet fill:#dbeafe,stroke:#9ca3af
    classDef pure fill:#e5e7eb,stroke:#9ca3af
    classDef term fill:#f3f4f6,stroke:#9ca3af
    class R,P sonnet
    class M opus46
    class SM pure
    class S,E term
```

**Color key:** 🟦 darkest blue = Claude Opus 4.7 · medium blue = Opus 4.6 · light blue = Sonnet 4.6 · 🟧 = Gemini 2.5 Flash · ⬜ = Python (no LLM) · 🟨 = human-in-the-loop gate.

---

## Pre-flight (before the call)

- [ ] `gcloud auth application-default print-access-token` returns a token (ADC active)
- [ ] `.env` is set: `GOOGLE_CLOUD_PROJECT=...`, `GOOGLE_CLOUD_LOCATION=global`, `KITCHEN_OPS_OFFLINE=0`
- [ ] Anthropic models enabled in Vertex Model Garden for the project (Sonnet 4.6, Opus 4.6, Opus 4.7 at minimum)
- [ ] `python -m data.seed --reset` ran cleanly (resets planted demo moments)
- [ ] Streamlit is running and reachable from your laptop (port-forward via `gcloud compute ssh -- -L 8501:localhost:8501` if running on a VM)
- [ ] Browser open at the **home page** (`/`) — not on a scene tab
- [ ] Terminal open in a second window in case you need to show `kitchen_ops/models.py`

If anything looks off in pre-flight, set `KITCHEN_OPS_OFFLINE=1` in `.env` and restart Streamlit. The demo runs end-to-end with canned outputs — same UI, deterministic results, zero API calls.

---

## Open (45 sec)

> *"What you're about to see is a demo of multi-agent patterns built for kitchen operations. It runs on **LangGraph** for orchestration, with **four models — Claude Opus 4.7, Opus 4.6, Sonnet 4.6, and Gemini 2.5 Flash — mixed agent-by-agent**, all routed through **Google Vertex AI**. One auth path, one billing relationship."*

> *"The pitch is 'right model for each task.' That includes choosing between providers AND choosing the right Claude tier — Opus for highest-stakes work, Sonnet for general agents."*

**Scroll down to the Architecture section.** Click through the three scene tabs.

> *"Three scenes, three multi-agent patterns. Onboarding uses parallel fan-out. Daily Ops is a sequential chain with a human-in-the-loop gate. Sales Ops runs three monitors in parallel. Look at the node colors — darker blue is Opus, lighter blue is Sonnet, orange is Gemini, gray is pure Python helpers."*

**Scroll to the Agent → model assignment table.**

> *"This is the entire 'right model for each task' story in one screen. Procurement's on Opus 4.7 because it drafts dollar amounts that gate human approval. Menu Engineer's on Opus 4.6 for deep multi-dimensional analysis. Six other Claude agents on Sonnet 4.6 for general reasoning. Five Gemini agents handle vision and classification where speed matters."*

---

## Scene 1 — Onboarding (90 sec)

**Click:** 🍕 Onboarding tab.

> *"Onboarding a new restaurant usually means someone hand-typing 50 menu items into your system. Watch what we do instead."*

**Point at:** the menu image on the left.

> *"This is a photo of a typical Italian restaurant menu. We trigger one click —"*

**Click:** ▶ Onboard sample menu.

> *"— and you'll see the multi-agent pattern called **parallel fan-out**."*

**As cards light up, narrate:**

> *"Vision Extractor — Gemini Flash — reads the items from the photo first. The moment it returns, four enrichers fire in parallel: a price benchmarker, a description writer, an allergen tagger, and a category classifier."*

**When the per-agent panels populate, scroll through them.** This is the new high-impact moment — the panels fill in independently as each enricher returns.

> *"Watch the four enricher panels populate independently — different completion order means they're truly running in parallel, not sequenced. Vision pulled out 18 items. The pricing agent flagged some items as below-market with rationale. The description writer generated 1-2 sentence menu copy for each. The allergen tagger inferred dairy/gluten/etc. from item names. The category classifier bucketed everything into appetizer/entree/dessert/drink."*

**Scroll down to the Final structured menu.**

> *"And here's the merger's output: every item with description, allergens, category, pricing verdict — ready to publish. Onboarding goes from a half-day of data entry to about 20 seconds."*

**Pitch beat:** *"In LangGraph terms this is the **Send API** — the orchestrator spawns four parallel branches keyed by data and the runtime aggregates the results. Each enricher writes to a different state key, so there's no merge conflict by design."*

---

## Scene 2 — Daily Ops (2 min)

**Click:** 📋 Daily Ops tab.

> *"This scene is about kitchen operations — forecasting demand, planning prep, and ordering supplies. The pattern is a **sequential chain with a human-in-the-loop approval gate**."*

**Point at:** the threshold caption.

> *"Policy: any purchase order over $500, or with any line item that drifted more than 10% in price versus last week, requires manager approval before it auto-sends to a vendor."*

**Click:** ▶ Plan tomorrow.

**As the chain progresses, narrate against the per-agent panels:**

> *"Demand Forecaster — Sonnet 4.6 — reads two weeks of POS history and predicts tomorrow's covers and per-item mix."*

**When forecast panel populates:** point at the predicted-covers metric and rationale, then the by-item table.

> *"Prep Planner — also Sonnet 4.6 — converts the forecast into prep tasks per kitchen station."*

**When prep panel populates:** point at the station / item / qty table.

> *"Inventory Checker is a pure-Python step — no LLM needed for 'multiply forecast by recipes, compare to on-hand stock.' Found a tomato sauce shortage."*

> *"Now the **Procurement Agent** — Claude Opus 4.7. This is the most expensive Claude tier and we use it specifically here because this agent is making the financial decision that gates human approval. It picks a vendor, prices the line items, and drafts the PO."*

**When procurement panel populates and the approval modal pops:**

> *"And here's the human-in-the-loop interrupt firing. The system noticed that tomato sauce jumped 13% at this vendor this week, which trips the policy gate. The graph paused execution and is waiting for a manager."*

**Point at the line item showing the price drift, then at the procurement rationale.**

> *"Notice the agent included its rationale for picking this vendor — that's the kind of context a human needs to make a decision in under 30 seconds. This isn't a notification or an email; the LangGraph state is literally suspended. Click approve and it resumes from exactly where it stopped."*

**Click:** ✅ Approve.

**When PO commits:**

> *"Purchase order committed, ID assigned. Total time from forecast to ready-to-send: under a minute, with a human checkpoint baked into the protocol."*

**Pitch beat:** *"This is the pattern your customers want for any high-stakes automation — let agents do the work, but pause for humans on threshold breaches. The interrupt and resume are first-class LangGraph primitives. State is durable in SQLite, so the manager could approve hours later from a different device."*

---

## Scene 3 — Sales Ops (90 sec)

**Click:** 📈 Sales Ops tab.

> *"Last scene is sales optimization — three agents that should run continuously, monitoring the business and surfacing things humans should act on. The pattern is **parallel monitors** — three agents fanned out from start, joined at a summarize node."*

**Click:** ▶ Run analysis.

**All three cards light up "running" simultaneously.**

> *"Three agents running concurrently. Review Responder is reading the last week of Yelp and Google reviews, drafting replies in the restaurant's voice, and escalating anything 1-2 stars. Promo Agent is looking at daypart sales and finding the slowest window. Menu Engineer is running the BCG-style classification on the menu."*

**After ~5–10s, two panels (reviews + promo) populate. Menu engineer is still running.**

> *"Look — Review Responder and Promo Agent finished in about 5 seconds each, both on Sonnet 4.6. Menu Engineer is still going — that's running on **Opus 4.6** because it's doing the deepest analysis: multi-dimensional star/dog/puzzle/plowhorse classification across the entire menu. We accept ~45 seconds of latency in exchange for richer reasoning. This is the multi-tier story in real time."*

**While waiting, walk through the populated panels.**

**Reviews panel:**
> *"Three review drafts. The 1-star 'cold fries' review was auto-escalated to the manager — see the badge. The 5-star tiramisu review has a thanks-themed reply ready to send. Each draft includes a sentiment classification."*

**Promo panel:**
> *"The agent identified the 2-5pm window as the slowest daypart by 4×, and proposed a high-margin afternoon promotion. There's the Instagram caption ready to copy-paste."*

**When menu engineer finishes:**

> *"And there's Menu Engineer's output — every menu item classified, with reason and concrete suggestion. Stars to feature, dogs to drop, puzzles to re-merchandise, plowhorses to nudge prices on."*

**Pitch beat:** *"This is the pattern for any 'always-on intelligence' surface in your product. Three monitors, three different LLM tiers picked for cost-quality fit, all fanning out from the same state graph and converging on a single summary."*

---

## Close (45 sec)

**Click back to home page.**

> *"Three scenes, three patterns: parallel fan-out, sequential with HITL, parallel monitors. Every scene mixes models — across providers AND across Claude tiers — picked per agent based on the cognitive shape of the task. Vision and classification go to Gemini Flash for speed and cost. General reasoning to Sonnet 4.6. Highest-stakes financial work to Opus 4.7. Deepest classification work to Opus 4.6. And every model goes through Vertex AI — one auth path, one billing relationship, one operations story."*

**Optional final beat — switch to terminal.**

> *"And the entire 'right model for each task' configuration lives in one dict in one file."*

```bash
sed -n '20,55p' kitchen_ops/models.py
```

> *"Fourteen agent roles, four models. Swap any role to a different model with a one-line edit. That's the abstraction we'd recommend you embed in your product so model choice never blocks shipping a feature."*

---

## Likely questions + how to handle

**Q: Why Vertex AI specifically — what does that buy you over the direct Anthropic and Google AI APIs?**
A: Three things. (1) **One auth path** — Application Default Credentials covers both providers; no API keys to rotate. (2) **One billing relationship** — Anthropic pricing through GCP, single invoice. (3) **Data residency + compliance** — for customers with GCP-only mandates, Vertex is often the only path that clears infosec. Cost per token is essentially identical to direct.

**Q: Why three Claude tiers and not just one?**
A: Cost-quality fit. Opus 4.7 is roughly 5× the price of Sonnet per token — only worth it for the agent making the dollar-amount decision that gates human approval. Sonnet 4.6 handles the bulk of reasoning and long-form generation at a price point where you can run it constantly. Opus 4.6 sits between them as a "deep analysis" tier where reasoning quality matters more than latency.

**Q: How do you handle hallucinations in the procurement agent?**
A: Two layers. (1) The agent uses `with_structured_output(Pydantic schema)` — output is schema-validated before it touches the graph state. (2) The HITL gate catches anything outside policy — the agent's job is to draft, never to commit. Humans approve the dollar moves.

**Q: What happens when an agent fails mid-graph?**
A: LangGraph's checkpointer (we use SqliteSaver) snapshots state after every node. A failed node retries in place; the chain doesn't restart from the top. For Scene 2 specifically, if the approval times out, state is durable — the manager can come back hours later and approve.

**Q: Why is Menu Engineer so slow?**
A: It's on Opus 4.6 with extended reasoning. Opus models burn output tokens reasoning before committing to the structured tool call — the 8000-token budget gives the model room to reason and then call the tool. We pay ~45s of latency to get richer classification quality. If your product needs sub-10s for this, Sonnet 4.6 produces decent classifications in 5-8s; one-line code change.

**Q: Can we swap in our own / local models / Bedrock / OpenAI?**
A: Yes — anything LangChain wraps. The `get_model(role)` function is the only place that names a provider. Add an `if provider == "ollama":` or `"bedrock":` branch and you've added the new backend to every agent in the demo.

**Q: How big is the LangGraph runtime overhead?**
A: Sub-second per graph invocation, dominated by LLM calls. State serialization to SQLite adds ~10ms per node. Perceived latency is 100% the model latency.

**Q: Why do some Gemini agents return `list[ItemX]` and others use dicts?**
A: Gemini's structured-output (function calling) silently drops the `additionalProperties` JSON-schema keyword. That means open-ended `dict[str, V]` schemas come back empty. We use closed-shape `list[ItemX]` for any agent that may run on Gemini, then convert to dict in the graph node. Documented in `kitchen_ops/agents/onboarding.py:24`.

---

## Fallbacks

- **Vertex Anthropic returns 404** → models aren't enabled in Model Garden. Open the Anthropic publisher page in Cloud Console and click Enable.
- **Conference Wi-Fi dies mid-demo** → set `KITCHEN_OPS_OFFLINE=1` in `.env`, restart Streamlit. Canned per-role outputs run end-to-end with no API calls. Same UI, deterministic results.
- **`gcloud auth application-default print-access-token` fails** → run `gcloud auth application-default login` and restart Streamlit.
- **Scene 2 doesn't trigger the approval gate** → reseed: `python -m data.seed --reset`. The planted price drift on tomato sauce + mozzarella is what trips it.
- **Streamlit doesn't pick up a code change** → if you edited a file under `kitchen_ops/` (the package), Streamlit may have cached the old import. Restart Streamlit. Page files (`app/pages/*.py`) reload reliably without restart.
- **Menu Engineer 45s is too slow on stage** → before the demo, edit `kitchen_ops/models.py` and change `"menu_engineer": ("claude", "claude-opus-4-6")` to `("claude", "claude-sonnet-4-6")`. Faster, slightly less rich classification.
- **You want to demo with a customer's actual menu photo** → drop it at `data/seed/menu_photo.jpg` before launching. Vision Extractor handles arbitrary menu images.
