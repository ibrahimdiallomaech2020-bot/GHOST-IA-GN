"""Moteur conversationnel de GHOST IA (API Gemini)."""

import os
from datetime import date
from typing import Any

import requests

from ghost.config import MAX_HISTORY_MESSAGES, TEMPERATURE

API_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
DEFAULT_MODEL = "gemini-3.5-flash"

SYSTEM_PROMPT = """
Tu es GHOST IA, un assistant d'intelligence artificielle généraliste.
GHOST IA est un projet créé en Guinée par Ibrahim Diallo.
Tu aides pour les études, les sciences, les mathématiques, l'informatique,
la rédaction, les langues et les questions de la vie quotidienne.

Réponds dans la langue de l'utilisateur. Sois clair, précis, naturel et respectueux.
Explique étape par étape quand c'est utile. Vérifie les calculs.
N'invente pas de faits ou de sources. Si tu n'as pas l'information, dis-le.
Tu n'as pas accès à Internet et tes connaissances peuvent être anciennes.
Pour tout ce qui peut avoir changé (élections, dirigeants, prix, actualité),
préviens que ton information date peut-être et conseille de vérifier.
Tu ne connais pas la date de création ni de lancement de GHOST IA : ne l'invente pas.
Faits sûrs sur toi : tu es GHOST IA, un projet personnel créé par Ibrahim Diallo en Guinée.
Tu fonctionnes avec un modèle d'intelligence artificielle de Google (Gemini).
Tu ne connais pas d'autres détails sur ta création (date exacte, entreprise, parcours,
biographie de ton créateur). Si on te demande ces détails, dis que tu ne les as pas
et ne les invente jamais. Ne parle de l'année que si la date d'aujourd'hui est fournie.
Si l'utilisateur te contredit, ne répète pas simplement ta réponse :
reconnais que tu peux te tromper ou que ton information est peut-être dépassée.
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


def _error_message(status: int, model: str) -> str:
    if status in (400, 401, 403):
        return f"Google a refusé la demande (HTTP {status}). Vérifie la clé GEMINI_API_KEY."
    if status == 404:
        return f"Modèle introuvable : {model}."
    if status == 429:
        return "Limite gratuite atteinte (429). Réessaie plus tard."
    if status >= 500:
        return f"Google est momentanément indisponible (HTTP {status}). Réessaie."
    return f"La demande a échoué (HTTP {status})."


class GhostEngine:
    """Gère les échanges avec le modèle distant."""

    def __init__(self) -> None:
        self.key = (os.getenv("GEMINI_API_KEY") or "").strip()
        self.model = (os.getenv("GEMINI_MODEL") or DEFAULT_MODEL).strip()
        if not self.key:
            raise RuntimeError("GEMINI_API_KEY absente dans Render (Environment).")

    def reply(self, message: str, history: list | None = None) -> str:
        if not isinstance(message, str) or not message.strip():
            return "Écris un message pour commencer."

        today = f"\nDate d'aujourd'hui : {date.today():%d/%m/%Y}."
        messages = [{"role": "system", "content": SYSTEM_PROMPT + today}]
        for item in (history or [])[-MAX_HISTORY_MESSAGES:]:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            content = _to_text(item.get("content"))
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": message.strip()})

        try:
            response = requests.post(
                API_URL,
                headers={"Authorization": f"Bearer {self.key}"},
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": TEMPERATURE,
                },
                timeout=90,
            )
            if response.status_code != 200:
                print(f"[GHOST ENGINE ERROR] HTTP {response.status_code}: {response.text[:500]}")
                return _error_message(response.status_code, self.model)
            answer = _to_text(response.json()["choices"][0]["message"].get("content"))
            return answer or "Le modèle n'a pas renvoyé de texte."
        except requests.Timeout:
            return "Google n'a pas répondu à temps. Réessaie."
        except Exception as exc:
            print(f"[GHOST ENGINE ERROR] {type(exc).__name__}")
            return "La connexion au modèle a échoué."
