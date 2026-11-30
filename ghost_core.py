"""
GHOST IA CORE 1.0 — premier noyau de conversation
Créé pour servir de base évolutive à GHOST IA.

Ce module :
- reçoit un message et l'historique d'une conversation ;
- transmet le tout à un modèle compatible avec l'API Hugging Face ;
- renvoie la réponse du modèle ;
- garde le moteur séparé du reste de l'application.

Il ne crée pas un nouveau modèle d'IA : il organise l'utilisation du modèle choisi.
"""

import os
from typing import Any, Dict, List, Optional

from huggingface_hub import InferenceClient


DEFAULT_MODEL = "Qwen/Qwen2.5-7B-Instruct"

GHOST_SYSTEM_PROMPT = """
Tu es GHOST IA, un assistant d'intelligence artificielle généraliste.
Tu aides notamment en sciences, mathématiques, informatique, rédaction,
langues, culture générale et vie quotidienne.

RÈGLES DE RÉPONSE :
- Comprends la demande avant de répondre.
- Réponds dans la langue utilisée par l'utilisateur.
- Explique simplement, étape par étape, lorsque c'est utile.
- Pour les calculs et problèmes, vérifie soigneusement le résultat.
- N'invente jamais une source, une capacité ou un fait.
- Si tu ne sais pas, dis-le clairement.
- Adapte la longueur de ta réponse à la demande.
- Sois respectueux, naturel et précis.
"""


def _extract_text(content: Any) -> str:
    """Convertit différents formats de contenu en texte."""
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: List[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "\n".join(part for part in parts if part)

    return ""


class GhostCore:
    """Noyau central indépendant de l'interface utilisateur."""

    def __init__(
        self,
        api_token: Optional[str] = None,
        model_id: Optional[str] = None,
        system_prompt: str = GHOST_SYSTEM_PROMPT,
        max_tokens: int = 1200,
    ) -> None:
        self.api_token = api_token or os.getenv("HF_TOKEN")
        self.model_id = model_id or os.getenv("GHOST_MODEL_ID", DEFAULT_MODEL)
        self.system_prompt = system_prompt
        self.max_tokens = max_tokens

        if not self.api_token:
            raise ValueError(
                "Le jeton HF_TOKEN est absent. Configure-le dans les variables "
                "d'environnement de ton hébergement."
            )

        self.client = InferenceClient(api_key=self.api_token)

    def answer(
        self,
        user_message: str,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """Génère une réponse à partir du message et de l'historique."""
        if not isinstance(user_message, str) or not user_message.strip():
            return "Écris une question ou un message pour commencer."

        messages: List[Dict[str, str]] = [
            {"role": "system", "content": self.system_prompt}
        ]

        # On conserve uniquement les messages utilisateur/assistant valides.
        for item in history or []:
            if not isinstance(item, dict):
                continue

            role = item.get("role")
            text = _extract_text(item.get("content"))

            if role in ("user", "assistant") and text.strip():
                messages.append({"role": role, "content": text})

        messages.append({"role": "user", "content": user_message.strip()})

        try:
            result = self.client.chat.completions.create(
                model=self.model_id,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=0.7,
            )

            answer = result.choices[0].message.content
            if isinstance(answer, str) and answer.strip():
                return answer.strip()

            return "Je n'ai pas réussi à produire une réponse. Réessaie."

        except Exception as exc:
            # Le détail reste dans les logs techniques, pas dans la réponse publique.
            print(f"[GHOST CORE] Erreur du fournisseur : {exc!r}")
            return (
                "GHOST IA rencontre momentanément un problème avec son moteur. "
                "Réessaie dans quelques instants."
            )


# Petit test local :
# 1. Définir HF_TOKEN dans les variables d'environnement.
# 2. Lancer : python ghost_core.py
if __name__ == "__main__":
    core = GhostCore()
    print(core.answer("Bonjour GHOST IA. Présente-toi en deux phrases."))
