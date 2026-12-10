"""Interface web de GHOST IA avec accueil, comptes et discussions sauvegardées."""

import os
from datetime import datetime, timezone

import gradio as gr

from ghost.accounts import AccountError, Accounts
from ghost.config import APP_DESCRIPTION, APP_NAME
from ghost.engine import GhostEngine


_engine = None
_accounts = Accounts()

# Limites de messages par jour (modifiables dans Render, sans toucher au code).
# GHOST_DAILY_LIMIT : par compte. GHOST_GUEST_LIMIT : total pour tous les invités.
def _int_env(name, default):
    try:
        return max(1, int(os.getenv(name, "").strip()))
    except ValueError:
        return default


DAILY_LIMIT = _int_env("GHOST_DAILY_LIMIT", 30)
GUEST_LIMIT = _int_env("GHOST_GUEST_LIMIT", 20)
_guest_count = {"day": "", "n": 0}


def _guest_allowed():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if _guest_count["day"] != today:
        _guest_count["day"] = today
        _guest_count["n"] = 0
    if _guest_count["n"] >= GUEST_LIMIT:
        return False
    _guest_count["n"] += 1
    return True

# Logo actuel : ne pas modifier ce fichier.
LOGO = "file_00000000569c81f4b03ae3e30b4075fa.png"


THINKING = "💭 Ghost est en train de réfléchir…"


def respond(message, history, session, conv_id):
    global _engine

    history = history or []

    if not isinstance(message, str) or not message.strip():
        yield gr.update(), gr.update(), gr.update(), gr.update(), gr.update()
        return

    # Limite quotidienne : protège le quota Gemini partagé par tout le monde.
    if session:
        try:
            if _accounts.count_user_messages_today(session) >= DAILY_LIMIT:
                yield (
                    message, history, conv_id, gr.update(),
                    f"⚠️ Tu as atteint ta limite de {DAILY_LIMIT} messages aujourd'hui. Reviens demain.",
                )
                return
        except AccountError as exc:
            # Si le compteur échoue, on ne bloque pas l'utilisateur.
            print(f"[GHOST LIMIT ERROR] {exc}")
    elif not _guest_allowed():
        yield (
            message, history, conv_id, gr.update(),
            "⚠️ La limite des invités est atteinte aujourd'hui. Crée un compte ou reviens demain.",
        )
        return

    # 1) Le message part tout de suite et Ghost montre qu'il réfléchit.
    text = message.strip()
    asked = history + [{"role": "user", "content": text}]
    yield (
        gr.update(value="", interactive=False),
        asked + [{"role": "assistant", "content": THINKING}],
        conv_id,
        gr.update(),
        "",
    )

    try:
        if _engine is None:
            _engine = GhostEngine()
        answer = _engine.reply(message, history)
    except Exception as exc:
        print(f"[GHOST WEB ERROR] {type(exc).__name__}: {exc}")
        answer = f"Impossible de démarrer le moteur : {exc}"

    # 2) La réponse remplace « en train de réfléchir ».
    updated_history = asked + [{"role": "assistant", "content": answer}]
    yield gr.update(), updated_history, conv_id, gr.update(), ""

    dropdown = gr.update()
    warning = ""

    if session:
        try:
            if not conv_id:
                conv_id = _accounts.create_conversation(session, "Discussion en cours")

            _accounts.save_message(session, conv_id, "user", text)
            _accounts.save_message(session, conv_id, "assistant", answer)

            # Tant que le titre est provisoire, GHOST cherche le vrai sujet.
            try:
                current_title = _accounts.get_conversation_title(session, conv_id)
                if current_title == "Discussion en cours" and _engine is not None:
                    smart_title = _engine.generate_title(updated_history)
                    if smart_title:
                        _accounts.update_conversation_title(session, conv_id, smart_title)
                dropdown = gr.update(
                    choices=_accounts.list_conversations(session),
                    value=conv_id,
                )
            except Exception as title_exc:
                # Un échec de titre ne doit jamais empêcher la sauvegarde des messages.
                print(f"[GHOST TITLE SAVE ERROR] {type(title_exc).__name__}: {title_exc}")

        except AccountError as exc:
            print(f"[GHOST SAVE ERROR] {exc}")
            warning = f"⚠️ Discussion non sauvegardée : {exc}"
        except Exception as exc:
            print(f"[GHOST SAVE ERROR] {type(exc).__name__}: {exc}")
            warning = "⚠️ Discussion non sauvegardée."

    # 3) On peut de nouveau écrire.
    yield gr.update(value="", interactive=True), updated_history, conv_id, dropdown, warning


