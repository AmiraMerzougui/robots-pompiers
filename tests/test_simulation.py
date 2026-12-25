"""Manager, stratégies, horloge et simulation complète."""
import unittest

from simulateur.feu import Feu
from simulateur.horloge import Horloge
from simulateur.manager import (Proposition, StrategieMultiRobots,
                                StrategiePlusProche)
from simulateur.scenarios import (RACINE, chargerDemo,
                                  chargerDeuxRobotsDeuxFeux)
from simulateur.simulateur import EtatSimulation
from tests.outils import creerCarte, creerProfil, creerSimulateur, derouler


class TestStrategies(unittest.TestCase):
    def setUp(self):
        carte = creerCarte("...")
        self.f1, self.f2 = (Feu(i, carte.getCase(i, 0), 10) for i in (1, 2))

    def paires(self, strategie, *props):
        retenues = strategie.affecter([Proposition(*p) for p in props])
        return {(p.robot, p.feu) for p in retenues}

    def test_exemple_du_diagramme_de_sequence(self):
        f1, f2 = self.f1, self.f2
        self.assertEqual(
            self.paires(StrategiePlusProche(), ("r1", f1, 12), ("r2", f1, 20),
                        ("r1", f2, 18), ("r2", f2, 9)),
            {("r1", f1), ("r2", f2)})

    def test_un_seul_robot_par_feu(self):
        self.assertEqual(
            self.paires(StrategiePlusProche(), ("r1", self.f1, 5),
                        ("r2", self.f1, 3)),
            {("r2", self.f1)})

    def test_egalite_une_seule_selection(self):
        self.assertEqual(
            len(self.paires(StrategiePlusProche(), ("r1", self.f1, 5),
                            ("r2", self.f1, 5))), 1)

    def test_multi_robots_envoie_des_renforts(self):
        f1, f2 = self.f1, self.f2
        paires = self.paires(
            StrategieMultiRobots(),
            ("r1", f1, 1), ("r2", f1, 2), ("r3", f1, 3), ("r4", f1, 4),
            ("r1", f2, 9), ("r2", f2, 8), ("r3", f2, 7), ("r4", f2, 6))
        self.assertEqual(len(paires), 4)
        self.assertEqual(sum(feu is f1 for _, feu in paires), 2)

    def test_aucune_proposition(self):
        for strategie in (StrategiePlusProche(), StrategieMultiRobots()):
            self.assertEqual(strategie.affecter([]), [])


class TestHorloge(unittest.TestCase):
    def test_pause_puis_reprise_rapide_garde_un_seul_tick(self):
        rappels = []
        horloge = Horloge(1, lambda delai, rappel: rappels.append(rappel))
        for _ in range(5):
            horloge.demarrer()
            horloge.arreter()
        horloge.demarrer()
        self.assertEqual(len(rappels), 1)

    def test_vitesse(self):
        sim, _ = creerSimulateur()
        normale = sim.horloge.periode
        sim.modifierVitesse(4)
        self.assertAlmostEqual(sim.horloge.periode, normale / 4)


