"""Interface graphique Tkinter (voir le diagramme « Interfaces jetables »)."""
from __future__ import annotations

import logging
import tkinter as tk
from dataclasses import replace
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import TYPE_CHECKING, Callable

from .carte import Carte, Case
from .feu import Feu
from .journal import JournalVers, journal
from .manager import StrategieMultiRobots, StrategiePlusProche
from .robot import EtatRobot, ProfilRobot, Robot, TypeRobot
from .scenarios import PROFILS, RACINE, chargerDemo
from .simulateur import EtatSimulation

if TYPE_CHECKING:
    from .simulateur import Simulateur

STRATEGIES = {
    "Plus proche": StrategiePlusProche,
    "Multi-robots": StrategieMultiRobots,
}
COULEURS_ETAT = {
    EtatRobot.AU_REPOS: "#5c6670",
    EtatRobot.EN_ROUTE: "#1f77d0",
    EtatRobot.EN_EXTINCTION: "#d9480f",
    EtatRobot.RETOUR_BASE: "#2b8a3e",
}
COULEUR_OBSTACLE = "#2c4a63"
POLICE = "TkDefaultFont"


class VueSimulation:
    """Fenêtre principale. Elle affiche l'état et transmet les actions."""

    def __init__(self, racine: tk.Tk) -> None:
        self.simulateur: Simulateur | None = None  # fourni par Simulateur
        self.racine = racine
        self.profils: dict[str, ProfilRobot] = dict(PROFILS)
        self._carte: Carte | None = None
        self._robots: list[Robot] = []
        self._feux: list[Feu] = []
        self._messageFin = ""
        self._tailleCase = 16
        self._origine = (0, 0)
        self._icones: dict[str, tk.PhotoImage | None] = {}
        self._fond: tk.PhotoImage | None = None
        # Action à exécuter lors du prochain clic sur la carte.
        self._placement: Callable[[Case], None] | None = None
        self._construire()

    # --- Méthodes appelées par le simulateur ---------------------------------

    def afficher(self, carte: Carte, robots: list[Robot],
                 feux: list[Feu]) -> None:
        """Affiche une nouvelle situation : carte, robots et feux."""
        self._carte, self._robots, self._feux = carte, robots, feux
        self._messageFin = ""
        self._annulerPlacement()
        self._viderJournal()
        self._dessinerFond()
        self.rafraichir()

    def rafraichir(self) -> None:
        """Redessine tout ce qui peut changer pendant un tick."""
        self._dessinerObjets()
        self._majTableaux()
        self._majCommandes()

    def afficherFin(self, stats: str) -> None:
        self._messageFin = stats
        self._dessinerObjets()

    # --- Construction de la fenêtre -------------------------------------------

    def _construire(self) -> None:
        self.racine.title("Simulateur de robots pompiers")
        self.racine.geometry("1120x660")
        self.racine.minsize(960, 560)
        self.racine.columnconfigure(0, weight=1)
        self.racine.rowconfigure(1, weight=1)
        ttk.Style(self.racine).theme_use("clam")
        self._construireMenu()
        self._construireBarre()
        self._construireCentre()
        self.statut = ttk.Label(self.racine, padding=(10, 5), relief="sunken")
        self.statut.grid(row=2, column=0, sticky="ew")
        self.racine.bind("<Escape>", lambda _: self._annulerPlacement())

    def _construireMenu(self) -> None:
        barre = tk.Menu(self.racine)
        for titre, entrees in (
            ("Fichier", (
                ("Ouvrir une carte…", self._ouvrirCarte),
                ("Charger l'exemple",
                 lambda: self._essayer(lambda: chargerDemo(self.simulateur))),
                ("Quitter", self.racine.destroy))),
            ("Robots", (
                ("Ajouter…", self._ajouterRobot),
                ("Supprimer la sélection", self._supprimerRobots),
                ("Définir un profil…", self._definirProfil))),
            ("Incendies", (
                ("Ajouter…", self._ajouterFeu),
                ("Supprimer la sélection", self._supprimerFeux))),
            ("Simulation", (
                ("Lancer", self._lancer),
                ("Pause", lambda: self.simulateur.mettreEnPause()),
                ("Arrêter", lambda: self.simulateur.arreter()),
                ("Réinitialiser", lambda: self.simulateur.reinitialiser()))),
            ("Aide", (("Mode d'emploi", self._aide),)),
        ):
            menu = tk.Menu(barre, tearoff=False)
            for libelle, action in entrees:
                menu.add_command(label=libelle, command=action)
            barre.add_cascade(label=titre, menu=menu)
        self.racine.config(menu=barre)

    def _construireBarre(self) -> None:
        barre = ttk.Frame(self.racine, padding=(10, 8))
        barre.grid(row=0, column=0, sticky="ew")
        self.boutons = {}
        for nom, action in (
            ("Lancer", self._lancer),
            ("Pause", lambda: self.simulateur.mettreEnPause()),
            ("Arrêter", lambda: self.simulateur.arreter()),
            ("Réinitialiser", lambda: self.simulateur.reinitialiser()),
        ):
            self.boutons[nom] = ttk.Button(barre, text=nom, command=action)
            self.boutons[nom].pack(side="left", padx=(0, 6))

        ttk.Label(barre, text="Vitesse :").pack(side="left", padx=(16, 4))
        self.curseur = ttk.Scale(barre, from_=0.5, to=10, length=150,
                                 command=self._changerVitesse)
        self.curseur.pack(side="left")
        self.texteVitesse = ttk.Label(barre, width=6)
        self.texteVitesse.pack(side="left", padx=4)

        ttk.Label(barre, text="Stratégie :").pack(side="left", padx=(16, 4))
        self.choixStrategie = ttk.Combobox(
            barre, values=list(STRATEGIES), state="readonly", width=14)
        self.choixStrategie.current(0)
        self.choixStrategie.bind("<<ComboboxSelected>>", self._changerStrategie)
        self.choixStrategie.pack(side="left")

    def _construireCentre(self) -> None:
        centre = ttk.Frame(self.racine, padding=(10, 0, 10, 8))
        centre.grid(row=1, column=0, sticky="nsew")
        centre.columnconfigure(0, weight=1)
        centre.rowconfigure(0, weight=1)

        self.canevas = tk.Canvas(centre, bg="#dfe3e8", highlightthickness=0)
        self.canevas.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.canevas.bind("<Configure>", lambda _: self._redimensionner())
        self.canevas.bind("<Button-1>", self._clicCarte)

        cote = ttk.Frame(centre)
        cote.grid(row=0, column=1, sticky="ns")
        cote.rowconfigure(2, weight=1)
        self.tableauRobots = self._construireTableau(
            cote, 0, "Robots",
            (("Nom", 110), ("Type", 75), ("État", 95), ("Eau", 60)),
            (("Ajouter…", self._ajouterRobot),
             ("Supprimer", self._supprimerRobots),
             ("Profils…", self._definirProfil)))
        for etat, couleur in COULEURS_ETAT.items():
            self.tableauRobots.tag_configure(etat.name, foreground=couleur)
        self.tableauFeux = self._construireTableau(
            cote, 1, "Incendies",
            (("Feu", 50), ("Intensité", 75), ("État", 70), ("Robots", 145)),
            (("Ajouter…", self._ajouterFeu),
             ("Supprimer", self._supprimerFeux)))

        cadre = ttk.LabelFrame(cote, text="Journal", padding=6)
        cadre.grid(row=2, column=0, sticky="nsew")
        self.texteJournal = tk.Text(cadre, width=1, height=4, wrap="word",
                                    state="disabled", relief="flat",
                                    font=(POLICE, 9))
        self.texteJournal.pack(fill="both", expand=True)
        journal.setLevel(logging.INFO)
        journal.addHandler(JournalVers(self._ecrireJournal))

    @staticmethod
    def _construireTableau(parent, ligne, titre, colonnes,
                           boutons) -> ttk.Treeview:
        cadre = ttk.LabelFrame(parent, text=titre, padding=6)
        cadre.grid(row=ligne, column=0, sticky="ew", pady=(0, 8))
        tableau = ttk.Treeview(cadre, columns=[nom for nom, _ in colonnes],
                               show="headings", height=5)
        for nom, largeur in colonnes:
            tableau.heading(nom, text=nom, anchor="w")
            tableau.column(nom, width=largeur, anchor="w")
        defilement = ttk.Scrollbar(cadre, command=tableau.yview)
        tableau.configure(yscrollcommand=defilement.set)
        barre = ttk.Frame(cadre)
        barre.pack(side="bottom", fill="x", pady=(6, 0))
        for libelle, action in boutons:
            ttk.Button(barre, text=libelle, command=action).pack(
                side="left", padx=(0, 6))
        tableau.pack(side="left", fill="both", expand=True)
        defilement.pack(side="left", fill="y")
        return tableau

    # --- Dessin de la carte ----------------------------------------------------

    def _redimensionner(self) -> None:
        self._dessinerFond()
        self._dessinerObjets()

    def _dessinerFond(self) -> None:
        """Dessine le terrain, qui ne change pas pendant la simulation."""
        self.canevas.delete("all")
        largeur, hauteur = (self.canevas.winfo_width(),
                            self.canevas.winfo_height())
        if self._carte is None:
            self.canevas.create_text(
                largeur / 2, hauteur / 2, font=(POLICE, 13),
                text="Ouvrez une carte : menu Fichier > Ouvrir une carte…")
            return
        carte = self._carte
        marge = 24  # pour que la base et les icônes ne soient pas coupées
        taille = max(4, min((largeur - marge) // carte.largeur,
                            (hauteur - marge) // carte.hauteur))
        self._tailleCase = taille
        self._origine = ((largeur - taille * carte.largeur) // 2,
                         (hauteur - taille * carte.hauteur) // 2)
        # Un pixel par case, puis agrandissement : bien plus rapide que de
        # dessiner un rectangle par case.
        image = tk.PhotoImage(width=carte.largeur, height=carte.hauteur)
        image.put(" ".join(
            "{" + " ".join(_couleurCase(carte.getCase(x, y))
                           for x in range(carte.largeur)) + "}"
            for y in range(carte.hauteur)))
        self._fond = image.zoom(taille)  # référence gardée pour Tkinter
        self.canevas.create_image(*self._origine, image=self._fond, anchor="nw")
        x, y = self._centre(carte.base.position)
        r = max(9, taille * 0.7)
        self.canevas.create_rectangle(x - r, y - r, x + r, y + r,
                                      fill="#ffffff", outline="#c92a2a", width=2)
        self.canevas.create_text(x, y, text="B", fill="#c92a2a",
                                 font=(POLICE, 11, "bold"))

    def _dessinerObjets(self) -> None:
        self.canevas.delete("objet")
        if self._carte is None:
            return
        for robot in self._robots:
            self._dessinerChemin(robot)
        for feu in self._feux:
            self._dessinerFeu(feu)
        # Les robots d'une même case sont légèrement décalés.
        occupants: dict[Case, int] = {}
        for robot in self._robots:
            rang = occupants.get(robot.position, 0)
            occupants[robot.position] = rang + 1
            self._dessinerRobot(robot, rang)
        if self._messageFin:
            self._dessinerMessageFin()

    def _dessinerChemin(self, robot: Robot) -> None:
        chemin = robot.cheminCourant
        if robot.etat not in (EtatRobot.EN_ROUTE, EtatRobot.RETOUR_BASE) \
                or chemin.estTermine():
            return
        points = [self._centre(c) for c in (robot.position, *chemin.cases)]
        self.canevas.create_line(points, fill=COULEURS_ETAT[robot.etat],
                                 width=2, dash=(4, 4), tags="objet")

    def _dessinerFeu(self, feu: Feu) -> None:
        x, y = self._centre(feu.position)
        if feu.estEteint():
            self.canevas.create_oval(x - 6, y - 6, x + 6, y + 6, fill="#6c757d",
                                     outline="white", tags="objet")
        else:
            # La flamme rétrécit avec l'intensité.
            t = 10 + min(10, feu.intensite / 12)
            for echelle, couleur in ((1, "#e03131"), (0.55, "#ffc078")):
                h, bas = t * echelle, y + t * 0.7
                self.canevas.create_polygon(
                    x, bas - 1.9 * h, x + 0.7 * h, bas - 0.8 * h,
                    x + 0.45 * h, bas, x - 0.45 * h, bas,
                    x - 0.7 * h, bas - 0.8 * h,
                    smooth=True, fill=couleur, tags="objet")
        self._etiquette(x, y + 20, str(feu))

    def _dessinerRobot(self, robot: Robot, rang: int) -> None:
        x, y = self._centre(robot.position)
        x, y = x + 9 * rang, y - 6 * rang
        couleur, r = COULEURS_ETAT[robot.etat], 13
        self.canevas.create_oval(x - r, y - r, x + r, y + r, fill="white",
                                 outline=couleur, width=3, tags="objet")
        icone = self._icone(robot.profil.icone)
        if icone:
            self.canevas.create_image(x, y, image=icone, tags="objet")
        else:
            self.canevas.create_text(x, y, text=robot.profil.type.value[0],
                                     font=(POLICE, 11, "bold"), tags="objet")
        # Jauge d'eau
        part = robot.niveauEau / robot.profil.capaciteEau
        self.canevas.create_rectangle(x - r, y - r - 8, x + r, y - r - 4,
                                      fill="white", outline="#495057",
                                      tags="objet")
        self.canevas.create_rectangle(x - r, y - r - 8, x - r + 2 * r * part,
                                      y - r - 4, fill="#339af0", outline="",
                                      tags="objet")

    def _dessinerMessageFin(self) -> None:
        x = self.canevas.winfo_width() / 2
        y = self.canevas.winfo_height() / 2
        self.canevas.create_rectangle(x - 150, y - 62, x + 150, y + 62,
                                      fill="white", outline="#343a40", width=2,
                                      tags="objet")
        self.canevas.create_text(x, y - 38, text="Simulation terminée",
                                 font=(POLICE, 14, "bold"), tags="objet")
        self.canevas.create_text(x, y + 16, text=self._messageFin,
                                 justify="center", font=(POLICE, 11),
                                 tags="objet")

    def _etiquette(self, x: float, y: float, texte: str) -> None:
        """Texte sur fond blanc, lisible sur n'importe quel terrain."""
        ident = self.canevas.create_text(x, y, text=texte, tags="objet",
                                         font=(POLICE, 9, "bold"))
        x0, y0, x1, y1 = self.canevas.bbox(ident)
        fond = self.canevas.create_rectangle(x0 - 2, y0, x1 + 2, y1,
                                             fill="white", outline="",
                                             tags="objet")
        self.canevas.tag_lower(fond, ident)

    def _centre(self, case: Case) -> tuple[float, float]:
        ox, oy = self._origine
        return (ox + (case.x + 0.5) * self._tailleCase,
                oy + (case.y + 0.5) * self._tailleCase)

    def _icone(self, nom: str) -> tk.PhotoImage | None:
        """Charge l'icône une seule fois. None si elle est illisible."""
        if nom not in self._icones:
            try:
                image = tk.PhotoImage(file=str(RACINE / nom)) if nom else None
                if image:
                    cote = max(image.width(), image.height())
                    image = image.subsample(max(1, -(-cote // 20)))
            except tk.TclError:
                image = None
            self._icones[nom] = image
        return self._icones[nom]

    # --- Tableaux, boutons et journal -------------------------------------------

    def _majTableaux(self) -> None:
        self._majTableau(self.tableauRobots, {
            str(id(r)): ((r.profil.nom, r.profil.type.value, r.etat.value,
                          f"{r.niveauEau / r.profil.capaciteEau:.0%}"),
                         r.etat.name)
            for r in self._robots})
        self._majTableau(self.tableauFeux, {
            str(id(f)): ((str(f), f"{f.intensite:.0f}", f.etat.value,
                          ", ".join(str(r) for r in f.robotsAffectes) or "–"),
                         "")
            for f in self._feux})

    @staticmethod
    def _majTableau(tableau: ttk.Treeview, lignes: dict) -> None:
        """Met à jour les lignes sans perdre la sélection."""
        for ident in tableau.get_children():
            if ident not in lignes:
                tableau.delete(ident)
        for ident, (valeurs, etiquette) in lignes.items():
            if tableau.exists(ident):
                tableau.item(ident, values=valeurs, tags=(etiquette,))
            else:
                tableau.insert("", "end", ident, values=valeurs,
                               tags=(etiquette,))

    def _majCommandes(self) -> None:
        etat = self.simulateur.etat
        actifs = {
            "Lancer": etat in (EtatSimulation.PRETE, EtatSimulation.EN_PAUSE),
            "Pause": etat is EtatSimulation.EN_COURS,
            "Arrêter": etat in (EtatSimulation.EN_COURS,
                                EtatSimulation.EN_PAUSE),
            "Réinitialiser": etat is not EtatSimulation.NON_INITIALISEE,
        }
        for nom, actif in actifs.items():
            self.boutons[nom].state(["!disabled" if actif else "disabled"])
        if self._placement is None:
            restants = sum(f.estActif() for f in self._feux)
            self.statut.config(text=(
                f"État : {etat.value}   |   Tick : {self.simulateur.numeroTick}"
                f"   |   Feux restants : {restants} sur {len(self._feux)}"))

    def _ecrireJournal(self, message: str) -> None:
        self.texteJournal.config(state="normal")
        self.texteJournal.insert(
            "end", f"[{self.simulateur.numeroTick}] {message}\n")
        self.texteJournal.see("end")
        self.texteJournal.config(state="disabled")

    def _viderJournal(self) -> None:
        self.texteJournal.config(state="normal")
        self.texteJournal.delete("1.0", "end")
        self.texteJournal.config(state="disabled")

    # --- Actions de l'utilisateur -------------------------------------------------

    def _essayer(self, action: Callable[[], object]) -> None:
        """Exécute une action. En cas d'erreur, affiche son message."""
        try:
            action()
        except (ValueError, OSError) as erreur:
            messagebox.showerror("Action impossible", str(erreur),
                                 parent=self.racine)

    def _lancer(self) -> None:
        self._essayer(self.simulateur.lancer)

    def _changerVitesse(self, valeur: str) -> None:
        facteur = round(float(valeur) * 2) / 2
        self.texteVitesse.config(text=f"x {facteur:g}")
        self.simulateur.modifierVitesse(facteur)

    def _changerStrategie(self, _evenement=None) -> None:
        self.simulateur.choisirStrategie(
            STRATEGIES[self.choixStrategie.get()]())

    def _ouvrirCarte(self) -> None:
        fichier = filedialog.askopenfilename(
            parent=self.racine, title="Ouvrir une carte",
            initialdir=RACINE / "cartes",
            filetypes=[("Images", "*.pgm *.png *.jpg *.jpeg *.bmp"),
                       ("Tous les fichiers", "*")])
        if fichier:
            self._essayer(lambda: self.simulateur.chargerCarte(fichier))

    def _ajouterRobot(self) -> None:
        if not self._carteChargee():
            return
        dialogue = DialogueRobot(self.racine, self.profils, len(self._robots) + 1)
        if dialogue.profil is None:
            return
        profil = dialogue.profil
        if dialogue.partDeLaBase:
            self._essayer(lambda: self.simulateur.ajouterRobot(
                profil, self._carte.base.position))
        else:
            def placer(case: Case) -> None:
                self.simulateur.ajouterRobot(profil, case)
                self._annulerPlacement()
            self._demanderPlacement(
                placer, f"Cliquez sur la carte pour placer {profil.nom}   "
                        "(Échap : annuler)")

    def _ajouterFeu(self) -> None:
        if not self._carteChargee():
            return
        intensite = DialogueFeu(self.racine).intensite
        if intensite:
            self._demanderPlacement(
                lambda case: self.simulateur.ajouterFeu(case, intensite),
                "Cliquez sur la carte pour placer un ou plusieurs feux   "
                "(Échap : terminer)")

    def _supprimerRobots(self) -> None:
        selection = self.tableauRobots.selection()
        for robot in [r for r in self._robots if str(id(r)) in selection]:
            self.simulateur.supprimerRobot(robot)

    def _supprimerFeux(self) -> None:
        selection = self.tableauFeux.selection()
        for feu in [f for f in self._feux if str(id(f)) in selection]:
            self.simulateur.supprimerFeu(feu)

    def _definirProfil(self) -> None:
        dialogue = DialogueProfil(self.racine)
        if dialogue.profil:
            self.profils[dialogue.profil.nom] = dialogue.profil

    def _carteChargee(self) -> bool:
        if self._carte is None:
            messagebox.showinfo("Aucune carte", "Chargez d'abord une carte.",
                                parent=self.racine)
        return self._carte is not None

    def _demanderPlacement(self, action: Callable[[Case], None],
                           consigne: str) -> None:
        self._placement = action
        self.canevas.config(cursor="crosshair")
        self.statut.config(text=consigne)

    def _annulerPlacement(self) -> None:
        if self._placement:
            self._placement = None
            self.canevas.config(cursor="")
            self._majCommandes()

    def _clicCarte(self, evenement: tk.Event) -> None:
        if self._placement is None:
            return
        x = (evenement.x - self._origine[0]) // self._tailleCase
        y = (evenement.y - self._origine[1]) // self._tailleCase
        self._essayer(lambda: self._placement(self._carte.getCase(x, y)))

    def _aide(self) -> None:
        messagebox.showinfo("Mode d'emploi", (
            "1. Ouvrez une carte : plus une case est sombre, plus elle est "
            "difficile. Les cases bleues sont des obstacles.\n"
            "2. Ajoutez des robots et des incendies.\n"
            "3. Cliquez sur Lancer. La vitesse et la stratégie peuvent changer "
            "pendant la simulation.\n\n"
            "Couleur des robots : gris au repos, bleu en route, orange en "
            "extinction, vert sur le retour."), parent=self.racine)


class Dialogue(simpledialog.Dialog):
    """Base des dialogues : boutons en français, comme sur les maquettes."""

    def buttonbox(self) -> None:
        cadre = ttk.Frame(self, padding=(0, 10))
        cadre.pack()
        ttk.Button(cadre, text="Annuler", command=self.cancel).pack(
            side="left", padx=5)
        ttk.Button(cadre, text="Enregistrer", command=self.ok).pack(
            side="left", padx=5)
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def ligne(self, cadre: tk.Frame, rang: int, libelle: str,
              champ: tk.Widget) -> None:
        """Place un champ et son libellé dans le formulaire."""
        tk.Label(cadre, text=libelle).grid(row=rang, column=0, sticky="w",
                                           padx=(0, 10), pady=4)
        champ.grid(row=rang, column=1)

    def refuser(self, erreur: ValueError) -> bool:
        messagebox.showerror("Saisie invalide", str(erreur), parent=self)
        return False


class DialogueFeu(Dialogue):
    """UC03 : choisir l'intensité d'un feu."""

    def __init__(self, parent: tk.Misc) -> None:
        self.intensite: float | None = None
        super().__init__(parent, "Ajouter un feu")

    def body(self, cadre: tk.Frame) -> tk.Widget:
        self.champ = ttk.Entry(cadre, width=12)
        self.champ.insert(0, "80")
        self.ligne(cadre, 0, "Intensité (litres d'eau nécessaires)", self.champ)
        return self.champ

    def validate(self) -> bool:
        try:
            valeur = _nombre(self.champ.get())
            if not 0 < valeur < float("inf"):
                raise ValueError("L'intensité doit être un nombre positif.")
        except ValueError as erreur:
            return self.refuser(erreur)
        self.intensite = valeur
        return True


class DialogueRobot(Dialogue):
    """UC02 : choisir un profil, un nom et un point de départ."""

    def __init__(self, parent: tk.Misc, profils: dict[str, ProfilRobot],
                 numero: int) -> None:
        self.profils = profils
        self.numero = numero
        self.profil: ProfilRobot | None = None
        self.partDeLaBase = True
        super().__init__(parent, "Ajouter un robot")

    def body(self, cadre: tk.Frame) -> tk.Widget:
        self.choix = ttk.Combobox(cadre, values=list(self.profils),
                                  state="readonly", width=26)
        self.choix.current(0)
        self.nom = ttk.Entry(cadre, width=28)
        self.nom.insert(0, f"R{self.numero}")
        self.base = tk.BooleanVar(cadre, True)
        self.ligne(cadre, 0, "Profil", self.choix)
        self.ligne(cadre, 1, "Nom du robot", self.nom)
        tk.Checkbutton(cadre, text="Partir de la base", variable=self.base
                       ).grid(row=2, column=1, sticky="w")
        return self.nom

    def validate(self) -> bool:
        try:
            self.profil = replace(self.profils[self.choix.get()],
                                  nom=self.nom.get().strip())
        except ValueError as erreur:
            return self.refuser(erreur)
        self.partDeLaBase = self.base.get()
        return True


class DialogueProfil(Dialogue):
    """UC09 : définir le profil d'un robot."""

    def __init__(self, parent: tk.Misc) -> None:
        self.profil: ProfilRobot | None = None
        super().__init__(parent, "Définir un profil de robot")

    def body(self, cadre: tk.Frame) -> tk.Widget:
        self.nom = ttk.Entry(cadre, width=28)
        self.type = ttk.Combobox(cadre, values=[t.value for t in TypeRobot],
                                 state="readonly", width=26)
        self.vitesse = ttk.Entry(cadre, width=28)
        self.capacite = ttk.Entry(cadre, width=28)
        self.debit = ttk.Entry(cadre, width=28)
        self.icone = ttk.Entry(cadre, width=28)
        for rang, (libelle, champ) in enumerate((
            ("Nom", self.nom),
            ("Type", self.type),
            ("Vitesse moyenne (cases / tick)", self.vitesse),
            ("Capacité d'eau (L)", self.capacite),
            ("Débit d'extinction (L / tick)", self.debit),
            ("Icône (PNG)", self.icone),
        )):
            self.ligne(cadre, rang, libelle, champ)
        ttk.Button(cadre, text="Parcourir…", command=self._parcourir
                   ).grid(row=5, column=2, padx=(6, 0))
        self.type.current(0)
        self.type.bind("<<ComboboxSelected>>", lambda _: self._preremplir())
        self._preremplir()
        return self.nom

    def _preremplir(self) -> None:
        """Propose les valeurs habituelles du type choisi."""
        modele = PROFILS[self.type.get()]
        for champ, valeur in (
            (self.vitesse, modele.vitesseMoyenne),
            (self.capacite, modele.capaciteEau),
            (self.debit, modele.debitExtinction),
            (self.icone, modele.icone),
        ):
            champ.delete(0, "end")
            champ.insert(0, str(valeur))

    def _parcourir(self) -> None:
        fichier = filedialog.askopenfilename(
            parent=self, title="Choisir une icône",
            initialdir=RACINE / "icones", filetypes=[("Images PNG", "*.png")])
        if fichier:
            self.icone.delete(0, "end")
            self.icone.insert(0, fichier)

    def validate(self) -> bool:
        try:
            self.profil = ProfilRobot(
                self.nom.get().strip(), TypeRobot(self.type.get()),
                _nombre(self.vitesse.get()), _nombre(self.capacite.get()),
                _nombre(self.debit.get()), self.icone.get().strip())
        except ValueError as erreur:
            return self.refuser(erreur)
        return True


def _nombre(texte: str) -> float:
    """Accepte la virgule comme le point décimal."""
    try:
        return float(texte.replace(",", "."))
    except ValueError:
        raise ValueError(f"« {texte} » n'est pas un nombre.") from None


def _couleurCase(case: Case) -> str:
    if not case.estPraticable():
        return COULEUR_OBSTACLE
    gris = 255 - case.difficulte
    return f"#{gris:02x}{gris:02x}{gris:02x}"
