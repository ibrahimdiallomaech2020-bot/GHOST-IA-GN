"""Interface web Gradio de GHOST IA (avec comptes et discussions sauvegardées)."""

import gradio as gr

from ghost.accounts import AccountError, Accounts
from ghost.config import APP_DESCRIPTION, APP_NAME
from ghost.engine import GhostEngine

_engine = None
_accounts = Accounts()

LOGO = "file_00000000569c81f4b03ae3e30b4075fa.png"


# ---------- messages ----------
def respond(message, history, session, conv_id):
    """Répond, puis sauvegarde la discussion si l'utilisateur est connecté."""
    global _engine
    history = history or []
    if not isinstance(message, str) or not message.strip():
        return "", history, conv_id, gr.update(), ""

    try:
        if _engine is None:
            _engine = GhostEngine()
        answer = _engine.reply(message, history)
    except Exception as exc:
        # Affiche une cause exploitable si le moteur ne peut même pas démarrer.
        print(f"[GHOST WEB ERROR] {type(exc).__name__}: {exc}")
        answer = f"Impossible de démarrer le moteur : {exc}"

    text = message.strip()
    updated_history = history + [
        {"role": "user", "content": text},
        {"role":