def _show_chat(session, who, choices, show_list):
    return (
        session,
        None,
        "",
        gr.update(visible=False),  # Accueil
        gr.update(visible=False),  # Connexion
        gr.update(visible=True),   # Discussion
        who,
        gr.update(choices=choices, value=None, visible=show_list),
        [],
        "",
        session,
    )


def _stay(status):
    return (
        gr.update(),
        gr.update(),
        status,
        gr.update(),
        gr.update(),
        gr.update(),
        gr.update(),
        gr.update(),
        gr.update(),
        gr.update(),
        gr.update(),
    )


def _enter(session):
    try:
        choices = _accounts.list_conversations(session)
    except AccountError as exc:
        print(f"[GHOST LIST ERROR] {exc}")
        choices = []

    return _show_chat(
        session,
        f"Connecté : {session.get('email', '')}",
        choices,
        True,
    )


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
        None,
        "Mode invité : tes discussions ne sont pas sauvegardées.",
        [],
        False,
    )


def do_logout():
    return (
        None,
        None,
        "",
        gr.update(visible=True),
        gr.update(visible=False),
        gr.update(visible=False),
        "",
        gr.update(choices=[], value=None),
        [],
        "",
        None,
    )


def restore(stored):
    if not stored or not _accounts.enabled:
        return _stay("")

    try:
        _accounts.list_conversations(stored)
    except AccountError:
        return _stay("")

    return _enter(stored)


def new_chat():
    return None, [], gr.update(value=None), ""


def open_chat(conv_id, session):
    if not conv_id or not session:
        return gr.update(), gr.update(), ""

    try:
        return (
            conv_id,
            _accounts.load_messages(session, conv_id),
            "",
        )
    except AccountError as exc:
        return gr.update(), gr.update(), f"⚠️ {exc}"


def show_next_screen(accounts_on):
    if accounts_on:
        return (
            gr.update(visible=False),
            gr.update(visible=True),
            gr.update(visible=False),
        )

    return (
        gr.update(visible=False),
        gr.update(visible=False),
        gr.update(visible=True),
    )


CSS = """
.gradio-container {
    background:
        radial-gradient(ellipse at 50% 30%, #17275a 0%, #090f27 45%, #040713 100%) !important;
    color: #ffffff !important;
}

.ghost-welcome {
    max-width: 560px !important;
    margin: auto !important;
    text-align: center !important;
    padding: 22px 18px 30px !important;
}

.ghost-welcome h1 {
    color: #ffffff !important;
    font-size: 32px !important;
    font-weight: 750 !important;
    text-align: center !important;
}

.ghost-welcome p {
    color: #c8d5f5 !important;
    font-size: 16px !important;
    text-align: center !important;
}

.ghost-tagline {
    color: #8ebcff;
    font-size: 17px;
    font-weight: 700;
    letter-spacing: 2px;
    text-align: center;
    margin-top: 12px;
    margin-bottom: 18px;
}

.ghost-planet {
    height: 125px;
    max-width: 430px;
    margin: 25px auto 15px;
    border-radius: 50% 50% 0 0;
    background:
        radial-gradient(ellipse at 50% 100%, #d9eaff 0%, #589cff 8%, #263e9b 27%, #111c50 53%, transparent 72%);
    box-shadow: 0 -8px 35px #428cff88;
}

.ghost-start button {
    background: linear-gradient(100deg, #1976ff, #783bff) !important;
    color: white !important;
    border: none !important;
    border-radius: 16px !important;
    min-height: 55px !important;
    font-size: 18px !important;
    font-weight: bold !important;
}

.ghost-auth {
    max-width: 650px !important;
    margin: auto !important;
    padding: 20px !important;
    background: #101a35 !important;
    border: 1px solid #283b68 !important;
    border-radius: 18px !important;
}

/* Discussion en plein écran : plus de cadre ni de grandes marges. */
.gradio-container {
    max-width: 100% !important;
    padding-left: 4px !important;
    padding-right: 4px !important;
}

.ghost-chat {
    max-width: 100% !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 4px !important;
    background: transparent !important;
    border: none !important;
    border-radius: 0 !important;
}

button.primary {
    background: linear-gradient(100deg, #1976ff, #783bff) !important;
    border: none !important;
}

/* Pied de page : on cache celui de Gradio et on affiche celui de GHOST. */
footer {
    display: none !important;
}

.ghost-footer {
    text-align: center;
    color: #9eb4df;
    font-size: 13px;
    line-height: 1.6;
    padding: 8px 0 12px;
}
"""


