"""Horloge qui cadence la simulation (patron Observateur)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable

# Demande l'appel d'une fonction après un délai en secondes.
Planifier = Callable[[float, Callable[[], None]], object]


class ObservateurTick(ABC):
    """Interface des objets prévenus à chaque tick."""

    @abstractmethod
    def tick(self) -> None:
        ...


class Horloge:
    """Produit des ticks réguliers.

    L'attente est confiée à la fonction planifier reçue en paramètre
    (Tk.after dans l'interface graphique). L'horloge ne dépend donc pas de
    Tkinter, et les tests n'ont pas besoin d'attendre.
    """

    def __init__(self, periode: float, planifier: Planifier) -> None:
        self._periode = periode
        self._enMarche = False
        self._planifier = planifier
        self._tickPrevu = False
        self.abonnes: list[ObservateurTick] = []

    @property
    def periode(self) -> float:
        return self._periode

    @property
    def enMarche(self) -> bool:
        return self._enMarche

    def abonner(self, o: ObservateurTick) -> None:
        self.abonnes.append(o)

    def setPeriode(self, p: float) -> None:
        if p <= 0:
            raise ValueError("La période doit être positive.")
        self._periode = p

    def demarrer(self) -> None:
        self._enMarche = True
        self._prevoirTick()

    def arreter(self) -> None:
        self._enMarche = False

    def _prevoirTick(self) -> None:
        # Un seul tick en attente à la fois : cliquer vite sur Pause puis
        # Lancer ne doit pas faire tourner l'horloge deux fois plus vite.
        if not self._tickPrevu:
            self._tickPrevu = True
            self._planifier(self._periode, self._notifier)

    def _notifier(self) -> None:
        self._tickPrevu = False
        if not self._enMarche:
            return
        for observateur in self.abonnes:
            observateur.tick()
        if self._enMarche:
            self._prevoirTick()
