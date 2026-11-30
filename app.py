import os

import gradio as gr

from ghost_core import GhostCore


# Le noyau est initialisé au premier message, pas au démarrage du site.
ghost_core = None


def normalize_history(history):
    """Convertit l'historique Gradio en messages role/content."""
    messages = []

    for item in history or []:
        if isinstance(item, dict):
            role = item.get("role")
            content = item.get("content")

            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

        elif isinstance(item, (list, tuple)) and len(item) == 2:
            user_text, assistant_text = item

            if user_text:
                messages.append({"role": "user", "content": user_text})
            if assistant_text:
                messages.append({"role": "assistant", "content": assistant_text})

    return messages


def ghost(message, history):
    global ghost_core

    if not os.getenv("HF_TOKEN"):
        return "Configuration manquante : le jeton HF_TOKEN n'est pas défini sur l'hébergement."

    try:
        if ghost_core is None:
            ghost_core = GhostCore()

        clean_history = normalize_history(history)
        return ghost_core.answer(message, clean_history)

    except Exception as error:
        print("[GHOST APP] Erreur :", repr(error))
        return "GHOST IA rencontre un problème technique. Consulte les journaux de l'application."


app = gr.ChatInterface(
    fn=ghost,
    type="messages",
    title="👻 GHOST IA",
    description="Une intelligence artificielle généraliste créée en Guinée 🇬🇳",
)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    app.launch(
        server_name="0.0.0.0",
        server_port=port,
    )