# Bouton micro : la reconnaissance vocale se fait dans le navigateur du téléphone.
MIC_JS = """
() => {
    const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Speech) {
        alert("Le micro n'est pas disponible sur ce navigateur. Essaie avec Chrome.");
        return;
    }
    if (window.ghostMic) { window.ghostMic.stop(); return; }

    const box = document.querySelector("#ghost-message textarea");
    const button = document.querySelector("#ghost-mic");
    if (!box || box.disabled) return;

    const mic = new Speech();
    mic.lang = "fr-FR";
    mic.interimResults = true;
    mic.continuous = false;
    const before = box.value.trim();

    const write = (text) => {
        const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set;
        setter.call(box, text);
        box.dispatchEvent(new Event("input", { bubbles: true }));
    };

    mic.onresult = (event) => {
        const said = Array.from(event.results).map((r) => r[0].transcript).join("");
        write((before ? before + " " : "") + said);
    };
    mic.onerror = (event) => {
        if (event.error === "not-allowed") alert("Autorise le micro pour ce site, puis réessaie.");
        else if (event.error !== "no-speech" && event.error !== "aborted")
            alert("Le micro a échoué (" + event.error + ").");
    };
    mic.onend = () => {
        window.ghostMic = null;
        if (button) button.textContent = "🎤";
    };

    window.ghostMic = mic;
    if (button) button.textContent = "⏹️";
    mic.start();
}
"""


