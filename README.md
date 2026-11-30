# GHOST IA 🇬🇳

Assistant d'intelligence artificielle généraliste créé par Ibrahim Diallo.

## Structure

```text
GHOST-IA-GN/
├── app.py
├── ghost/
│   ├── __init__.py
│   ├── config.py
│   ├── engine.py
│   └── web.py
├── tests/
│   └── test_config.py
├── .gitignore
├── .python-version
├── requirements.txt
└── README.md
```

## Rôle des modules

- `app.py` : point d'entrée utilisé par Render.
- `ghost/config.py` : configuration générale, modèle et paramètres.
- `ghost/engine.py` : connexion au modèle et génération des réponses.
- `ghost/web.py` : interface de conversation.
- `tests/` : premiers tests automatiques.

## Configuration Render

Ajouter la variable secrète `HF_TOKEN` dans les variables d'environnement du service.
Le jeton Hugging Face doit autoriser **Make calls to Inference Providers**.
Le modèle par défaut est `meta-llama/Llama-3.1-8B-Instruct`, appelé via le routage automatique des fournisseurs Hugging Face.
La variable facultative `GHOST_MODEL_ID` permet de sélectionner un autre modèle compatible avec les Inference Providers.

## Commandes Render

Build command : `pip install -r requirements.txt`

Start command : `python app.py`

Cette architecture utilise un modèle hébergé par un fournisseur externe ; GHOST IA ne possède pas encore de modèle entraîné par lui-même.
