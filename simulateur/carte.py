"""Carte du terrain : classes Case, Base et Carte du diagramme de classes."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

# Difficulté à partir de laquelle une case est un obstacle (eau, falaise...).
SEUIL_OBSTACLE = 235
# Au-delà de cette taille, l'image est réduite : une case = plusieurs pixels.
TAILLE_MAX = 60


@dataclass(frozen=True)
class Case:
    """Case de la carte. difficulte : 0 (pixel blanc, facile) à 255 (noir)."""

    x: int
    y: int
    difficulte: int = 0

    def estPraticable(self) -> bool:
        return self.difficulte < SEUIL_OBSTACLE


@dataclass(frozen=True)
class Base:
    """Base unique : départ des robots et remplissage des réservoirs."""

    position: Case


class Carte:
    """Grille de cases construite à partir d'une image en niveaux de gris."""

    def __init__(self) -> None:
        self._largeur = 0
        self._hauteur = 0
        self.cases: list[Case] = []
        self.base: Base | None = None
        self._zoneAccessible: set[Case] = set()

    @property
    def largeur(self) -> int:
        return self._largeur

    @property
    def hauteur(self) -> int:
        return self._hauteur

    def chargerDepuisImage(self, fichier: str) -> None:
        """Lit une image : plus le pixel est sombre, plus le terrain est dur."""
        self._construire(_reduire(_lireNiveauxDeGris(fichier)))

    def getCase(self, x: int, y: int) -> Case:
        if not (0 <= x < self._largeur and 0 <= y < self._hauteur):
            raise ValueError(f"La case ({x}, {y}) est en dehors de la carte.")
        return self.cases[y * self._largeur + x]

    def voisins(self, c: Case) -> list[Case]:
        """Cases praticables au nord, au sud, à l'ouest et à l'est de c."""
        resultat = []
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            x, y = c.x + dx, c.y + dy
            if 0 <= x < self._largeur and 0 <= y < self._hauteur:
                voisine = self.getCase(x, y)
                if voisine.estPraticable():
                    resultat.append(voisine)
        return resultat

    def sontAdjacentes(self, a: Case, b: Case) -> bool:
        return abs(a.x - b.x) + abs(a.y - b.y) == 1

    def estAccessible(self, c: Case) -> bool:
        """Vrai s'il existe un chemin entre la base et la case c."""
        return c in self._zoneAccessible

    def _construire(self, gris: list[list[int]]) -> None:
        """Crée les cases, puis place la base."""
        self._hauteur, self._largeur = len(gris), len(gris[0])
        self.cases = [
            Case(x, y, 255 - niveau)
            for y, ligne in enumerate(gris)
            for x, niveau in enumerate(ligne)
        ]
        # La base est posée au plus près du coin bas-gauche, dans la plus
        # grande zone d'un seul tenant : elle n'est donc jamais isolée.
        self._zoneAccessible = self._plusGrandeZone()
        if not self._zoneAccessible:
            raise ValueError("Cette carte ne contient aucune case praticable.")
        self.base = Base(min(
            self._zoneAccessible,
            key=lambda c: (c.x + (self._hauteur - 1 - c.y), c.x),
        ))

    def _plusGrandeZone(self) -> set[Case]:
        restantes = {c for c in self.cases if c.estPraticable()}
        meilleure: set[Case] = set()
        while restantes:
            depart = restantes.pop()
            zone, aVisiter = {depart}, deque([depart])
            while aVisiter:
                for voisine in self.voisins(aVisiter.popleft()):
                    if voisine not in zone:
                        zone.add(voisine)
                        aVisiter.append(voisine)
            restantes -= zone
            if len(zone) > len(meilleure):
                meilleure = zone
        return meilleure


# --- Lecture des images ----------------------------------------------------

def _lireNiveauxDeGris(fichier: str) -> list[list[int]]:
    """Renvoie les lignes de pixels de l'image, de 0 (noir) à 255 (blanc)."""
    with open(fichier, "rb") as flux:
        donnees = flux.read()
    if donnees[:2] in (b"P2", b"P5"):
        return _lirePGM(donnees)
    try:
        from PIL import Image
    except ImportError:
        raise ValueError(
            "Le format PGM est lu directement. Pour les images PNG ou JPEG, "
            "installez Pillow : pip install pillow"
        ) from None
    try:
        with Image.open(fichier) as image:
            # Un pixel transparent est considéré comme blanc.
            image = image.convert("RGBA")
            fond = Image.new("RGBA", image.size, "white")
            image = Image.alpha_composite(fond, image).convert("L")
            image.thumbnail((TAILLE_MAX, TAILLE_MAX), Image.Resampling.BOX)
            largeur, hauteur = image.size
            pixels = image.tobytes()
    except OSError:
        raise ValueError("Ce fichier n'est pas une image lisible.") from None
    return [list(pixels[y * largeur:(y + 1) * largeur]) for y in range(hauteur)]


def _lirePGM(donnees: bytes) -> list[list[int]]:
    """Lit une image PGM, texte (P2) ou binaire (P5)."""
    entete: list[bytes] = []
    position = 0
    try:
        while len(entete) < 4:
            while donnees[position:position + 1].isspace():
                position += 1
            if donnees[position:position + 1] == b"#":
                position = donnees.index(b"\n", position)
                continue
            debut = position
            while not donnees[position:position + 1].isspace():
                if position >= len(donnees):
                    raise ValueError
                position += 1
            entete.append(donnees[debut:position])
        largeur, hauteur, maximum = (int(mot) for mot in entete[1:])
        if largeur < 1 or hauteur < 1 or not 1 <= maximum <= 255:
            raise ValueError
        if entete[0] == b"P5":
            pixels = list(donnees[position + 1:])
        else:
            pixels = [int(mot) for mot in donnees[position:].split()]
        if len(pixels) < largeur * hauteur:
            raise ValueError
    except ValueError:
        raise ValueError("Le fichier PGM est invalide ou incomplet.") from None
    return [
        [min(255, p * 255 // maximum)
         for p in pixels[y * largeur:(y + 1) * largeur]]
        for y in range(hauteur)
    ]


def _reduire(gris: list[list[int]]) -> list[list[int]]:
    """Réduit une grande image en faisant la moyenne par blocs de pixels."""
    hauteur, largeur = len(gris), len(gris[0])
    pas = -(-max(hauteur, largeur) // TAILLE_MAX)  # division arrondie au-dessus
    if pas == 1:
        return gris
    resultat = []
    for y in range(0, hauteur, pas):
        ligne = []
        for x in range(0, largeur, pas):
            bloc = [p for rangee in gris[y:y + pas] for p in rangee[x:x + pas]]
            ligne.append(sum(bloc) // len(bloc))
        resultat.append(ligne)
    return resultat
