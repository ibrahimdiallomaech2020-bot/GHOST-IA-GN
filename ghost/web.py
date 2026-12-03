"""Interface web Gradio de GHOST IA avec historique local des discussions."""

import gradio as gr

from ghost.config import APP_DESCRIPTION, APP_NAME
from ghost.engine import GhostEngine

_engine = None


def respond(message, history):
    """Répond au message en tenant compte de l'historique fourni par Gradio."""
    global _engine

    if not isinstance(message, str) or not message.strip():
        return "Écris un message pour commencer."

    try:
        if _engine is None:
            _engine = GhostEngine()
        return _engine.reply(message, history or [])
    except Exception as exc:
        # La cause technique est conservée dans les logs Render, sans exposer
        # de secret ni de détail interne à l'utilisateur.
        print(f"[GHOST WEB ERROR] {type(exc).__name__}: {exc}")
        return "GHOST IA rencontre un problème technique. Réessaie dans quelques instants."


def build_app():
    """Construit l'interface avec sauvegarde de l'historique dans le navigateur."""
    return gr.ChatInterface(
        fn=respond,
        title=APP_NAME,
        description=APP_DESCRIPTION,
        chatbot=gr.Chatbot(type="messages", height=520, label="Conversation"),
        textbox=gr.Textbox(
            placeholder="Écris ton message à GHOST IA...",
            lines=2,
            show_label=False,
            container=True,
        ),
        submit_btn="Envoyer",
        save_history=True,
        flagging_mode="never",
    )
