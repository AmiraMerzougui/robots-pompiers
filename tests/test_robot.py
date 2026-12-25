"""Vérifie chaque transition du diagramme d'états du robot."""
import unittest

from simulateur.feu import Feu
from simulateur.robot import EtatRobot, ProfilRobot, TypeRobot
from tests.outils import creerCarte, creerRobot


class TestMachineAEtats(unittest.TestCase):
    def setUp(self):
        self.carte = creerCarte("......")  # base en x = 0
        self.feu = Feu(1, self.carte.getCase(4, 0), 20)

    def envoyer(self, robot, feu=None):
        feu = feu or self.feu
        robot.accepterMission(feu)
        feu.ajouterRobot(robot)

    def test_cycle_complet(self):
        robot = creerRobot(self.carte)
        self.assertIs(robot.etat, EtatRobot.AU_REPOS)
        self.envoyer(robot)
        etats = [robot.etat]
        for _ in range(20):
            robot.miseAJour()
            if robot.etat is not etats[-1]:
                etats.append(robot.etat)
        self.assertEqual(etats, [EtatRobot.EN_ROUTE, EtatRobot.EN_EXTINCTION,
                                 EtatRobot.RETOUR_BASE, EtatRobot.AU_REPOS])
        self.assertTrue(self.feu.estEteint())
        self.assertEqual(robot.position, self.carte.base.position)
        self.assertEqual(robot.niveauEau, robot.profil.capaciteEau)

    def test_s_arrete_a_cote_du_feu(self):
        robot = creerRobot(self.carte, vitesse=10)
        self.envoyer(robot)
        robot.miseAJour()
        self.assertEqual(robot.position, self.carte.getCase(3, 0))

    def test_occupe_refuse_une_proposition(self):
        robot = creerRobot(self.carte)
        self.envoyer(robot)
        autre = Feu(2, self.carte.getCase(5, 0), 10)
        self.assertIsNone(robot.proposerMission(autre))
        with self.assertRaises(RuntimeError):
            robot.accepterMission(autre)

    def test_reservoir_vide_rentre_et_refuse_jusqu_au_remplissage(self):
        robot = creerRobot(self.carte, eau=10)
        self.envoyer(robot)
        while robot.etat is not EtatRobot.RETOUR_BASE:
            robot.miseAJour()
        self.assertEqual(robot.niveauEau, 0)
        self.assertFalse(self.feu.estAffecte())  # un autre robot peut venir
        self.assertIsNone(robot.proposerMission(self.feu))
        while robot.etat is not EtatRobot.AU_REPOS:
            robot.miseAJour()
        self.assertIsNotNone(robot.proposerMission(self.feu))

    def test_nouvelle_mission_pendant_le_retour(self):
        robot = creerRobot(self.carte)
        self.envoyer(robot)
        while robot.etat is not EtatRobot.RETOUR_BASE:
            robot.miseAJour()
        self.envoyer(robot, Feu(2, self.carte.getCase(5, 0), 10))
        self.assertIs(robot.etat, EtatRobot.EN_ROUTE)

    def test_feu_deja_eteint_en_route(self):
        robot = creerRobot(self.carte)
        self.envoyer(robot)
        self.feu.reduire(20)
        robot.miseAJour()
        self.assertIs(robot.etat, EtatRobot.RETOUR_BASE)

    def test_feu_puissant_plus_long_a_eteindre(self):
        durees = []
        for intensite in (20, 80):
            feu = Feu(1, self.carte.getCase(1, 0), intensite)
            robot = creerRobot(self.carte)
            self.envoyer(robot, feu)
            ticks = 0
            while feu.estActif():
                robot.miseAJour()
                ticks += 1
            durees.append(ticks)
        self.assertEqual(durees[1] - durees[0], 6)  # 60 litres à 10 L / tick

    def test_mission_recue_sur_la_case_du_feu(self):
        robot = creerRobot(self.carte, position=self.feu.position)
        self.envoyer(robot)
        robot.miseAJour()
        self.assertIs(robot.etat, EtatRobot.EN_EXTINCTION)

    def test_profil_invalide(self):
        for valeurs in (("", 1, 1, 1), ("R", 0, 1, 1), ("R", 1, -5, 1),
                        ("R", 1, 1, float("nan"))):
            nom, vitesse, eau, debit = valeurs
            with self.assertRaises(ValueError):
                ProfilRobot(nom, TypeRobot.ROUES, vitesse, eau, debit)


if __name__ == "__main__":
    unittest.main()
