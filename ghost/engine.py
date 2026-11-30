"""Moteur conversationnel de GHOST IA."""

from typing import Any

from huggingface_hub import InferenceClient

from ghost.config import (
    HF_TOKEN,
    MAX_HISTORY_MESSAGES,
    MAX_NEW_TOKENS,
    MODEL_ID,
    PROVIDER,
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


def _friendly_error(exc: Exception) -> str:
    """Transforme les erreurs du fournisseur en indications compréhensibles."""
    response = getattr(exc, "response", None)
    status = getattr(response, "status_code", None)
    detail = str(exc).lower()

    if status in (401, 403) or "unauthorized" in detail or "forbidden" in detail:
        return (
            "Accès Hugging Face refusé (401/403). Le jeton HF_TOKEN est invalide "
            "ou n'a pas l'autorisation « Make calls to Inference Providers »."
        )
    if status == 404 or "model_not_found" in detail or "not found" in detail:
        return (
            f"Modèle ou fournisseur introuvable ({MODEL_ID}). Vérifie que ce modèle "
            "est proposé par un fournisseur d'inférence."
        )
    if status == 429 or "too many requests" in detail or "rate limit" in detail:
        return (
            "Limite Hugging Face atteinte (429). Attends un peu ou vérifie les crédits "
            "et limites de ton compte Inference Providers."
        )
    if status in (500, 502, 503, 504):
        return f"Le fournisseur IA est momentanément indisponible (HTTP {status}). Réessaie plus tard."
    if "timeout" in detail or "timed out" in detail:
        return "Le fournisseur IA n'a pas répondu à temps. Réessaie dans quelques instants."

    suffix = f" Détail technique : {type(exc).__name__}"
    if status:
        suffix += f" (HTTP {status})"
    return "La requête vers Hugging Face a échoué." + suffix


class GhostEngine:
    """Gère les échanges avec le modèle distant."""

    def __init__(self) -> None:
        if not HF_TOKEN:
            raise RuntimeError(
                "HF_TOKEN absent : ajoute le jeton Hugging Face dans les variables "
                "d'environnement de Render."
            )
        # Le modèle et le routage sont fixés dès la création du client.
        self.client = InferenceClient(
            model=MODEL_ID,
            provider=PROVIDER,
            token=HF_TOKEN,
            timeout=90,
        )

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
                messages=messages,
                max_tokens=MAX_NEW_TOKENS,
                temperature=TEMPERATURE,
            )
            if not response.choices:
                return "Le fournisseur IA a répondu sans proposer de réponse."
            answer = _to_text(response.choices[0].message.content)
            if answer:
                return answer
            return "Le modèle n'a pas renvoyé de texte exploitable."
        except Exception as exc:
            # Le détail est conservé dans les journaux Render, jamais le jeton.
            print(f"[GHOST ENGINE ERROR] {type(exc).__name__}: {exc}")
            return _friendly_error(exc)
