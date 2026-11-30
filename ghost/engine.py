"""Moteur conversationnel de GHOST IA."""

from typing import Any

from huggingface_hub import InferenceClient

from ghost.config import (
    HF_TOKEN,
    MAX_HISTORY_MESSAGES,
    MAX_NEW_TOKENS,
    MODEL_ID,
    TEMPERATURE,
)

SYSTEM_PROMPT = """
Tu es GHOST IA, un assistant d'intelligence artificielle généraliste créé en Guinée.
Tu aides pour les études, les sciences, les mathématiques, l'informatique,
la rédaction, les langues et les questions de la vie quotidienne.

Réponds dans la langue de l'utilisateur. Sois clair, précis, naturel et respectueux.
Explique étape par étape quand c'est utile. Vérifie les calculs.
N'invente pas de faits ou de sources. Si tu n'es pas sûr, dis-le clairement.
"""


def _to_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
        return "\n".join(part.strip() for part in parts if part.strip())
    return ""


class GhostEngine:
    """Gère les échanges avec le modèle distant."""

    def __init__(self) -> None:
        if not HF_TOKEN:
            raise RuntimeError("HF_TOKEN n'est pas configuré dans l'environnement.")
        self.client = InferenceClient(api_key=HF_TOKEN)

    def reply(self, message: str, history: list | None = None) -> str:
        if not isinstance(message, str) or not message.strip():
            return "Écris un message pour commencer."

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for item in (history or [])[-MAX_HISTORY_MESSAGES:]:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            content = _to_text(item.get("content"))
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

        messages.append({"role": "user", "content": message.strip()})

        try:
            response = self.client.chat.completions.create(
                model=MODEL_ID,
                messages=messages,
                max_tokens=MAX_NEW_TOKENS,
                temperature=TEMPERATURE,
            )
            answer = response.choices[0].message.content
            if isinstance(answer, str) and answer.strip():
                return answer.strip()
            return "Le modèle n'a pas renvoyé de réponse exploitable."
        except Exception as exc:
            print(f"[GHOST ENGINE] {exc!r}")
            return (
                "Le moteur IA est temporairement indisponible. "
                "Vérifie le jeton Hugging Face et l'accès au modèle."
            )
