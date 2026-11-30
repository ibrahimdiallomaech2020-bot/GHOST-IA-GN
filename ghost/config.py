"""Configuration centralisée de GHOST IA."""

import os

APP_NAME = "GHOST IA"
APP_DESCRIPTION = "Assistant intelligent généraliste créé en Guinée 🇬🇳"
DEFAULT_MODEL = "Qwen/Qwen3-4B-Instruct-2507"

HF_TOKEN = os.getenv("HF_TOKEN")
MODEL_ID = os.getenv("GHOST_MODEL_ID", DEFAULT_MODEL)
MAX_HISTORY_MESSAGES = 16
MAX_NEW_TOKENS = 1200
TEMPERATURE = 0.6
