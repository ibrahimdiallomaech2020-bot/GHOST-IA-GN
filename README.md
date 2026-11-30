# GHOST IA

Assistant généraliste créé en Guinée par Ibrahim Diallo.

## Architecture actuelle

- `app.py` : interface web Gradio.
- `ghost_core.py` : noyau de conversation.
- `requirements.txt` : dépendances Python.

Le noyau utilise un modèle hébergé par Hugging Face Inference Providers.
Le modèle par défaut est `Qwen/Qwen2.5-7B-Instruct`.

## Configuration

Définir la variable d'environnement `HF_TOKEN` avec un jeton Hugging Face autorisé.
Pour changer de modèle, définir aussi `GHOST_MODEL_ID`.

## Démarrage

```bash
pip install -r requirements.txt
python app.py
```

Render fournit automatiquement la variable `PORT`.
