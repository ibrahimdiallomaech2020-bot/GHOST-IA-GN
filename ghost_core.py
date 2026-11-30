"""Noyau conversationnel de GHOST IA.

Ce module sépare le moteur IA de l'interface web.
Le modèle est exécuté par un fournisseur d'inférence Hugging Face ;
ce fichier ne contient ni poids de modèle ni entraînement local.
"""

import os
from typing import Any

from huggingface_hub import InferenceClient


DEFAULT_MODEL = "Qwen/Qwen3-4B-Thinking-2507"
MAX_HISTORY_MESSAGES = 20

SYSTEM_PROMPT = """
Tu es GHOST IA, un assistant généraliste créé en Guinée.
Tu aides dans les études, les sciences, les mathématiques,
l'informatique, la rédaction, les langues et la vie quotidienne.

Consignes :
- Réponds dans la langue de l'utilisateur.
- Sois clair, naturel, précis et respectueux.
- Explique étape par étape quand c'est utile.
- Vérifie les calculs et signale les incertitudes.
- N'invente pas de faits, de sources ou de capacités.
- Adapte la longueur de la réponse à la demande.
"""


def _content_to_text(content: Any) -> str:
    """Transforme le contenu d'un message Gradio en texte simple."""
    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "\n".join(part.strip() for part in parts if part.strip())

    return ""


class GhostCore:
    """Moteur de conversation de GHOST IA."""

    def __init__(self) -> None:
        token = os.getenv("HF_TOKEN")
        if not token:
            raise RuntimeError("La variable HF_TOKEN n'est pas configurée.")

        self.model = os.getenv("GHOST_MODEL_ID", DEFAULT_MODEL)
        self.client = InferenceClient(api_key=token)

    def answer(self, user_message: str, history: list | None = None) -> str:
        """Envoie le message et les derniers échanges au modèle."""
        if not isinstance(user_message, str) or not user_message.strip():
            return "Écris un message pour commencer."

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        # Gradio 6 transmet l'historique au format messages : role/content.
        for item in (history or [])[-MAX_HISTORY_MESSAGES:]:
            if not isinstance(item, dict):
                continue

            role = item.get("role")
            content = _content_to_text(item.get("content"))

            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

        messages.append({"role": "user", "content": user_message.strip()})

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

            return "Je n'ai pas reçu de réponse exploitable du modèle."

        except Exception as exc:
            print(f"[GHOST CORE] Erreur du fournisseur IA : {exc!r}")
            return (
                "Le moteur IA est momentanément indisponible. "
                "Réessaie dans quelques instants."
            )
