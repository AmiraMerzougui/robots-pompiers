"""Vue sans fenêtre : écrit le déroulement de la simulation dans le terminal."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from .carte import Carte
from .feu import Feu
from .journal import JournalVers, journal
from .robot import Robot

if TYPE_CHECKING:
    from .simulateur import Simulateur


class VueConsole:
    """Mêmes méthodes que VueSimulation : le simulateur ne voit pas la différence."""

    def __init__(self) -> None:
        self.simulateur: Simulateur | None = None
        journal.setLevel(logging.DEBUG)
        journal.addHandler(JournalVers(self._ecrire))

    def _ecrire(self, message: str) -> None:
        print(f"[tick {self.simulateur.numeroTick:>3}] {message}")

    def afficher(self, carte: Carte, robots: list[Robot],
                 feux: list[Feu]) -> None:
        print(f"Carte de {carte.largeur} x {carte.hauteur} cases")

    def rafraichir(self) -> None:
        pass  # le journal décrit déjà chaque changement

    def afficherFin(self, stats: str) -> None:
        print(f"\nSimulation terminée\n{stats}")
