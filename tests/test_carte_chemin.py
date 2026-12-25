import random
import tempfile
import unittest
from pathlib import Path

from simulateur.carte import TAILLE_MAX, Carte
from simulateur.chemin import AEtoile, Dijkstra
from simulateur.robot import TypeRobot
from simulateur.scenarios import RACINE
from tests.outils import creerCarte, creerRobot


class TestCarte(unittest.TestCase):
    def test_niveau_de_gris_donne_la_difficulte(self):
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier, "carte.pgm")
            fichier.write_text("P2\n# commentaire\n2 1\n255\n255 100\n")
            carte = Carte()
            carte.chargerDepuisImage(str(fichier))
        self.assertEqual([c.difficulte for c in carte.cases], [0, 155])

    def test_image_pgm_incomplete_refusee(self):
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier, "carte.pgm")
            fichier.write_bytes(b"P5\n10 10\n255\nabc")
            with self.assertRaises(ValueError):
                Carte().chargerDepuisImage(str(fichier))

    def test_grande_image_reduite(self):
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier, "carte.pgm")
            fichier.write_bytes(b"P5\n200 100\n255\n" + bytes([255]) * 20000)
            carte = Carte()
            carte.chargerDepuisImage(str(fichier))
        self.assertLessEqual(max(carte.largeur, carte.hauteur), TAILLE_MAX)

    def test_png_et_pgm_donnent_la_meme_carte(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow n'est pas installé")
        cartes = []
        for extension in ("pgm", "png"):
            carte = Carte()
            carte.chargerDepuisImage(str(RACINE / f"cartes/vallee.{extension}"))
            cartes.append(carte.cases)
        self.assertEqual(*cartes)

    def test_voisins_sans_obstacle_ni_sortie_de_carte(self):
        carte = creerCarte("..", "#.")
        voisins = carte.voisins(carte.getCase(0, 0))
        self.assertEqual(voisins, [carte.getCase(1, 0)])

    def test_base_dans_la_plus_grande_zone(self):
        # Le coin bas-gauche est isolé : la base ne doit pas y être.
        carte = creerCarte("....", "##..", ".#..")
        self.assertEqual(carte.base.position, carte.getCase(0, 0))
        self.assertFalse(carte.estAccessible(carte.getCase(0, 2)))


class TestChemin(unittest.TestCase):
    def test_contourne_un_obstacle(self):
        carte = creerCarte("...", ".#.", ".#.")
        robot = creerRobot(carte)
        chemin = Dijkstra().calculer(
            carte, carte.getCase(0, 2), carte.getCase(2, 2), robot)
        self.assertEqual(len(chemin.cases), 6)
        self.assertAlmostEqual(chemin.cout, 6)

    def test_aucun_chemin(self):
        carte = creerCarte(".#.")
        robot = creerRobot(carte)
        for algo in (Dijkstra(), AEtoile()):
            self.assertIsNone(algo.calculer(
                carte, carte.getCase(0, 0), carte.getCase(2, 0), robot))

    def test_le_type_de_robot_change_le_chemin(self):
        # Tout droit par le terrain difficile, ou détour par le facile.
        carte = creerCarte(".~~~.", ".....")
        depart, arrivee = carte.getCase(0, 0), carte.getCase(4, 0)
        roues = creerRobot(carte, type=TypeRobot.ROUES)
        pattes = creerRobot(carte, type=TypeRobot.PATTES)
        self.assertEqual(
            len(AEtoile().calculer(carte, depart, arrivee, roues).cases), 6)
        self.assertEqual(
            len(AEtoile().calculer(carte, depart, arrivee, pattes).cases), 4)

    def test_astar_aussi_bon_que_dijkstra(self):
        hasard = random.Random(1)
        for _ in range(40):
            carte = creerCarte(*("".join(hasard.choices(".~#", (5, 3, 2), k=12))
                                 for _ in range(10)))
            zone = sorted(carte._zoneAccessible, key=lambda c: (c.x, c.y))
            depart, arrivee = hasard.choice(zone), hasard.choice(zone)
            for type in TypeRobot:
                robot = creerRobot(carte, type=type, vitesse=1.5)
                a, b = (algo.calculer(carte, depart, arrivee, robot).cout
                        for algo in (Dijkstra(), AEtoile()))
                self.assertAlmostEqual(a, b)


if __name__ == "__main__":
    unittest.main()
