"""Incendies à éteindre."""
from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from .carte import Case

if TYPE_CHECKING:
    from .robot import Robot


class EtatFeu(Enum):
    ACTIF = "Actif"
    ETEINT = "Éteint"


class Feu:
    def __init__(self, id: int, position: Case, intensite: float) -> None:
        if intensite <= 0:
            raise ValueError("L'intensité d'un feu doit être positive.")
        self._id = id
        self._position = position
        self._intensite = float(intensite)
        self._etat = EtatFeu.ACTIF
        self.robotsAffectes: list[Robot] = []

    @property
    def id(self) -> int:
        return self._id

    @property
    def position(self) -> Case:
        return self._position

    @property
    def intensite(self) -> float:
        return self._intensite

    @property
    def etat(self) -> EtatFeu:
        return self._etat

    def reduire(self, quantite: float) -> None:
        """Diminue l'intensité. Le feu s'éteint quand elle atteint zéro."""
        self._intensite = max(0.0, self._intensite - quantite)
        if self._intensite == 0:
            self._etat = EtatFeu.ETEINT

    def estEteint(self) -> bool:
        return self._etat is EtatFeu.ETEINT

    def estActif(self) -> bool:
        return self._etat is EtatFeu.ACTIF

    def estAffecte(self) -> bool:
        return bool(self.robotsAffectes)

    def ajouterRobot(self, r: Robot) -> None:
        if r not in self.robotsAffectes:
            self.robotsAffectes.append(r)

    def retirerRobot(self, r: Robot) -> None:
        if r in self.robotsAffectes:
            self.robotsAffectes.remove(r)

    def __str__(self) -> str:
        return f"F{self._id}"
