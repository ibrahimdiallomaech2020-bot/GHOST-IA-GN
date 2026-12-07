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
        {"role": "assistant", "content": answer},
    ]

    dropdown = gr.update()
    warning = ""
    if session:
        try:
            if not conv_id:
                conv_id = _accounts.create_conversation(session, text)
                dropdown = gr.update(
                    choices=_accounts.list_conversations(session), value=conv_id
                )
            _accounts.save_message(session, conv_id, "user", text)
            _accounts.save_message(session, conv_id, "assistant", answer)
        except AccountError as exc:
            print(f"[GHOST SAVE ERROR] {exc}")
            warning = f"⚠️ Discussion non sauvegardée : {exc}"
    return "", updated_history, conv_id, dropdown, warning


# ---------- comptes ----------
def _show_chat(session, who, choices, show_list):
    return (
        session,                      # session
        None,                         # conversation en cours
        "",                           # message d'état de connexion
        gr.update(visible=False),     # bloc connexion
        gr.update(visible=True),      # bloc discussion
        who,                          # texte "Connecté : ..."
        gr.update(choices=choices, value=None, visible=show_list),
        [],                           # chatbot vide
        "",                           # avertissement de sauvegarde
        session,                      # session gardée dans le navigateur
    )


def _stay(status):
    return (gr.update(), gr.update(), status) + (gr.update(),) * 7


def _enter(session):
    try:
        choices = _accounts.list_conversations(session)
    except AccountError as exc:
        print(f"[GHOST LIST ERROR] {exc}")
        choices = []
    return _show_chat(session, f"Connecté : {session.get('email', '')}", choices, True)


def do_login(email, password):
    if not (email or "").strip() or not password:
        return _stay("Écris ton e-mail et ton mot de passe.")
    try:
        return _enter(_accounts.sign_in(email, password))
    except AccountError as exc:
        return _stay(str(exc))


def do_signup(email, password):
    if not (email or "").strip() or not password:
        return _stay("Écris ton e-mail et ton mot de passe.")
    try:
        return _enter(_accounts.sign_up(email, password))
    except AccountError as exc:
        return _stay(str(exc))


def do_guest():
    return _show_chat(
        None, "Mode invité : tes discussions ne sont pas sauvegardées.", [], False
    )


def do_logout():
    return (
        None, None, "",
        gr.update(visible=True), gr.update(visible=False),
        "", gr.update(choices=[], value=None), [], "",
        None,
    )


def restore(stored):
    """Reconnecte automatiquement si la session gardée dans le navigateur est encore valide."""
    if not stored or not _accounts.enabled:
        return _stay("")
    try:
        _accounts.list_conversations(stored)  # vérifie la session (renouvelle le jeton si besoin)
    except AccountError:
        return (gr.update(), gr.update(), "", gr.update(), gr.update(), "", gr.update(), gr.update(), "", None)
    return _enter(stored)


def new_chat():
    return None, [], gr.update(value=None), ""


def open_chat(conv_id, session):
    if not conv_id or not session:
        return gr.update(), gr.update(), ""
    try:
        return conv_id, _accounts.load_messages(session, conv_id), ""
    except AccountError as exc:
        return gr.update(), gr.update(), f"⚠️ {exc}"


# ---------- page ----------
def build_app():
    accounts_on = _accounts.enabled
    with gr.Blocks(title=APP_NAME) as app:
        gr.Image(
            value=LOGO, show_label=False, interactive=False, container=False,
            height=180, show_download_button=False, show_fullscreen_button=False,
        )
        gr.Markdown(f"# 👻 {APP_NAME}\n{APP_DESCRIPTION}")
        session = gr.State(None)
        conv_id = gr.State(None)
        stored = gr.BrowserState(None)  # session gardée dans le navigateur (reconnexion automatique)

        with gr.Column(visible=accounts_on) as auth_box:
            gr.Markdown("### Connexion")
            email = gr.Textbox(label="E-mail", placeholder="ton@email.com")
            password = gr.Textbox(label="Mot de passe (6 caractères minimum)", type="password")
            with gr.Row():
                login_button = gr.Button("Se connecter", variant="primary")
                signup_button = gr.Button("Créer un compte")
            guest_button = gr.Button("Continuer sans compte")
            auth_status = gr.Markdown("")

        with gr.Column(visible=not accounts_on) as chat_box:
            with gr.Row():
                who = gr.Markdown("")
                logout_button = gr.Button("Se déconnecter", size="sm", visible=accounts_on)
            with gr.Row():
                conv_dd = gr.Dropdown(
                    choices=[], value=None, label="Mes discussions",
                    interactive=True, visible=False, scale=4,
                )
                new_button = gr.Button("➕ Nouvelle discussion", size="sm", scale=1)
            chatbot = gr.Chatbot(type="messages", height=520, label="Conversation")
            save_status = gr.Markdown("")
            with gr.Row(equal_height=True):
                message = gr.Textbox(
                    placeholder="Écris ton message à GHOST IA...",
                    lines=2,
                    scale=5,
                    show_label=False,
                    container=True,
                )
                send_button = gr.Button("Envoyer", variant="primary", scale=1, min_width=110)

        screen = [session, conv_id, auth_status, auth_box, chat_box, who, conv_dd, chatbot, save_status, stored]
        login_button.click(do_login, [email, password], screen)
        signup_button.click(do_signup, [email, password], screen)
        guest_button.click(do_guest, None, screen)
        logout_button.click(do_logout, None, screen)
        app.load(restore, stored, screen)

        new_button.click(new_chat, None, [conv_id, chatbot, conv_dd, save_status])
        conv_dd.input(open_chat, [conv_dd, session], [conv_id, chatbot, save_status])

        send_inputs = [message, chatbot, session, conv_id]
        send_outputs = [message, chatbot, conv_id, conv_dd, save_status]
        send_button.click(respond, send_inputs, send_outputs)
        message.submit(respond, send_inputs, send_outputs)

    return app
