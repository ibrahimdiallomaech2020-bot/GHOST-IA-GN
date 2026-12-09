"""
GHOST — module du tableau de bord administratif.

Ce module prépare l'interface d'administration sans modifier ghost/web.py.
Les chiffres affichés viennent obligatoirement de get_stats() : aucune statistique
fictive n'est ajoutée.

Intégration prévue :
    from ghost.admin import build_admin_panel

    with gr.Blocks() as admin_app:
        build_admin_panel(
            gr,
            get_stats=ma_fonction_de_statistiques,
            get_activity=ma_fonction_d_activite,
        )

Contrat de get_stats() :
{
    "users_total": 0,
    "users_active": 0,
    "signups_today": 0,
    "signups_week": 0,
    "conversations_total": 0,
    "messages_total": 0,
    "errors_total": 0,
    "system_status": "En ligne",
    "engine_name": "Nom réel du moteur",
}

Contrat de get_activity() : liste de dictionnaires {"label": "...", "time": "..."}.

Important : protéger l'accès administrateur côté serveur avant de rendre cette
interface accessible. Ce fichier ne remplace pas l'authentification.
"""

from __future__ import annotations

from html import escape
from typing import Any, Callable, Dict, List, Optional


StatsProvider = Callable[[], Dict[str, Any]]
ActivityProvider = Callable[[], List[Dict[str, Any]]]


CSS = """
.ghost-admin { color:#f4f5ff; font-family:Arial,sans-serif; }
.ghost-admin .sub { color:#aeb5d0; font-size:13px; }
.ghost-admin .stats {
  display:grid; grid-template-columns:repeat(4,minmax(0,1fr));
  gap:12px; margin:16px 0;
}
.ghost-admin .stat {
  background:linear-gradient(145deg,#11152b,#090d1d);
  border:1px solid #29345c; border-radius:14px; padding:16px;
  min-height:92px;
}
.ghost-admin .stat .label { color:#b8c0df; font-size:13px; }
.ghost-admin .stat .value { color:#fff; font-size:27px; font-weight:700; margin-top:9px; }
.ghost-admin .stat .hint { color:#8f9bc4; font-size:11px; margin-top:5px; }
.ghost-admin .section {
  background:#0b1021; border:1px solid #29345c; border-radius:14px;
  padding:16px; margin:12px 0;
}
.ghost-admin .pill {
  display:inline-block; padding:5px 10px; border-radius:20px;
  background:#102d27; color:#4be0a1; font-size:12px;
}
.ghost-admin .activity {
  display:flex; justify-content:space-between; gap:12px;
  border-bottom:1px solid #202945; padding:10px 0; font-size:13px;
}
.ghost-admin .activity:last-child { border-bottom:0; }
.ghost-admin .muted { color:#9da8c9; }
@media(max-width:760px) {
  .ghost-admin .stats { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .ghost-admin .stat .value { font-size:22px; }
}
"""


def _number(stats: Dict[str, Any], key: str) -> str:
    value = stats.get(key)
    if value is None:
        return "—"
    try:
        return f"{int(value):,}".replace(",", " ")
    except (TypeError, ValueError):
        return escape(str(value))


def _card(label: str, value: str, hint: str = "") -> str:
    return (
        '<div class="stat">'
        f'<div class="label">{escape(label)}</div>'
        f'<div class="value">{value}</div>'
        f'<div class="hint">{escape(hint)}</div>'
        '</div>'
    )


def _dashboard_html(stats: Dict[str, Any], activity: List[Dict[str, Any]]) -> str:
    status = escape(str(stats.get("system_status") or "État inconnu"))
    engine = escape(str(stats.get("engine_name") or "Moteur non renseigné"))
    status_html = f'<span class="pill">{status}</span>'

    cards = [
        _card("Utilisateurs inscrits", _number(stats, "users_total"), "Total enregistré"),
        _card("Utilisateurs actifs", _number(stats, "users_active"), "Selon la définition de votre base"),
        _card("Inscriptions aujourd'hui", _number(stats, "signups_today"), "Aujourd'hui"),
        _card("Inscriptions cette semaine", _number(stats, "signups_week"), "Cette semaine"),
        _card("Conversations", _number(stats, "conversations_total"), "Total enregistré"),
        _card("Messages", _number(stats, "messages_total"), "Total enregistré"),
        _card("Erreurs détectées", _number(stats, "errors_total"), "À connecter au journal d'erreurs"),
        _card("Moteur IA", engine, "Moteur réellement configuré"),
    ]

    if activity:
        rows = []
        for item in activity[:8]:
            label = escape(str(item.get("label") or "Activité"))
            when = escape(str(item.get("time") or ""))
            rows.append(
                '<div class="activity">'
                f'<span>{label}</span><span class="muted">{when}</span>'
                '</div>'
            )
        activity_html = "".join(rows)
    else:
        activity_html = '<p class="muted">Aucune activité fournie par la base pour le moment.</p>'

    return f"""
    <div class="ghost-admin">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
        <div>
          <div style="font-size:25px;font-weight:800;letter-spacing:.5px">GHOST ADMIN</div>
          <div class="sub">Tableau de bord d'administration</div>
        </div>
        <div>{status_html}</div>
      </div>
      <div class="stats">{''.join(cards)}</div>
      <div class="section">
        <div style="font-size:16px;font-weight:700;margin-bottom:8px">Activité récente</div>
        {activity_html}
      </div>
      <div class="sub">Les tirets indiquent des données qui ne sont pas encore connectées.
      Aucun chiffre de démonstration n'est présenté comme une donnée réelle.</div>
    </div>
    """


def build_admin_panel(
    gr: Any,
    get_stats: Optional[StatsProvider] = None,
    get_activity: Optional[ActivityProvider] = None,
) -> None:
    """Ajoute le panneau dans un gr.Blocks existant."""
    def refresh() -> str:
        stats = get_stats() if get_stats else {}
        activity = get_activity() if get_activity else []
        if not isinstance(stats, dict):
            stats = {}
        if not isinstance(activity, list):
            activity = []
        return _dashboard_html(stats, activity)

    gr.HTML(f"<style>{CSS}</style>")
    with gr.Column():
        output = gr.HTML(refresh())
        gr.Button("Actualiser les statistiques", variant="primary").click(
            fn=refresh,
            inputs=None,
            outputs=output,
        )
