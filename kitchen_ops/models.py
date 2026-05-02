"""Single point of model selection for every agent.

Both Claude (via ChatAnthropicVertex) and Gemini (via ChatVertexAI) are routed
through Vertex AI — one GCP auth path, one billing relationship.

ROLE_TO_MODEL is the multi-model pitch in code form: each agent role names the
specific model that fits its job. Three Claude tiers + one Gemini tier:

  - Opus 4.7   → highest-stakes (financial decisions, top-level orchestration)
  - Opus 4.6   → deep multi-dimensional reasoning
  - Sonnet 4.6 → general reasoning + long-form generation
  - Gemini 2.5 Flash → vision, classification, sentiment (fast + cheap)

Swap any role to a different model with a one-line edit here.
"""
from __future__ import annotations

from typing import Any

from kitchen_ops import config

# (provider, model_id) per role.
ROLE_TO_MODEL: dict[str, tuple[str, str]] = {
    # --- Tier 1: Opus 4.7 — highest-stakes financial / orchestration ---
    "orchestrator":      ("claude", "claude-opus-4-7"),
    "procurement_agent": ("claude", "claude-opus-4-7"),

    # --- Tier 2: Opus 4.6 — deep multi-dimensional reasoning ---
    "menu_engineer":     ("claude", "claude-opus-4-6"),

    # --- Tier 3: Sonnet 4.6 — general reasoning + long-form ---
    "demand_forecaster":  ("claude", "claude-sonnet-4-6"),
    "prep_planner":       ("claude", "claude-sonnet-4-6"),
    "price_benchmarker":  ("claude", "claude-sonnet-4-6"),
    "description_writer": ("claude", "claude-sonnet-4-6"),
    "review_responder":   ("claude", "claude-sonnet-4-6"),
    "promo_agent":        ("claude", "claude-sonnet-4-6"),

    # --- Gemini 2.5 Flash — vision / classification / sentiment ---
    "vision_extractor":     ("gemini", "gemini-2.5-flash"),
    "allergen_tagger":      ("gemini", "gemini-2.5-flash"),
    "category_classifier":  ("gemini", "gemini-2.5-flash"),
    "inventory_checker":    ("gemini", "gemini-2.5-flash"),
    "sentiment_classifier": ("gemini", "gemini-2.5-flash"),
}

# Human-readable model name (for UI badges and the home-page legend).
MODEL_DISPLAY = {
    "claude-opus-4-7":   "Claude Opus 4.7",
    "claude-opus-4-6":   "Claude Opus 4.6",
    "claude-sonnet-4-6": "Claude Sonnet 4.6",
    "gemini-2.5-flash":  "Gemini 2.5 Flash",
}

# Tier labels for grouping in the UI.
MODEL_TIER = {
    "claude-opus-4-7":   "Opus 4.7 — highest-stakes",
    "claude-opus-4-6":   "Opus 4.6 — deep reasoning",
    "claude-sonnet-4-6": "Sonnet 4.6 — general agents",
    "gemini-2.5-flash":  "Gemini Flash — vision + classification",
}


def provider_for(role: str) -> str:
    return ROLE_TO_MODEL[role][0]


def model_id_for(role: str) -> str:
    return ROLE_TO_MODEL[role][1]


def display_for(role: str) -> str:
    """Human-readable model name for UI badges."""
    return f"{MODEL_DISPLAY[model_id_for(role)]} via Vertex AI"


# Backwards-compat shim for older code paths and tests that import these names.
ROLE_TO_PROVIDER = {role: pm[0] for role, pm in ROLE_TO_MODEL.items()}
PROVIDER_DISPLAY = {
    "claude": "Claude (Sonnet 4.6 / Opus 4.6 / Opus 4.7) via Vertex AI",
    "gemini": "Gemini 2.5 Flash via Vertex AI",
}


def _require_gcp() -> None:
    if not config.GOOGLE_CLOUD_PROJECT:
        raise RuntimeError(
            "GOOGLE_CLOUD_PROJECT is not set. Either set it in .env or "
            "enable KITCHEN_OPS_OFFLINE=1 to run with canned outputs."
        )


# Models that no longer accept the `temperature` parameter (Anthropic deprecated
# it for newer Opus models that use extended-thinking sampling internally).
# When Anthropic deprecates `temperature` for additional models, add them here.
_NO_TEMPERATURE_MODELS = {"claude-opus-4-7"}


def get_model(role: str, *, temperature: float = 0.2, max_tokens: int = 1500, **kwargs: Any):
    """Return a LangChain chat model bound to the right Vertex backend for `role`.

    In OFFLINE mode returns a deterministic stub so the demo runs without GCP auth.
    """
    if config.OFFLINE:
        from kitchen_ops.offline_stub import OfflineModel
        return OfflineModel(role=role)

    _require_gcp()
    provider, model_id = ROLE_TO_MODEL[role]

    if provider == "claude":
        from langchain_google_vertexai.model_garden import ChatAnthropicVertex
        ctor_kwargs: dict[str, Any] = {
            "model_name": model_id,
            "project": config.GOOGLE_CLOUD_PROJECT,
            "location": config.GOOGLE_CLOUD_LOCATION,
            "max_tokens": max_tokens,
            **kwargs,
        }
        if model_id not in _NO_TEMPERATURE_MODELS:
            ctor_kwargs["temperature"] = temperature
        return ChatAnthropicVertex(**ctor_kwargs)
    if provider == "gemini":
        # NOTE: ChatVertexAI is marked deprecated in langchain-google-vertexai 3.2,
        # but it remains the explicit Vertex path for Gemini. The suggested
        # replacement (ChatGoogleGenerativeAI) historically targets the Google AI
        # API (api-key auth). We want Vertex (ADC auth), so we stay on this class
        # until the official Vertex-targeted replacement is finalized.
        import warnings
        from langchain_core._api.deprecation import LangChainDeprecationWarning
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", LangChainDeprecationWarning)
            from langchain_google_vertexai import ChatVertexAI
            return ChatVertexAI(
                model_name=model_id,
                project=config.GOOGLE_CLOUD_PROJECT,
                location=config.GOOGLE_CLOUD_LOCATION,
                temperature=temperature,
                max_output_tokens=max_tokens,
                **kwargs,
            )
    raise ValueError(f"Unknown provider {provider!r} for role {role!r}")
