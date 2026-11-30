"""Interface web Gradio de GHOST IA."""

import gradio as gr

from ghost.config import APP_DESCRIPTION, APP_NAME
from ghost.engine import GhostEngine

_engine = None


def respond(message, history):
    global _engine
    history = history or []
    if not isinstance(message, str) or not message.strip():
        return "", history

    try:
        if _engine is None:
            _engine = GhostEngine()
        answer = _engine.reply(message, history)
    except Exception as exc:
        # Affiche une cause exploitable si le moteur ne peut même pas démarrer.
        print(f"[GHOST WEB ERROR] {type(exc).__name__}: {exc}")
        answer = f"Impossible de démarrer le moteur : {exc}"

    updated_history = history + [
        {"role": "user", "content": message.strip()},
        {"role": "assistant", "content": answer},
    ]
    return "", updated_history


def build_app():
    with gr.Blocks(title=APP_NAME) as app:
        gr.Markdown(f"# 👻 {APP_NAME}\n{APP_DESCRIPTION}")
        chatbot = gr.Chatbot(type="messages", height=520, label="Conversation")
        with gr.Row(equal_height=True):
            message = gr.Textbox(
                placeholder="Écris ton message à GHOST IA...",
                lines=2,
                scale=5,
                show_label=False,
                container=True,
            )
            send_button = gr.Button("Envoyer", variant="primary", scale=1, min_width=110)

        send_button.click(
            fn=respond,
            inputs=[message, chatbot],
            outputs=[message, chatbot],
        )
        message.submit(
            fn=respond,
            inputs=[message, chatbot],
            outputs=[message, chatbot],
        )

    return app
