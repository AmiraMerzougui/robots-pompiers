"""Affectation des feux aux robots : Manager, Proposition et stratégies."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from .feu import Feu
from .journal import journal
from .robot import Robot


@dataclass(frozen=True)
class Proposition:
    """Réponse positive d'un robot : il peut atteindre le feu pour ce coût."""

    robot: Robot
    feu: Feu
    cout: float


class StrategieAffectation(ABC):
    """Interface des stratégies de répartition (patron Stratégie)."""

    @abstractmethod
    def affecter(self, props: list[Proposition]) -> list[Proposition]:
        """Choisit les propositions retenues, au plus une par robot."""


class StrategiePlusProche(StrategieAffectation):
    """Pour chaque feu, retient le robot libre le plus proche."""

    def affecter(self, props: list[Proposition]) -> list[Proposition]:
        retenues: list[Proposition] = []
        occupes: set[Robot] = set()
        # dict.fromkeys enlève les doublons en gardant l'ordre des feux.
        for feu in dict.fromkeys(p.feu for p in props):
            candidates = [p for p in props
                          if p.feu is feu and p.robot not in occupes]
            if candidates:
                # En cas d'égalité, min garde la première : choix arbitraire.
                choix = min(candidates, key=lambda p: p.cout)
                retenues.append(choix)
                occupes.add(choix.robot)
        return retenues


class StrategieMultiRobots(StrategieAffectation):
    """Un robot par feu, puis les robots restants viennent en renfort."""

    def affecter(self, props: list[Proposition]) -> list[Proposition]:
        retenues = StrategiePlusProche().affecter(props)
        occupes = {p.robot for p in retenues}
        for robot in dict.fromkeys(p.robot for p in props):
            if robot in occupes:
                continue

            def priorite(p: Proposition) -> tuple[int, float]:
                # D'abord les feux qui ont le moins de robots, puis les proches.
                return sum(r.feu is p.feu for r in retenues), p.cout

            retenues.append(min((p for p in props if p.robot is robot),
                                key=priorite))
        return retenues


class Manager:
    """Centralise la décision : quel robot va éteindre quel feu."""

    def __init__(self, robots: list[Robot], feux: list[Feu],
                 strategie: StrategieAffectation) -> None:
        # Ce sont les listes du simulateur elles-mêmes, pas des copies :
        # le manager voit donc les ajouts et les suppressions.
        self.robots = robots
        self.feux = feux
        self.strategie = strategie

    def setStrategie(self, s: StrategieAffectation) -> None:
        self.strategie = s

    def attribuerFeux(self) -> None:
        """Protocole : proposer les feux, comparer les coûts, affecter."""
        feux = self._feuxNonAffectes()
        if not feux:
            return
        propositions = self._collecterPropositions(feux)
        for p in self.strategie.affecter(propositions):
            p.robot.accepterMission(p.feu)
            p.feu.ajouterRobot(p.robot)
            journal.info("%s part vers %s (coût %.1f)", p.robot, p.feu, p.cout)

    def _feuxNonAffectes(self) -> list[Feu]:
        return [f for f in self.feux if f.estActif() and not f.estAffecte()]

    def _collecterPropositions(self, feux: list[Feu]) -> list[Proposition]:
        propositions = []
        for feu in feux:
            for robot in self.robots:
                cout = robot.proposerMission(feu)
                if cout is None:
                    journal.debug("proposerMission(%s) : %s refuse", feu, robot)
                else:
                    journal.debug("proposerMission(%s) : %s répond %.1f",
                                  feu, robot, cout)
                    propositions.append(Proposition(robot, feu, cout))
        return propositions
