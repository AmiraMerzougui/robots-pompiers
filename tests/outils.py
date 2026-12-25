"""Petits outils partagés par les tests."""
from collections import deque

from simulateur.carte import Carte
from simulateur.robot import CLASSES_ROBOT, ProfilRobot, TypeRobot
from simulateur.chemin import AEtoile
from simulateur.simulateur import Simulateur


class FausseVue:
    """Vue minimale qui retient seulement le message de fin."""

    def __init__(self):
        self.simulateur = None
        self.fin = None

    def afficher(self, carte, robots, feux):
        pass

    def rafraichir(self):
        pass

    def afficherFin(self, stats):
        self.fin = stats


def creerCarte(*lignes):
    """'.' : facile, '~' : difficile, '#' : obstacle."""
    niveaux = {".": 255, "~": 55, "#": 0}
    carte = Carte()
    carte._construire([[niveaux[c] for c in ligne] for ligne in lignes])
    return carte


def creerProfil(type=TypeRobot.ROUES, vitesse=1, eau=100, debit=10, nom="R"):
    return ProfilRobot(nom, type, vitesse, eau, debit)


def creerRobot(carte, position=None, algo=None, **profil):
    profil = creerProfil(**profil)
    return CLASSES_ROBOT[profil.type](
        profil, position or carte.base.position, carte, carte.base,
        algo or AEtoile())


def creerSimulateur():
    """Simulateur dont les ticks sont déclenchés par derouler()."""
    rappels = deque()
    sim = Simulateur(FausseVue(), lambda delai, rappel: rappels.append(rappel))
    return sim, rappels


def derouler(rappels, maximum=5000):
    """Exécute les ticks prévus. Renvoie le nombre de rappels exécutés."""
    nombre = 0
    while rappels and nombre < maximum:
        rappels.popleft()()
        nombre += 1
    return nombre
