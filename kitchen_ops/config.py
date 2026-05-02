"""Central configuration: env vars, model IDs, demo thresholds."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "kitchen_ops.db"
SEED_DIR = DATA_DIR / "seed"

# Model IDs — change here to re-aim the entire demo.
# Both go through Vertex AI. For current Anthropic-on-Vertex IDs:
#   https://platform.claude.com/docs/en/api/claude-on-vertex-ai
CLAUDE_MODEL_ID = os.getenv("CLAUDE_MODEL_ID", "claude-sonnet-4-6")
GEMINI_MODEL_ID = os.getenv("GEMINI_MODEL_ID", "gemini-2.5-flash")

# Demo thresholds (Scene 2 HITL).
PO_APPROVAL_THRESHOLD_USD = 500.0
PRICE_DELTA_INTERRUPT_PCT = 10.0

# Offline mode swaps every model for a deterministic stub.
OFFLINE = os.getenv("KITCHEN_OPS_OFFLINE", "0") == "1"

# GCP / Vertex AI configuration. Auth is via Application Default Credentials
# (gcloud auth application-default login or service-account JSON).
# Default location is "global" — supported by both newer Anthropic Claude models
# and Gemini on Vertex. No regional pricing premium; dynamic routing.
GOOGLE_CLOUD_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT")
GOOGLE_CLOUD_LOCATION = os.getenv("GOOGLE_CLOUD_LOCATION", "global")
