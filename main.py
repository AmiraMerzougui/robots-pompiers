"""Point d'entrée du simulateur de robots pompiers.

    python main.py                 interface graphique, avec un exemple
    python main.py --console       scénario 2 robots / 2 feux dans le terminal
    python main.py --algo dijkstra Dijkstra à la place de A*
"""
from __future__ import annotations

import argparse
from collections import deque

from simulateur.chemin import AEtoile, AlgoPlusCourtChemin, Dijkstra
from simulateur.scenarios import chargerDemo, chargerDeuxRobotsDeuxFeux
from simulateur.simulateur import Simulateur
from simulateur.vue_console import VueConsole

ALGORITHMES = {"astar": AEtoile, "dijkstra": Dijkstra}


def lancerInterface(algo: AlgoPlusCourtChemin) -> None:
    try:
        import tkinter as tk
    except ModuleNotFoundError:
        raise SystemExit(
            "Tkinter n'est pas installé (Ubuntu : sudo apt install python3-tk)."
            "\nLe mode console fonctionne sans : python main.py --console"
        ) from None
    from simulateur.vue import VueSimulation

    racine = tk.Tk()
    vue = VueSimulation(racine)
    simulateur = Simulateur(
        vue, algo=algo,
        planifier=lambda delai, rappel: racine.after(int(delai * 1000), rappel))
    chargerDemo(simulateur)
    vue.curseur.set(1)
    racine.mainloop()


def lancerConsole(algo: AlgoPlusCourtChemin) -> None:
    # Les ticks sont exécutés à la suite, sans attendre.
    rappels: deque = deque()
    simulateur = Simulateur(
        VueConsole(), algo=algo,
        planifier=lambda delai, rappel: rappels.append(rappel))
    chargerDeuxRobotsDeuxFeux(simulateur)
    simulateur.lancer()
    while rappels:
        rappels.popleft()()


if __name__ == "__main__":
    analyseur = argparse.ArgumentParser(
        description="Simulateur de robots pompiers")
    analyseur.add_argument("--console", action="store_true",
                           help="scénario 2 robots / 2 feux dans le terminal")
    analyseur.add_argument("--algo", choices=ALGORITHMES, default="astar",
                           help="algorithme de plus court chemin")
    options = analyseur.parse_args()
    lancer = lancerConsole if options.console else lancerInterface
    lancer(ALGORITHMES[options.algo]())
