"""Application web de GHOST IA."""

import os

import gradio as gr

from ghost_core import GhostCore


_core = None


def respond(message, history):
    """Relie l'interface Gradio au noyau conversationnel."""
    global _core

    if not os.getenv("HF_TOKEN"):
        return "Configuration incomplète : le jeton HF_TOKEN est absent."

    try:
        if _core is None:
            _core = GhostCore()
        return _core.answer(message, history)
    except Exception as exc:
        print(f"[GHOST APP] Erreur : {exc!r}")
        return "GHOST IA rencontre un problème technique. Consulte les journaux Render."


demo = gr.ChatInterface(
    fn=respond,
    title="👻 GHOST IA",
    description="Une intelligence artificielle généraliste créée en Guinée 🇬🇳",
    textbox=gr.Textbox(
        placeholder="Écris ton message à GHOST IA...",
        container=False,
    ),
)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    demo.launch(server_name="0.0.0.0", server_port=port)
