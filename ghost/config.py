"""Configuration centralisée de GHOST IA."""

import os

APP_NAME = "GHOST IA"
APP_DESCRIPTION = "Assistant intelligent généraliste créé en Guinée 🇬🇳"

# Qwen3-4B-Instruct-2507 n'est actuellement pas déployé par un fournisseur
# d'Inference Providers. Llama 3.1 8B Instruct est disponible via plusieurs
# fournisseurs compatibles avec l'API de chat Hugging Face.
DEFAULT_MODEL = "meta-llama/Llama-3.1-8B-Instruct"
HF_TOKEN = (os.getenv("HF_TOKEN") or "").strip() or None
MODEL_ID = (os.getenv("GHOST_MODEL_ID") or DEFAULT_MODEL).strip()
PROVIDER = "auto"

MAX_HISTORY_MESSAGES = 16
MAX_NEW_TOKENS = 900
TEMPERATURE = 0.6
