**[:gb: English](README.md)** · **:fr: Français**

# Foundation Logger Client

Client bureautique Python + PySide6 pour consulter et contrôler les logs des
applications du [framework Foundation](https://github.com/pierre-quelin/Foundation). Le premier cas d'utilisation cible l'application template [Sample](https://github.com/pierre-quelin/Sample).

## Installation et lancement

Python 3.10 ou supérieur est requis.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python -m logger_client
```

Après installation, l'application peut aussi être lancée avec :

```sh
logger-client
```

Sous Windows, activer l'environnement avec `.venv\Scripts\activate` puis
exécuter `python -m logger_client` ou `logger-client`.

## Connexion live

Le client se connecte au port de traces saisi et au port de commandes suivant.
Le port de traces par défaut est 8023. Les commandes et traces utilisent un
transport TCP texte UTF-8 ; chaque réponse de commande se termine par une ligne
seule `.`.

La console suit les nouvelles traces tant que la vue est en bas. Faites défiler
vers le haut pour parcourir l'historique sans être ramené en bas ; revenez en
bas pour reprendre le suivi. Il n'y a pas de bouton de défilement automatique.
Seul le nom du niveau reconnu est coloré ; le reste de la ligne reste dans la
couleur normale du texte. Le filtre de modules permet d'en sélectionner
plusieurs à la fois. Le panneau de droite regroupe les filtres locaux de modules
et de niveaux ainsi que les réglages de niveau envoyés au logger distant ; la
recherche permet de retrouver un module dans une longue liste.

Le contrôle distant n'est pas authentifié et les échanges ne sont pas chiffrés.
N'activez le serveur logger que sur des réseaux de confiance.

### Lancer le faux serveur de test

Depuis la racine du dépôt, dans un terminal :

```sh
PYTHONPATH=src:tests .venv/bin/python -m fake_foundation_server
```

Le serveur affiche les ports choisis. Saisissez `127.0.0.1` et le port de traces
dans le client ; il émet alors des traces d'exemple chaque seconde. Le canal
commandes accepte `gll`, `sll <module> <niveau>` et `help`. `Ctrl+C` arrête le
serveur. Les niveaux de log configurés sont simulés : `Off` arrête les traces du
module concerné, et les niveaux seuils filtrent les traces moins prioritaires.
Ce faux serveur est réservé au développement et n'est pas installé avec
l'application.

## Licence

Ce projet est distribué sous licence [MIT](LICENSE), identique à
Statemachine Designer.
