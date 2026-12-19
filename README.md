# Moroccan Used Cars AI

Le juste prix d'une voiture d'occasion au Maroc : estimation du prix, vérification d'annonces et chatbot
qui comprend le français, la darija (lettres latines) et l'arabe. Projet étudiant, sans API payante.

**Essayer en ligne : https://mohamed66677.github.io/moroccan-used-cars-ai/**

La version en ligne n'a pas de serveur : le même chatbot Python tourne dans le navigateur du visiteur
(Pyodide, dossier `web/`). Le premier chargement prend une dizaine de secondes. 

## Lancer le site sur son ordinateur

```bash
pip install -r requirements.txt
python -m uvicorn app:app --port 8000
```

Puis ouvrir http://127.0.0.1:8000 — ou avec Docker : `docker build -t muc . && docker run -p 7860:7860 muc`

## Résultats mesurés

| Partie | Résultat |
|---|---|
| Prix (XGBoost) | erreur moyenne 15 353 DH, R² 0,83, erreur médiane 7 % |
| Intentions du chatbot | 96 % sur 100 messages jamais vus à l'entraînement |
| Émotions | 81 % sur 64 phrases nouvelles |

Les phrases de test ont été écrites par l'équipe : ce n'est pas une évaluation indépendante.

## Contenu

- `app.py`, `static/` : site (FastAPI, HTML/CSS/JS, Three.js)
- `car_price.py`, `models/` : modèle de prix
- `chatbot/` : intentions, entités, émotions, conversation, outils
- `notebooks/` : nettoyage, modèles, chatbot
- `train_intents.py`, `train_emotions.py`, `test_chatbot.py`, `test_darija.py` : entraînement et tests
- `web/` : version en ligne (`python web/build.py` la construit, `python web/test_site.py` la teste)
- `blender/grand_taxi.py` : modèle 3D du grand taxi

Le chatbot répond dans la langue du visiteur : français, darija en lettres latines ou en lettres arabes.
Les phrases en darija sont écrites à la main (`chatbot/darija.py`) : aucun modèle de langage ne peut changer un prix.

## Crédits

- Données : MUCars-2024, Mendeley Data, DOI 10.17632/vjrbcb2rrt.2, CC BY 4.0 (nettoyées et filtrées pour ce projet)
- Modèle 3D de la mosquée Hassan II (`static/models/hassan_ii.glb`) : modèle d'un tiers fourni sans nom d'auteur ni licence ;
  auteur à créditer, retrait sur demande. Il n'est pas couvert par ce projet.
- Pyodide (MPL 2.0), chargé depuis jsDelivr ; Three.js (MIT) ; polices Inter Tight, IBM Plex et Aref Ruqaa (OFL)

Conseil indicatif, pas une garantie : faites toujours inspecter la voiture et vérifier les papiers.
