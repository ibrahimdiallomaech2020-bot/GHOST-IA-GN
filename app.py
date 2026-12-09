"""Point d'entrée Render de GHOST IA."""

import os

from ghost.web import LOGO, build_app

app = build_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    app.launch(
        server_name="0.0.0.0",
        server_port=port,
        pwa=True,
        favicon_path=LOGO,
    )
