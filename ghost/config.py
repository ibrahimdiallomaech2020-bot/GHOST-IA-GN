"""Configuration centralisée de GHOST IA."""

import os

APP_NAME = "GHOST IA"
APP_DESCRIPTION = "Assistant intelligent généraliste créé en Guinée 🇬🇳"

DEFAULT_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
HF_TOKEN = (os.getenv("HF_TOKEN") or "").strip() or None
MODEL_ID = (os.getenv("GHOST_MODEL_ID") or DEFAULT_MODEL).strip()
PROVIDER = "auto"

MAX_HISTORY_MESSAGES = 16
MAX_NEW_TOKENS = 900
TEMPERATURE = 0.6
