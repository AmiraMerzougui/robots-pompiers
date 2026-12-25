"""Profils de base et situations prêtes à l'emploi."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from .robot import ProfilRobot, TypeRobot

if TYPE_CHECKING:
    from .simulateur import Simulateur

RACINE = Path(__file__).resolve().parent.parent

# Un profil habituel par type : vitesse, réservoir et débit différents.
PROFILS = {
    type.value: ProfilRobot(type.value, type, vitesse, capacite, debit, icone)
    for type, vitesse, capacite, debit, icone in (
        (TypeRobot.ROUES, 2.0, 100, 10, "icones/robot-roues.png"),
        (TypeRobot.CHENILLES, 1.0, 200, 15, "icones/robot-chenilles.png"),
        (TypeRobot.PATTES, 0.8, 60, 8, "icones/robot-pattes.png"),
    )
}


def _installer(sim: Simulateur, carte: str, robots, feux) -> None:
    sim.chargerCarte(str(RACINE / "cartes" / carte))
    for nom, type in robots:
        sim.ajouterRobot(replace(PROFILS[type], nom=nom),
                         sim.carte.base.position)
    for x, y, intensite in feux:
        sim.ajouterFeu(sim.carte.getCase(x, y), intensite)


def chargerDeuxRobotsDeuxFeux(sim: Simulateur) -> None:
    """Scénario du diagramme de séquence détaillé (2 robots, 2 feux)."""
    _installer(sim, "plaine.pgm",
               (("r1", "Roues"), ("r2", "Chenilles")),
               ((20, 9, 80), (4, 3, 50)))


def chargerDemo(sim: Simulateur) -> None:
    """Exemple affiché au démarrage : trois robots et cinq feux."""
    _installer(sim, "vallee.pgm",
               (("R1", "Roues"), ("R2", "Chenilles"), ("R3", "Pattes")),
               ((10, 6, 80), (21, 14, 120), (30, 27, 60),
                (38, 8, 150), (43, 20, 90)))
