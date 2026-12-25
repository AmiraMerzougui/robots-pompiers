"""Classe Simulateur : point d'entrée de tous les cas d'utilisation."""
from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from .carte import Carte, Case
from .chemin import AEtoile, AlgoPlusCourtChemin
from .feu import Feu
from .horloge import Horloge, ObservateurTick, Planifier
from .journal import journal
from .manager import Manager, StrategieAffectation, StrategiePlusProche
from .robot import CLASSES_ROBOT, ProfilRobot, Robot

if TYPE_CHECKING:
    from .vue import VueSimulation

PERIODE_NORMALE = 0.4  # secondes entre deux ticks à la vitesse x1


class EtatSimulation(Enum):
    NON_INITIALISEE = "Non initialisée"
    PRETE = "Prête"
    EN_COURS = "En cours"
    EN_PAUSE = "En pause"
    TERMINEE = "Terminée"


class Simulateur(ObservateurTick):
    """Possède la carte, les robots et les feux, et réagit à chaque tick.

    Une action impossible lève une ValueError, dont le message est
    directement affiché à l'utilisateur par la vue.
    """

    def __init__(self, vue: VueSimulation, planifier: Planifier,
                 algo: AlgoPlusCourtChemin | None = None) -> None:
        self._etat = EtatSimulation.NON_INITIALISEE
        self._numeroTick = 0
        self.carte: Carte | None = None
        self.robots: list[Robot] = []
        self.feux: list[Feu] = []
        self.manager = Manager(self.robots, self.feux, StrategiePlusProche())
        self.horloge = Horloge(PERIODE_NORMALE, planifier)
        self.horloge.abonner(self)
        self.vue = vue
        self.vue.simulateur = self
        self._algo = algo or AEtoile()
        self._prochainIdFeu = 1
        # Situation de départ, à retrouver lors d'une réinitialisation.
        self._departRobots: dict[Robot, Case] = {}
        self._departFeux: dict[Feu, float] = {}

    @property
    def etat(self) -> EtatSimulation:
        return self._etat

    @property
    def numeroTick(self) -> int:
        return self._numeroTick

    # --- Préparation (UC02, UC03, UC04) --------------------------------------

    def chargerCarte(self, fichier: str) -> None:
        """Remplace la carte. Les robots et les feux précédents sont retirés."""
        carte = Carte()
        carte.chargerDepuisImage(fichier)  # si l'image est invalide, rien ne change
        self.horloge.arreter()
        self.carte = carte
        for collection in (self.robots, self.feux,
                           self._departRobots, self._departFeux):
            collection.clear()
        self._prochainIdFeu = 1
        self._numeroTick = 0
        self._etat = EtatSimulation.PRETE
        self._afficher()

    def ajouterRobot(self, profil: ProfilRobot, pos: Case) -> Robot:
        self._verifierPosition(pos)
        robot = CLASSES_ROBOT[profil.type](
            profil, pos, self.carte, self.carte.base, self._algo)
        self.robots.append(robot)
        self._departRobots[robot] = pos
        self.vue.rafraichir()
        return robot

    def supprimerRobot(self, r: Robot) -> None:
        if r.mission:
            r.mission.retirerRobot(r)  # le feu sera proposé à un autre robot
        self.robots.remove(r)
        del self._departRobots[r]
        self.vue.rafraichir()

    def ajouterFeu(self, pos: Case, intensite: float) -> Feu:
        self._verifierPosition(pos)
        if pos == self.carte.base.position:
            raise ValueError("Impossible de placer un feu sur la base.")
        if any(f.position == pos for f in self.feux):
            raise ValueError("Il y a déjà un feu sur cette case.")
        feu = Feu(self._prochainIdFeu, pos, intensite)
        self._prochainIdFeu += 1
        self.feux.append(feu)
        self._departFeux[feu] = feu.intensite
        self.vue.rafraichir()
        return feu

    def supprimerFeu(self, f: Feu) -> None:
        f.reduire(f.intensite)  # feu éteint : les robots en mission rentrent
        self.feux.remove(f)
        del self._departFeux[f]
        self.vue.rafraichir()

    # --- Pilotage (UC01, UC05 à UC08) ----------------------------------------

    def lancer(self) -> None:
        """Démarre la simulation, ou la reprend après une pause."""
        if self._etat is EtatSimulation.NON_INITIALISEE:
            raise ValueError("Chargez d'abord une carte.")
        if self._etat is EtatSimulation.TERMINEE:
            raise ValueError("La simulation est terminée : réinitialisez-la "
                             "avant de la relancer.")
        if not self.robots or self.tousFeuxEteints():
            raise ValueError("Il faut au moins un robot et un feu actif.")
        self._etat = EtatSimulation.EN_COURS
        self.horloge.demarrer()
        self.vue.rafraichir()

    def mettreEnPause(self) -> None:
        if self._etat is EtatSimulation.EN_COURS:
            self.horloge.arreter()
            self._etat = EtatSimulation.EN_PAUSE
            self.vue.rafraichir()

    def arreter(self) -> None:
        if self._etat in (EtatSimulation.EN_COURS, EtatSimulation.EN_PAUSE):
            self._terminer()

    def reinitialiser(self) -> None:
        """Remet les robots et les feux dans leur situation de départ."""
        if self._etat is EtatSimulation.NON_INITIALISEE:
            return
        self.horloge.arreter()
        robots = [(r.profil, pos) for r, pos in self._departRobots.items()]
        feux = [(f.position, i) for f, i in self._departFeux.items()]
        for collection in (self.robots, self.feux,
                           self._departRobots, self._departFeux):
            collection.clear()
        self._prochainIdFeu = 1
        self._numeroTick = 0
        self._etat = EtatSimulation.PRETE
        for profil, pos in robots:
            self.ajouterRobot(profil, pos)
        for pos, intensite in feux:
            self.ajouterFeu(pos, intensite)
        self._afficher()

    def modifierVitesse(self, facteur: float) -> None:
        """facteur = 2 : deux fois plus de ticks par seconde."""
        if facteur <= 0:
            raise ValueError("Le facteur de vitesse doit être positif.")
        self.horloge.setPeriode(PERIODE_NORMALE / facteur)

    def choisirStrategie(self, s: StrategieAffectation) -> None:
        self.manager.setStrategie(s)

    # --- Déroulement ----------------------------------------------------------

    def tick(self) -> None:
        """Un pas : le manager attribue les feux, puis les robots évoluent."""
        self._numeroTick += 1
        self.manager.attribuerFeux()
        for robot in self.robots:
            avant = robot.etat
            robot.miseAJour()
            if robot.etat is not avant:
                journal.info("%s : %s", robot, robot.etat.value.lower())
        self.vue.rafraichir()
        if self.tousFeuxEteints():
            self._terminer()

    def tousFeuxEteints(self) -> bool:
        return all(f.estEteint() for f in self.feux)

    def _terminer(self) -> None:
        self.horloge.arreter()
        self._etat = EtatSimulation.TERMINEE
        self.vue.rafraichir()
        self.vue.afficherFin(self._statistiques())

    def _statistiques(self) -> str:
        eteints = sum(f.estEteint() for f in self.feux)
        return (f"Durée : {self._numeroTick} ticks\n"
                f"Feux éteints : {eteints} sur {len(self.feux)}\n"
                f"Robots engagés : {len(self.robots)}")

    def _afficher(self) -> None:
        self.vue.afficher(self.carte, self.robots, self.feux)

    def _verifierPosition(self, pos: Case) -> None:
        if self.carte is None:
            raise ValueError("Chargez d'abord une carte.")
        if not self.carte.estAccessible(pos):
            raise ValueError("Cette case est un obstacle, ou aucun chemin "
                             "ne la relie à la base.")
