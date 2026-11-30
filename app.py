"""Interface web de GHOST IA."""

import os

import gradio as gr

from ghost_core import GhostCore


_core = None


def respond(message, history):
    """Transmet la conversation au noyau."""
    global _core

    if not os.getenv("HF_TOKEN"):
        return "Configuration incomplète : HF_TOKEN n'est pas défini dans Render."

    try:
        if _core is None:
            _core = GhostCore()
        return _core.answer(message, history)
    except Exception as exc:
        print(f"[GHOST APP] Erreur : {exc!r}")
        return "GHOST IA a rencontré une erreur au démarrage du moteur. Consulte les journaux Render."


chat = gr.ChatInterface(
    fn=respond,
    type="messages",
    title="👻 GHOST IA",
    description="Assistant intelligent généraliste créé en Guinée 🇬🇳",
    textbox=gr.Textbox(
        placeholder="Écris ton message à GHOST IA...",
        container=False,
    ),
)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    chat.launch(server_name="0.0.0.0", server_port=port)
