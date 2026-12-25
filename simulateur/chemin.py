"""Calcul du plus court chemin : Chemin, AlgoPlusCourtChemin, Dijkstra, A*."""
from __future__ import annotations

import heapq
from abc import ABC, abstractmethod
from collections import deque
from typing import TYPE_CHECKING

from .carte import Carte, Case

if TYPE_CHECKING:
    from .robot import Robot


class Chemin:
    """Suite ordonnée des cases à parcourir (sans la case de départ)."""

    def __init__(self, cases: list[Case], cout: float) -> None:
        self.cases = deque(cases)
        self._cout = cout

    @property
    def cout(self) -> float:
        """Durée totale du trajet, en ticks."""
        return self._cout

    def suivante(self) -> Case:
        """Retire la prochaine case du chemin et la renvoie."""
        return self.cases.popleft()

    def estTermine(self) -> bool:
        return not self.cases


class AlgoPlusCourtChemin(ABC):
    """Interface commune aux algorithmes de recherche (patron Stratégie)."""

    @abstractmethod
    def calculer(self, carte: Carte, depart: Case, arrivee: Case,
                 robot: Robot) -> Chemin | None:
        """Renvoie le chemin le moins coûteux, ou None s'il n'y en a pas."""


class Dijkstra(AlgoPlusCourtChemin):
    """Explore les cases par coût croissant depuis le départ."""

    def calculer(self, carte: Carte, depart: Case, arrivee: Case,
                 robot: Robot) -> Chemin | None:
        return _rechercher(carte, depart, arrivee, robot, lambda case: 0.0)


class AEtoile(AlgoPlusCourtChemin):
    """Dijkstra guidé par une estimation du coût restant."""

    def calculer(self, carte: Carte, depart: Case, arrivee: Case,
                 robot: Robot) -> Chemin | None:
        # Une case coûte au moins 1 / vitesse. L'estimation ne dépasse donc
        # jamais le coût réel, ce qui garantit un chemin optimal.
        coutMinimal = 1 / robot.profil.vitesseMoyenne

        def estimation(case: Case) -> float:
            distance = abs(case.x - arrivee.x) + abs(case.y - arrivee.y)
            return distance * coutMinimal

        return _rechercher(carte, depart, arrivee, robot, estimation)


def _rechercher(carte, depart, arrivee, robot, estimation) -> Chemin | None:
    """Boucle commune à Dijkstra (estimation nulle) et à A*."""
    couts = {depart: 0.0}
    precedente: dict[Case, Case] = {}
    # Le numéro d'ordre évite de comparer deux cases en cas d'égalité.
    file = [(estimation(depart), 0, depart)]
    ordre = 0
    traitees = set()
    while file:
        _, _, case = heapq.heappop(file)
        if case == arrivee:
            return _reconstruire(precedente, depart, arrivee, couts[arrivee])
        if case in traitees:
            continue
        traitees.add(case)
        for voisine in carte.voisins(case):
            cout = couts[case] + robot.coutTerrain(voisine)
            if cout < couts.get(voisine, float("inf")):
                couts[voisine] = cout
                precedente[voisine] = case
                ordre += 1
                heapq.heappush(file, (cout + estimation(voisine), ordre, voisine))
    return None


def _reconstruire(precedente, depart, arrivee, cout) -> Chemin:
    cases = []
    case = arrivee
    while case != depart:
        cases.append(case)
        case = precedente[case]
    cases.reverse()
    return Chemin(cases, cout)
