# GHOST IA 🇬🇳

Assistant d'intelligence artificielle généraliste créé par Ibrahim Diallo.

## Fichiers

- `app.py` : interface de discussion web.
- `ghost_core.py` : noyau qui communique avec le modèle IA.
- `requirements.txt` : bibliothèques Python.
- `.python-version` : version Python utilisée sur Render.

## Configuration

Créer la variable d'environnement `HF_TOKEN` dans Render avec un jeton Hugging Face valide.

Le modèle par défaut est `Qwen/Qwen3-4B-Instruct-2507`.
Pour le remplacer, définir la variable `GHOST_MODEL_ID`.

## Démarrage

```bash
pip install -r requirements.txt
python app.py
```

Cette première version est un assistant connecté à un modèle hébergé. Elle ne contient pas encore d'entraînement de modèle propriétaire, de recherche web, de mémoire persistante, de voix ou de génération d'images.
