"""Comptes et sauvegarde des discussions de GHOST IA (Supabase, via requests)."""

import os
from datetime import datetime, timezone
from typing import Any

import requests

TIMEOUT = 20


class AccountError(Exception):
    """Erreur lisible, déjà écrite en français pour l'utilisateur."""


def _friendly_error(response: requests.Response) -> str:
    try:
        data = response.json()
    except Exception:
        data = {}
    code = str(data.get("error_code") or data.get("code") or "")
    text = str(data.get("msg") or data.get("message") or data.get("error_description") or "")
    low = text.lower()
    if code == "invalid_credentials" or "invalid login" in low:
        return "E-mail ou mot de passe incorrect."
    if code == "user_already_exists" or "already registered" in low:
        return "Cette adresse e-mail a déjà un compte. Utilise « Se connecter »."
    if code == "weak_password" or "password should be" in low:
        return "Mot de passe trop faible : mets au moins 6 caractères."
    if code in ("validation_failed", "email_address_invalid") or ("invalid" in low and "email" in low):
        return "Adresse e-mail invalide."
    if code == "over_email_send_rate_limit" or response.status_code == 429:
        return "Trop de demandes. Réessaie dans quelques minutes."
    if code == "email_not_confirmed":
        return "E-mail pas encore confirmé."
    if response.status_code >= 500:
        return "Supabase est momentanément indisponible. Réessaie."
    return f"La demande a échoué (HTTP {response.status_code})."


class Accounts:
    """Parle à Supabase : inscription, connexion, discussions, messages."""

    def __init__(self) -> None:
        self.url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
        self.key = (os.getenv("SUPABASE_KEY") or "").strip()

    @property
    def enabled(self) -> bool:
        return bool(self.url and self.key)

    # ---------- comptes ----------
    def _auth_post(self, path: str, payload: dict) -> dict:
        try:
            response = requests.post(
                f"{self.url}/auth/v1/{path}",
                headers={"apikey": self.key, "Content-Type": "application/json"},
                json=payload,
                timeout=TIMEOUT,
            )
        except requests.RequestException:
            raise AccountError("Connexion à Supabase impossible. Réessaie.")
        if response.status_code != 200:
            raise AccountError(_friendly_error(response))
        return response.json()

    @staticmethod
    def _session_from(data: dict) -> dict:
        user = data.get("user") or {}
        return {
            "access_token": data["access_token"],
            "refresh_token": data.get("refresh_token", ""),
            "user_id": user.get("id", ""),
            "email": user.get("email", ""),
        }

    def sign_up(self, email: str, password: str) -> dict:
        data = self._auth_post("signup", {"email": email.strip(), "password": password})
        if "access_token" not in data:
            raise AccountError("Compte créé, mais l'e-mail doit être confirmé avant de se connecter.")
        return self._session_from(data)

    def sign_in(self, email: str, password: str) -> dict:
        data = self._auth_post(
            "token?grant_type=password", {"email": email.strip(), "password": password}
        )
        return self._session_from(data)

    def _refresh(self, session: dict) -> None:
        data = self._auth_post(
            "token?grant_type=refresh_token", {"refresh_token": session.get("refresh_token", "")}
        )
        session.update(self._session_from(data))

    # ---------- données ----------
    def _rest(self, session: dict, method: str, table: str, params=None, body=None) -> Any:
        """Appelle la base avec le jeton de l'utilisateur ; renouvelle le jeton si besoin."""
        for attempt in (1, 2):
            try:
                response = requests.request(
                    method,
                    f"{self.url}/rest/v1/{table}",
                    headers={
                        "apikey": self.key,
                        "Authorization": f"Bearer {session['access_token']}",
                        "Content-Type": "application/json",
                        "Prefer": "return=representation",
                    },
                    params=params,
                    json=body,
                    timeout=TIMEOUT,
                )
            except requests.RequestException:
                raise AccountError("Connexion à la base impossible.")
            if response.status_code == 401 and attempt == 1 and session.get("refresh_token"):
                self._refresh(session)
                continue
            if response.status_code == 401:
                raise AccountError("Session expirée. Reconnecte-toi.")
            if response.status_code >= 300:
                raise AccountError(_friendly_error(response))
            return response.json() if response.content else []
        raise AccountError("Session expirée. Reconnecte-toi.")

    def list_conversations(self, session: dict, limit: int = 30) -> list[tuple[str, str]]:
        rows = self._rest(
            session, "GET", "conversations",
            params={"select": "id,title", "order": "created_at.desc", "limit": str(limit)},
        )
        return [(str(r.get("title") or "Discussion"), str(r["id"])) for r in rows]

    def create_conversation(self, session: dict, title: str) -> str:
        title = " ".join(title.split())[:60] or "Nouvelle discussion"
        rows = self._rest(session, "POST", "conversations", body={"title": title})
        return str(rows[0]["id"])

    def get_conversation_title(self, session: dict, conversation_id: str) -> str:
        rows = self._rest(
            session, "GET", "conversations",
            params={"select": "title", "id": f"eq.{conversation_id}", "limit": "1"},
        )
        return str(rows[0].get("title") or "") if rows else ""

    def update_conversation_title(
        self, session: dict, conversation_id: str, title: str
    ) -> None:
        title = " ".join(title.split())[:60]
        if not title:
            return
        self._rest(
            session, "PATCH", "conversations",
            params={"id": f"eq.{conversation_id}"},
            body={"title": title},
        )

    def load_messages(self, session: dict, conversation_id: str) -> list[dict]:
        rows = self._rest(
            session, "GET", "messages",
            params={
                "select": "role,content",
                "conversation_id": f"eq.{conversation_id}",
                "order": "id.asc",
            },
        )
        return [{"role": r["role"], "content": r["content"]} for r in rows]

    def save_message(self, session: dict, conversation_id: str, role: str, content: str) -> None:
        self._rest(
            session, "POST", "messages",
            body={"conversation_id": conversation_id, "role": role, "content": content},
        )

    def count_user_messages_today(self, session: dict) -> int:
        """Nombre de messages envoyés par cet utilisateur depuis minuit (heure UTC)."""
        start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        rows = self._rest(
            session, "GET", "messages",
            params={
                "select": "id",
                "role": "eq.user",
                "created_at": f"gte.{start.isoformat()}",
                "limit": "1000",
            },
        )
        return len(rows)