def build_app():
    accounts_on = _accounts.enabled

    with gr.Blocks(
        title=APP_NAME,
        css=CSS,
        theme=gr.themes.Soft(
            primary_hue="blue",
            secondary_hue="indigo",
            neutral_hue="slate",
        ),
    ) as app:

        session = gr.State(None)
        conv_id = gr.State(None)
        stored = gr.BrowserState(
            None,
            storage_key="ghost_session",
            secret=os.getenv("GHOST_SESSION_SECRET"),
        )

        # ÉCRAN D'ACCUEIL
        with gr.Column(
            visible=True,
            elem_classes=["ghost-welcome"],
        ) as welcome_box:

            gr.Image(
                value=LOGO,
                show_label=False,
                interactive=False,
                container=False,
                height=180,
                show_download_button=False,
                show_fullscreen_button=False,
            )

            gr.HTML(
                """
                <div class="ghost-tagline">
                    EXPLOREZ. APPRENEZ. AVANCEZ.
                </div>
                <div class="ghost-planet"></div>
                """
            )

            gr.Markdown(
                """
                # Bienvenue sur Ghost !

                Votre assistant intelligent, toujours avec vous.
                """
            )

            start_button = gr.Button(
                "Commencer →",
                variant="primary",
                size="lg",
                elem_classes=["ghost-start"],
            )

            gr.Markdown(
                "<center><span style='color:#9eb4df'>En savoir plus</span></center>"
            )

        # ÉCRAN DE CONNEXION
        with gr.Column(
            visible=False,
            elem_classes=["ghost-auth"],
        ) as auth_box:

            gr.Markdown(f"# Bienvenue sur {APP_NAME}")
            gr.Markdown("Connecte-toi ou crée ton compte pour continuer.")

            email = gr.Textbox(
                label="E-mail",
                placeholder="ton@email.com",
            )

            password = gr.Textbox(
                label="Mot de passe",
                type="password",
            )

            with gr.Row():
                login_button = gr.Button(
                    "Se connecter",
                    variant="primary",
                )
                signup_button = gr.Button("Créer un compte")

            guest_button = gr.Button("Continuer sans compte")
            auth_status = gr.Markdown("")

        # ÉCRAN DE DISCUSSION
        with gr.Column(
            visible=False,
            elem_classes=["ghost-chat"],
        ) as chat_box:

            with gr.Row():
                who = gr.Markdown("")
                logout_button = gr.Button(
                    "Se déconnecter",
                    size="sm",
                    visible=accounts_on,
                )

            with gr.Row():
                conv_dd = gr.Dropdown(
                    choices=[],
                    value=None,
                    label="Mes discussions",
                    interactive=True,
                    visible=False,
                    scale=4,
                )

                new_button = gr.Button(
                    "➕ Nouvelle discussion",
                    size="sm",
                    scale=1,
                )

            chatbot = gr.Chatbot(
                type="messages",
                height="72vh",
                label="Conversation",
            )

            save_status = gr.Markdown("")

            with gr.Row(equal_height=True):
                message = gr.Textbox(
                    placeholder="Écris ton message à GHOST IA...",
                    lines=2,
                    scale=5,
                    show_label=False,
                    container=True,
                    elem_id="ghost-message",
                )

                mic_button = gr.Button(
                    "🎤",
                    elem_id="ghost-mic",
                    scale=0,
                    min_width=60,
                )

                send_button = gr.Button(
                    "Envoyer",
                    variant="primary",
                    scale=1,
                    min_width=110,
                )

        # PIED DE PAGE
        gr.HTML(
            """
            <div class="ghost-footer">
                <strong>GHOST IA GN</strong> · Créé en Guinée 🇬🇳<br>
                Ghost peut se tromper : vérifie les informations importantes.
            </div>
            """
        )

        # Sorties communes des fonctions de connexion
        screen = [
            session,
            conv_id,
            auth_status,
            welcome_box,
            auth_box,
            chat_box,
            who,
            conv_dd,
            chatbot,
            save_status,
            stored,
        ]

        start_button.click(
            lambda: show_next_screen(accounts_on),
            outputs=[welcome_box, auth_box, chat_box],
        )

        login_button.click(
            do_login,
            inputs=[email, password],
            outputs=screen,
        )

        signup_button.click(
            do_signup,
            inputs=[email, password],
            outputs=screen,
        )

        guest_button.click(
            do_guest,
            outputs=screen,
        )

        logout_button.click(
            do_logout,
            outputs=screen,
        )

        app.load(
            restore,
            inputs=stored,
            outputs=screen,
        )

        new_button.click(
            new_chat,
            outputs=[conv_id, chatbot, conv_dd, save_status],
        )

        conv_dd.input(
            open_chat,
            inputs=[conv_dd, session],
            outputs=[conv_id, chatbot, save_status],
        )

        mic_button.click(None, js=MIC_JS)

        send_inputs = [message, chatbot, session, conv_id]

        send_outputs = [
            message,
            chatbot,
            conv_id,
            conv_dd,
            save_status,
        ]

        send_button.click(
            respond,
            inputs=send_inputs,
            outputs=send_outputs,
            show_progress="hidden",
        )

        message.submit(
            respond,
            inputs=send_inputs,
            outputs=send_outputs,
            show_progress="hidden",
        )

    return app
