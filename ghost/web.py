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
:root {
  --g-bg:#050313; --g-purple:#7800ff; --g-blue:#075bff;
  --g-text:#f8f5ff; --g-muted:#c4b8f4;
}
html, body { background:#050313 !important; }
.gradio-container {
  width:100% !important; max-width:100% !important; min-height:100dvh !important;
  padding:0 !important; margin:0 !important; color:var(--g-text) !important;
  background:
    radial-gradient(ellipse at 100% 30%, rgba(0,68,255,.22), transparent 32%),
    radial-gradient(ellipse at 0% 55%, rgba(116,0,255,.22), transparent 38%),
    radial-gradient(ellipse at 55% 100%, rgba(70,0,180,.20), transparent 42%),
    #050313 !important;
}
.gradio-container .main { padding:0 !important; }
.ghost-chat {
  width:100% !important; max-width:none !important; min-height:100dvh !important;
  height:100dvh !important; margin:0 !important; padding:0 12px 10px !important;
  box-sizing:border-box !important; display:flex !important; flex-direction:column !important;
  gap:0 !important; background:transparent !important; border:0 !important; border-radius:0 !important;
}
.ghost-header {
  flex:0 0 auto !important; width:100% !important; align-items:center !important;
  min-height:88px !important; padding:9px 4px 12px !important; margin:0 0 8px !important;
  border-bottom:1px solid rgba(130,55,255,.55) !important;
  box-shadow:0 8px 24px -18px #8b00ff !important; gap:10px !important;
}
.ghost-brand { color:#fff !important; font-size:25px !important; font-weight:800 !important; line-height:1.1 !important; }
.ghost-subtitle { color:#c7b9ff !important; font-size:13px !important; }
.ghost-icon-btn button {
  width:48px !important; height:48px !important; min-width:48px !important;
  background:rgba(17,10,44,.88) !important; color:#fff !important;
  border:1px solid #5130a2 !important; border-radius:15px !important; font-size:23px !important;
  box-shadow:0 0 16px rgba(101,0,255,.18) !important;
}
.ghost-menu, .ghost-settings {
  flex:0 0 auto !important; background:rgba(19,12,49,.97) !important;
  border:1px solid #6730d9 !important; border-radius:18px !important; padding:12px !important;
  box-shadow:0 0 24px rgba(112,0,255,.22) !important; z-index:5 !important;
}
.ghost-menu-title, .ghost-settings h3 { color:#e4d5ff !important; }
.ghost-menu button, .ghost-settings button { border-radius:12px !important; }
#ghost-chatbot {
  flex:1 1 auto !important; min-height:0 !important; height:auto !important;
  width:100% !important; margin:0 !important; padding:4px 0 10px !important;
  border:0 !important; border-radius:0 !important; background:transparent !important;
  overflow-y:auto !important; box-shadow:none !important;
}
#ghost-chatbot .message, #ghost-chatbot .bubble {
  border-radius:22px !important; padding:13px 16px !important;
  color:#fff !important; border:1px solid rgba(150,105,255,.22) !important;
}
#ghost-chatbot .message.user, #ghost-chatbot [data-testid*="user"] {
  background:linear-gradient(115deg,#6d00ee,#3900c8) !important;
}
#ghost-chatbot .message.bot, #ghost-chatbot [data-testid*="assistant"] {
  background:rgba(35,25,76,.94) !important;
}
.ghost-chat > .wrap, .ghost-chat .form { background:transparent !important; }
.ghost-chat > .form, .ghost-chat .row:has(#ghost-message) {
  flex:0 0 auto !important; width:100% !important; margin:0 !important;
  padding:8px !important; gap:8px !important; align-items:center !important;
  border:1px solid #6324d9 !important; border-radius:30px !important;
  background:rgba(15,8,43,.97) !important;
  box-shadow:0 0 18px rgba(100,0,255,.24), inset 0 0 16px rgba(68,0,150,.12) !important;
}
#ghost-message { flex:1 1 auto !important; min-width:0 !important; }
#ghost-message textarea {
  min-height:48px !important; max-height:110px !important; padding:12px 14px !important;
  background:#100b2c !important; color:#fff !important; border:1px solid #6428d9 !important;
  border-radius:23px !important; font-size:16px !important;
}
#ghost-message textarea::placeholder { color:#bcb0e7 !important; opacity:1 !important; }
#ghost-message textarea:focus { border-color:#a34dff !important; box-shadow:0 0 0 1px #a34dff66 !important; }
#ghost-mic button, .ghost-send button {
  min-width:48px !important; width:48px !important; height:48px !important;
  border:0 !important; border-radius:50% !important; color:#fff !important;
  background:linear-gradient(135deg,#9b00ff,#4d00e8) !important;
  font-size:21px !important; box-shadow:0 0 15px rgba(116,0,255,.35) !important;
}
button.primary { background:linear-gradient(115deg,#7900ff,#075bff) !important; border:0 !important; }
.ghost-welcome { max-width:560px !important; margin:auto !important; text-align:center !important; padding:22px 18px 30px !important; }
.ghost-welcome h1 { color:#fff !important; font-size:32px !important; font-weight:750 !important; }
.ghost-welcome p { color:#c8d5f5 !important; font-size:16px !important; }
.ghost-tagline { color:#a78bfa; font-size:17px; font-weight:700; letter-spacing:2px; text-align:center; margin:12px 0 18px; }
.ghost-planet { height:125px; max-width:430px; margin:25px auto 15px; border-radius:50% 50% 0 0; background:radial-gradient(ellipse at 50% 100%,#d9eaff 0%,#589cff 8%,#5634aa 27%,#111c50 53%,transparent 72%); box-shadow:0 -8px 35px #8b5cf688; }
.ghost-start button { background:linear-gradient(100deg,#7900ff,#075bff) !important; color:white !important; border:0 !important; border-radius:16px !important; min-height:55px !important; font-size:18px !important; font-weight:bold !important; }
.ghost-auth { max-width:650px !important; margin:auto !important; padding:20px !important; background:#100b2c !important; border:1px solid #6324d9 !important; border-radius:18px !important; }
footer { display:none !important; }
.ghost-footer { display:none !important; }
@media (max-width:600px) {
 .gradio-container { overflow:hidden !important; }
 .ghost-chat { padding-left:9px !important; padding-right:9px !important; }
 .ghost-header { min-height:78px !important; }
 .ghost-brand { font-size:23px !important; }
 #ghost-chatbot { padding-left:0 !important; padding-right:0 !important; }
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

            # Barre supérieure : menu à gauche, identité Ghost au centre, paramètres à droite.
            with gr.Row(elem_classes=["ghost-header"]):
                menu_button = gr.Button(
                    "☰",
                    size="sm",
                    elem_classes=["ghost-icon-btn"],
                    scale=0,
                    min_width=48,
                )
                with gr.Column(scale=8, min_width=100, elem_classes=["ghost-brand-wrap"]):
                    gr.Markdown("**Ghost ✦**", elem_classes=["ghost-brand"])
                    gr.Markdown("Votre assistant IA intelligent", elem_classes=["ghost-subtitle"])
                settings_button = gr.Button(
                    "⚙️",
                    size="sm",
                    elem_classes=["ghost-icon-btn"],
                    scale=0,
                    min_width=48,
                )

            # Le menu contient l'historique et les actions de compte.
            with gr.Column(visible=False, elem_classes=["ghost-menu"]) as menu_panel:
                with gr.Row():
                    gr.Markdown("### Menu GHOST", elem_classes=["ghost-menu-title"])
                    close_menu_button = gr.Button("✕", size="sm", scale=0, min_width=42)
                who = gr.Markdown("")
                conv_dd = gr.Dropdown(
                    choices=[],
                    value=None,
                    label="Historique des discussions",
                    interactive=True,
                    visible=False,
                )
                with gr.Row():
                    new_button = gr.Button("＋ Nouvelle discussion", variant="primary")
                    logout_button = gr.Button(
                        "Se déconnecter",
                        size="sm",
                        visible=accounts_on,
                    )

            # Les paramètres sont accessibles depuis l'icône en haut à droite.
            with gr.Column(visible=False, elem_classes=["ghost-settings"]) as settings_panel:
                with gr.Row():
                    gr.Markdown("### ⚙️ Paramètres")
                    close_settings_button = gr.Button("✕", size="sm", scale=0, min_width=42)
                gr.Markdown(
                    "Les réglages de ton compte et de GHOST seront regroupés ici. "
                    "Pour le moment, cette section présente l'emplacement des futurs réglages."
                )
                gr.Markdown("**GHOST IA GN** · Créé en Guinée 🇬🇳")

            chatbot = gr.Chatbot(
                type="messages",
                height="calc(100dvh - 185px)",
                label="",
                elem_id="ghost-chatbot",
            )

            save_status = gr.Markdown("")

            with gr.Row(equal_height=True):
                message = gr.Textbox(
                    placeholder="Écrivez votre message...",
                    lines=1,
                    scale=5,
                    show_label=False,
                    container=True,
                    elem_id="ghost-message",
                )
                mic_button = gr.Button(
                    "🎤",
                    elem_id="ghost-mic",
                    scale=0,
                    min_width=48,
                )
                send_button = gr.Button(
                    "➤",
                    variant="primary",
                    scale=0,
                    min_width=58,
                    elem_classes=["ghost-send"],
                )

        # PIED DE PAGE
        gr.HTML(
            """
            <div class="ghost-footer">
                <strong>GHOST IA </strong> · Créé en Guinée 🇬🇳<br>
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

        menu_button.click(lambda: gr.update(visible=True), outputs=menu_panel)
        close_menu_button.click(lambda: gr.update(visible=False), outputs=menu_panel)
        settings_button.click(lambda: gr.update(visible=True), outputs=settings_panel)
        close_settings_button.click(lambda: gr.update(visible=False), outputs=settings_panel)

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
