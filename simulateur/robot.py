"""Robots pompiers : profil, machine à états et types de robots."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

from .carte import Base, Carte, Case
from .chemin import AlgoPlusCourtChemin, Chemin
from .feu import Feu


class TypeRobot(Enum):
    CHENILLES = "Chenilles"
    PATTES = "Pattes"
    ROUES = "Roues"


class EtatRobot(Enum):
    AU_REPOS = "Au repos"
    EN_ROUTE = "En route"
    EN_EXTINCTION = "En extinction"
    RETOUR_BASE = "Retour base"


@dataclass(frozen=True)
class ProfilRobot:
    """Caractéristiques d'un robot, choisies par l'utilisateur (UC09)."""

    nom: str
    type: TypeRobot
    vitesseMoyenne: float   # cases par tick, sur terrain facile
    capaciteEau: float      # litres
    debitExtinction: float  # litres par tick
    icone: str = ""         # fichier image PNG

    def __post_init__(self) -> None:
        if not self.nom.strip():
            raise ValueError("Le nom du robot est obligatoire.")
        # « not > 0 » refuse aussi la valeur spéciale nan.
        for valeur, libelle in (
            (self.vitesseMoyenne, "La vitesse moyenne"),
            (self.capaciteEau, "La capacité d'eau"),
            (self.debitExtinction, "Le débit d'extinction"),
        ):
            if not 0 < valeur < float("inf"):
                raise ValueError(f"{libelle} doit être un nombre positif.")


class Robot(ABC):
    """Pompier élémentaire, piloté par sa machine à états.

    miseAJour() est appelée à chaque tick et exécute l'état courant :
    AU_REPOS -> EN_ROUTE -> EN_EXTINCTION -> RETOUR_BASE -> AU_REPOS.
    """

    def __init__(self, profil: ProfilRobot, position: Case, carte: Carte,
                 base: Base, algo: AlgoPlusCourtChemin) -> None:
        self.profil = profil
        self.carte = carte
        self.base = base
        self.algo = algo
        self.mission: Feu | None = None
        self.cheminCourant: Chemin | None = None
        self._position = position
        self._etat = EtatRobot.AU_REPOS
        self._niveauEau = 0.0
        self._tempsDisponible = 0.0  # temps de déplacement pas encore utilisé
        self._remplirReservoir()

    @property
    def etat(self) -> EtatRobot:
        return self._etat

    @property
    def position(self) -> Case:
        return self._position

    @property
    def niveauEau(self) -> float:
        return self._niveauEau

    # --- Dialogue avec le manager -------------------------------------------

    def estDisponible(self) -> bool:
        """Libre (au repos ou sur le retour) et avec de l'eau."""
        libre = self._etat in (EtatRobot.AU_REPOS, EtatRobot.RETOUR_BASE)
        return libre and self._niveauEau > 0

    def proposerMission(self, f: Feu) -> float | None:
        """Renvoie le coût du chemin jusqu'au feu, ou None si le robot refuse."""
        if not self.estDisponible():
            return None
        chemin = self._calculerChemin(f.position)
        return chemin.cout if chemin else None

    def accepterMission(self, f: Feu) -> None:
        if not self.estDisponible():
            raise RuntimeError(f"{self} n'est pas disponible.")
        self.mission = f
        self._suivreCheminVers(f.position)
        self._etat = EtatRobot.EN_ROUTE

    # --- Machine à états ----------------------------------------------------

    def miseAJour(self) -> None:
        """Fait évoluer le robot pendant un tick."""
        if self._etat is EtatRobot.EN_ROUTE:
            if self.mission.estEteint():
                self._rentrer()
            elif self._estPresDuFeu():
                self._etat = EtatRobot.EN_EXTINCTION
            else:
                self._avancer()
        elif self._etat is EtatRobot.EN_EXTINCTION:
            self._eteindre()
        elif self._etat is EtatRobot.RETOUR_BASE:
            self._avancer()
            if self._position == self.base.position:
                self._etat = EtatRobot.AU_REPOS
                self._remplirReservoir()

    def _avancer(self) -> None:
        """Suit le chemin courant, selon la vitesse et le terrain."""
        self._tempsDisponible += 1
        while not self.cheminCourant.estTermine() and not self._estPresDuFeu():
            cout = self.coutTerrain(self.cheminCourant.cases[0])
            if cout > self._tempsDisponible + 1e-9:
                return  # case trop longue à franchir : suite au prochain tick
            self._tempsDisponible -= cout
            self._position = self.cheminCourant.suivante()

    def _eteindre(self) -> None:
        """Arrose le feu, puis rentre s'il est éteint ou s'il n'y a plus d'eau."""
        quantite = min(self.profil.debitExtinction, self._niveauEau,
                       self.mission.intensite)
        self.mission.reduire(quantite)
        self._niveauEau -= quantite
        if self.mission.estEteint() or self._niveauEau == 0:
            self._rentrer()

    def _rentrer(self) -> None:
        self.mission.retirerRobot(self)
        self.mission = None
        self._suivreCheminVers(self.base.position)
        self._etat = EtatRobot.RETOUR_BASE

    def _remplirReservoir(self) -> None:
        self._niveauEau = self.profil.capaciteEau

    # --- Déplacement --------------------------------------------------------

    @abstractmethod
    def coutTerrain(self, c: Case) -> float:
        """Temps en ticks pour entrer dans la case c (dépend du type)."""

    def _calculerChemin(self, cible: Case) -> Chemin | None:
        return self.algo.calculer(self.carte, self._position, cible, self)

    def _suivreCheminVers(self, cible: Case) -> None:
        self.cheminCourant = self._calculerChemin(cible)
        self._tempsDisponible = 0.0

    def _estPresDuFeu(self) -> bool:
        """Vrai sur une case adjacente au feu, ou sur la case du feu."""
        if self.mission is None:
            return False
        cible = self.mission.position
        return (self._position == cible
                or self.carte.sontAdjacentes(self._position, cible))

    def __str__(self) -> str:
        return self.profil.nom


class RobotChenilles(Robot):
    """Lent mais régulier, avec un grand réservoir."""

    def coutTerrain(self, c: Case) -> float:
        return (1 + 2 * c.difficulte / 255) / self.profil.vitesseMoyenne


class RobotPattes(Robot):
    """Presque insensible à la difficulté du terrain."""

    def coutTerrain(self, c: Case) -> float:
        return (1 + 0.5 * c.difficulte / 255) / self.profil.vitesseMoyenne


class RobotRoues(Robot):
    """Rapide sur terrain facile, très ralenti sur terrain difficile."""

    def coutTerrain(self, c: Case) -> float:
        return (1 + 8 * c.difficulte / 255) / self.profil.vitesseMoyenne


CLASSES_ROBOT = {
    TypeRobot.CHENILLES: RobotChenilles,
    TypeRobot.PATTES: RobotPattes,
    TypeRobot.ROUES: RobotRoues,
}
