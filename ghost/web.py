"""Interface web Gradio de GHOST IA."""

import gradio as gr

from ghost.config import APP_DESCRIPTION, APP_NAME
from ghost.engine import GhostEngine

_engine = None


def respond(message, history):
    global _engine
    try:
        if _engine is None:
            _engine = GhostEngine()
        return _engine.reply(message, history)
    except Exception as exc:
        print(f"[GHOST WEB] {exc!r}")
        return "GHOST IA ne peut pas démarrer son moteur. Vérifie la configuration HF_TOKEN."


def build_app():
    return gr.ChatInterface(
        fn=respond,
        type="messages",
        title=f"👻 {APP_NAME}",
        description=APP_DESCRIPTION,
        submit_btn="Envoyer",
        textbox=gr.Textbox(
            placeholder="Écris ton message à GHOST IA...",
            lines=2,
            container=False,
        ),
    )
