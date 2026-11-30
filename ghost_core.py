"""Moteur conversationnel de GHOST IA."""

import os
from typing import Any

from huggingface_hub import InferenceClient


DEFAULT_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
MAX_HISTORY = 16

SYSTEM_PROMPT = """
Tu es GHOST IA, un assistant d'intelligence artificielle généraliste créé en Guinée.
Tu aides pour les études, les sciences, les mathématiques, l'informatique,
la rédaction, les langues et les questions de la vie quotidienne.

Réponds dans la langue de l'utilisateur. Sois clair, précis, naturel et respectueux.
Explique étape par étape quand c'est utile. Vérifie les calculs.
N'invente pas de faits ou de sources. Si tu n'es pas sûr, dis-le clairement.
"""


def content_to_text(content: Any) -> str:
    """Convertit le contenu d'un message en texte."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and part.get("type") == "text":
                parts.append(str(part.get("text", "")))
        return "\n".join(p.strip() for p in parts if p.strip())
    return ""


class GhostCore:
    """Connexion au modèle IA distant."""

    def __init__(self) -> None:
        token = os.getenv("HF_TOKEN")
        if not token:
            raise RuntimeError("La variable HF_TOKEN est absente.")
        self.model = os.getenv("GHOST_MODEL_ID", DEFAULT_MODEL)
        self.client = InferenceClient(api_key=token)

    def answer(self, message: str, history: list | None = None) -> str:
        if not isinstance(message, str) or not message.strip():
            return "Écris un message pour commencer."

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for item in (history or [])[-MAX_HISTORY:]:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            text = content_to_text(item.get("content"))
            if role in ("user", "assistant") and text:
                messages.append({"role": role, "content": text})

        messages.append({"role": "user", "content": message.strip()})

        try:
            result = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=1200,
                temperature=0.6,
            )
            answer = result.choices[0].message.content
            if isinstance(answer, str) and answer.strip():
                return answer.strip()
            return "Le modèle n'a pas renvoyé de réponse exploitable."
        except Exception as exc:
            print(f"[GHOST CORE] Erreur du fournisseur : {exc!r}")
            return (
                "Le moteur IA est temporairement indisponible. "
                "Vérifie le jeton HF_TOKEN et l'accès au modèle dans Hugging Face."
            )