class TestSimulateur(unittest.TestCase):
    def setUp(self):
        self.sim, self.rappels = creerSimulateur()

    def test_deux_robots_deux_feux(self):
        chargerDeuxRobotsDeuxFeux(self.sim)
        r1, r2 = self.sim.robots
        f1, f2 = self.sim.feux
        self.sim.lancer()
        self.rappels.popleft()()
        self.assertIs(r1.mission, f1)
        self.assertIs(r2.mission, f2)
        derouler(self.rappels)
        self.assertIs(self.sim.etat, EtatSimulation.TERMINEE)
        self.assertTrue(self.sim.tousFeuxEteints())
        self.assertIn("2 sur 2", self.sim.vue.fin)

    def test_feu_deja_affecte_non_repropose(self):
        self.sim.chargerCarte(str(RACINE / "cartes/plaine.pgm"))
        carte = self.sim.carte
        for _ in range(2):
            self.sim.ajouterRobot(creerProfil(), carte.base.position)
        feu = self.sim.ajouterFeu(carte.getCase(5, 5), 50)
        self.sim.lancer()
        for _ in range(3):
            self.rappels.popleft()()
            self.assertEqual(len(feu.robotsAffectes), 1)

    def test_demo_se_termine_avec_chaque_strategie(self):
        for strategie in (StrategiePlusProche(), StrategieMultiRobots()):
            chargerDemo(self.sim)
            self.sim.choisirStrategie(strategie)
            self.sim.lancer()
            derouler(self.rappels)
            self.assertTrue(self.sim.tousFeuxEteints())

    def test_feu_plus_grand_que_le_reservoir(self):
        self.sim.chargerCarte(str(RACINE / "cartes/plaine.pgm"))
        base = self.sim.carte.base.position
        self.sim.ajouterRobot(creerProfil(eau=20), base)
        self.sim.ajouterFeu(self.sim.carte.getCase(5, 5), 90)
        self.sim.lancer()
        derouler(self.rappels)
        self.assertTrue(self.sim.tousFeuxEteints())

    def test_lancer_refuse_sans_carte_ni_robot(self):
        with self.assertRaises(ValueError):
            self.sim.lancer()
        self.sim.chargerCarte(str(RACINE / "cartes/plaine.pgm"))
        with self.assertRaises(ValueError):
            self.sim.lancer()

    def test_pause_reprise_arret(self):
        chargerDemo(self.sim)
        self.sim.lancer()
        self.rappels.popleft()()
        self.sim.mettreEnPause()
        derouler(self.rappels)
        self.assertEqual(self.sim.numeroTick, 1)
        self.sim.lancer()
        self.rappels.popleft()()
        self.assertEqual(self.sim.numeroTick, 2)
        self.sim.arreter()
        self.assertIs(self.sim.etat, EtatSimulation.TERMINEE)
        self.assertIn("0 sur 5", self.sim.vue.fin)

    def test_reinitialiser_puis_relancer(self):
        chargerDemo(self.sim)
        self.sim.lancer()
        derouler(self.rappels)
        duree = self.sim.numeroTick
        self.sim.reinitialiser()
        self.assertEqual([f.intensite for f in self.sim.feux],
                         [80, 120, 60, 150, 90])
        self.assertTrue(all(r.position == self.sim.carte.base.position
                            for r in self.sim.robots))
        self.sim.lancer()
        derouler(self.rappels)
        self.assertEqual(self.sim.numeroTick, duree)

    def test_supprimer_un_robot_libere_son_feu(self):
        chargerDeuxRobotsDeuxFeux(self.sim)
        self.sim.lancer()
        self.rappels.popleft()()
        r1, r2 = self.sim.robots
        feu = r1.mission
        self.sim.supprimerRobot(r1)
        self.assertFalse(feu.estAffecte())
        derouler(self.rappels)
        self.assertTrue(self.sim.tousFeuxEteints())  # r2 a pris le relais

    def test_supprimer_un_feu_renvoie_le_robot(self):
        chargerDeuxRobotsDeuxFeux(self.sim)
        self.sim.lancer()
        self.rappels.popleft()()
        r1 = self.sim.robots[0]
        self.sim.supprimerFeu(r1.mission)
        self.rappels.popleft()()
        self.assertIsNone(r1.mission)

    def test_positions_interdites(self):
        self.sim.chargerCarte(str(RACINE / "cartes/plaine.pgm"))
        carte = self.sim.carte
        self.sim.ajouterFeu(carte.getCase(5, 5), 10)
        for case in (carte.base.position,      # sur la base
                     carte.getCase(15, 5),     # obstacle
                     carte.getCase(5, 5)):     # feu déjà présent
            with self.assertRaises(ValueError):
                self.sim.ajouterFeu(case, 10)


if __name__ == "__main__":
    unittest.main()
