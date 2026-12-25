# Simulateur de robots pompiers

Mini-projet UML, ENSEEIHT. Auteurs : Amira MERZOUGUI - Souheib KHELIL

Ce prototype Python simule une équipe de robots pompiers sur une carte. À chaque
tick d'horloge, un manager propose les incendies aux robots, compare leurs
réponses et répartit les missions. Les robots se déplacent, éteignent les feux,
puis rentrent remplir leur réservoir.

![Simulation en cours](captures/simulation.png)

## Lancer le programme

Il faut Python 3 et Tkinter, fourni avec Python sous Windows. Aucune autre
installation n'est nécessaire. L'interface a été testée avec Python 3.12, le mode
console et les tests avec Python 3.11 à 3.13.

```bash
python main.py
```

Un exemple avec 3 robots et 5 feux est déjà chargé : cliquez sur **Lancer**.

| Commande | Effet |
|---|---|
| `python main.py` | Interface graphique |
| `python main.py --console` | Scénario 2 robots / 2 feux du diagramme de séquence, dans le terminal |
| `python main.py --algo dijkstra` | Dijkstra à la place de A* |
| `python -m unittest` | Lance les tests |

- Si Tkinter manque : `sudo apt install python3-tk` sous Ubuntu,
  `brew install python-tk` sous macOS avec Homebrew.
- Les cartes au format PGM sont lues directement. Pour ouvrir une image PNG ou
  JPEG : `pip install pillow`.

## Utiliser l'interface

1. **Fichier > Ouvrir une carte** : plus un pixel est sombre, plus la case est
   difficile. Les cases presque noires sont des obstacles, affichés en bleu.
   Le dossier `cartes/` contient des exemples.
2. **Robots > Ajouter** et **Incendies > Ajouter** : un feu se place en cliquant
   sur la carte. Un robot part de la base ou de la case choisie.
3. **Lancer**, **Pause**, **Arrêter**, **Réinitialiser**. La vitesse et la
   stratégie peuvent changer pendant la simulation.

La couleur d'un robot donne son état : gris au repos, bleu en route, orange en
extinction, vert sur le retour. La jauge bleue indique l'eau restante.

## Ce que le prototype couvre

| Cas d'utilisation | État | Remarque |
|---|---|---|
| UC01 Exécuter et visualiser une simulation | Fait | |
| UC02 Gérer les robots | Fait | Un robot se place à l'ajout. Pour le déplacer, il faut le supprimer et l'ajouter de nouveau |
| UC03 Gérer les incendies | Fait | Même remarque |
| UC04 Charger une carte | Fait | Image en niveaux de gris |
| UC05 Mettre en pause / arrêter | Fait | |
| UC06 Réinitialiser | Fait | Retour à la situation de départ |
| UC07 Accélérer / ralentir | Fait | De x 0,5 à x 10 |
| UC08 Choisir la stratégie | Fait | « Plus proche » ou « Multi-robots » |
| UC09 Définir le profil d'un robot | Fait | Nom, type, vitesse, réservoir, débit, icône |

Limites connues :

- plusieurs robots peuvent se trouver sur la même case ;
- un robot peut traverser la case d'un feu qui n'est pas le sien ;
- les feux ne se propagent pas ;
- la stratégie « Multi-robots » envoie des renforts au moment de l'affectation,
  mais pas vers un feu déjà pris en charge ;
- les profils créés ne sont pas enregistrés à la fermeture ;
- les drones du sujet ne sont pas simulés : les feux sont placés par
  l'utilisateur.

## Du modèle UML au code

Le modèle UML est rendu séparément sur Moodle. Les noms des classes et des
méthodes sont les mêmes dans le code, volontairement, même si la convention
Python préfère `ajouter_robot` à `ajouterRobot`. Un membre privé ou protégé
commence par `_`.

| Fichier | Classes du diagramme |
|---|---|
| `simulateur/simulateur.py` | `Simulateur`, `EtatSimulation` |
| `simulateur/horloge.py` | `Horloge`, `ObservateurTick` |
| `simulateur/manager.py` | `Manager`, `Proposition`, `StrategieAffectation`, `StrategiePlusProche`, `StrategieMultiRobots` |
| `simulateur/robot.py` | `Robot`, `RobotChenilles`, `RobotPattes`, `RobotRoues`, `ProfilRobot`, `TypeRobot`, `EtatRobot` |
| `simulateur/feu.py` | `Feu`, `EtatFeu` |
| `simulateur/carte.py` | `Carte`, `Case`, `Base` |
| `simulateur/chemin.py` | `Chemin`, `AlgoPlusCourtChemin`, `Dijkstra`, `AEtoile` |
| `simulateur/vue.py` | `VueSimulation` |

Le code contient aussi quelques éléments absents du diagramme, car ce sont des
détails de réalisation : `VueConsole`, les boîtes de dialogue, le journal,
`Carte.estAccessible` et des méthodes privées.

Patrons de conception utilisés :

- **Observateur** : `Horloge` prévient ses `ObservateurTick` à chaque tick ;
- **Stratégie** : `StrategieAffectation` et `AlgoPlusCourtChemin` ont chacune
  deux réalisations interchangeables.

## Hypothèses

- Le coût d'un chemin est sa **durée en ticks**. Le robot « le plus proche » est
  donc celui qui arrive le premier, selon sa vitesse et le terrain.
- Chaque type réagit différemment au terrain : les roues sont rapides sur
  terrain facile et très ralenties ailleurs, les pattes y sont presque
  insensibles, les chenilles sont entre les deux.
- L'intensité d'un feu est la quantité d'eau, en litres, nécessaire pour
  l'éteindre. Un feu puissant prend donc plus de temps.
- Un robot refuse une mission s'il est occupé ou si son réservoir est vide. Un
  feu quitté faute d'eau est proposé de nouveau au tick suivant.
- La simulation s'arrête dès que tous les feux sont éteints, sans attendre le
  retour des robots, comme dans le diagramme de séquence.
- Les déplacements se font dans quatre directions. Une image de plus de 60
  pixels de côté est réduite : une case représente alors plusieurs pixels.
