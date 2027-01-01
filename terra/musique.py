"""Musique d'ambiance composée à la volée : nappes d'accords + mélodie de harpe, plusieurs morceaux au choix.

Aucun fichier audio : les sons sont synthétisés au démarrage (dans un fil à part) puis joués par un
petit séquenceur, qui improvise la mélodie — elle ne se répète donc jamais à l'identique.
"""
import math
import random
import threading
from array import array

import pygame

LA4 = 440.0


def freq(note):
    """note MIDI -> Hz"""
    return LA4 * 2 ** ((note - 69) / 12)


# Chaque morceau : accords « ouverts » (tierce et quinte à l'octave supérieure : des tierces serrées dans
# le grave sonnent boueuses et grondent), basses, gamme de la mélodie, durée d'un temps, couleur du son.
MORCEAUX = {
    "ile": dict(nom="L'île (ré mineur)",                 # Rém – Si♭ – Fa – Do, 80 à la noire
                accords=[(50, 57, 65), (46, 53, 62), (53, 60, 69), (48, 55, 64)], basses=[38, 34, 41, 36],
                gamme=[62, 65, 67, 69, 72, 74, 77, 79, 81], temps=.75, brillance=1.0,
                nappe=(.15, .12, .10), proba=(.5, .22), tambour=0),
    "aube": dict(nom="L'aube (sol majeur)",              # Sol – Ré – Mim – Do, 100 à la noire, harpe claire
                 accords=[(55, 62, 71), (50, 57, 66), (52, 59, 67), (48, 55, 64)], basses=[43, 38, 40, 36],
                 gamme=[67, 69, 71, 74, 76, 79, 81, 83, 86], temps=.6, brillance=1.25,
                 nappe=(.13, .10, .09), proba=(.6, .3), tambour=0),
    "guerre": dict(nom="La guerre des dieux (la mineur)",  # Lam – Fa – Sol – Mi, 120, tambours
                   accords=[(57, 64, 72), (53, 60, 69), (55, 62, 71), (52, 59, 68)], basses=[45, 41, 43, 40],
                   gamme=[69, 71, 72, 74, 76, 77, 80, 81, 83], temps=.5, brillance=1.1,
                   nappe=(.14, .11, .09), proba=(.55, .28), tambour=1),
    "nuit": dict(nom="La nuit sacrée (mi dorien)",        # Mim – La – Sol – Ré, 60, rare et feutrée
                 accords=[(52, 59, 67), (57, 64, 73), (55, 62, 71), (50, 57, 66)], basses=[40, 45, 43, 38],
                 gamme=[64, 66, 67, 69, 71, 73, 76, 78, 79], temps=1.0, brillance=.7,
                 nappe=(.16, .13, .11), proba=(.38, .12), tambour=0),
}
ORDRE = ["ile", "aube", "guerre", "nuit"]
TOUR_A_TOUR = "tour"          # réglage : les morceaux se succèdent
DUREE_TOUR = 180.0            # ... environ toutes les trois minutes
NOMS = {**{k: MORCEAUX[k]["nom"] for k in ORDRE}, TOUR_A_TOUR: "Tous, tour à tour"}


class Musique:
    def __init__(self, active=True, morceau="ile"):
        self.active = active
        self.prete = False
        self.ok = False
        self.volume = .55
        self.sons = {}
        self.nappe = []          # canaux de l'accord en cours
        self.basse = None
        self.t = 0.0
        self.demi = -1           # compteur de demi-temps
        self.rng = random.Random()
        self.prec = 3
        self.reglage = morceau if morceau in NOMS else "ile"
        self.cle = ORDRE[0] if self.reglage == TOUR_A_TOUR else self.reglage
        self.m = MORCEAUX[self.cle]
        self.t_morceau = 0.0
        self.verrou = threading.Lock()
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 2, 1024)
            self.freq, self.format, self.canaux = pygame.mixer.get_init()
            pygame.mixer.set_num_channels(24)
            self.ok = True
        except (pygame.error, NotImplementedError, ImportError):   # pas de son disponible : le jeu reste muet
            return
        self.preparer()

    def preparer(self):
        self.prete = False
        threading.Thread(target=self.synthetiser, args=(self.cle,), daemon=True).start()

    def choisir(self, reglage):
        """Change de morceau (ou passe en « tour à tour ») ; les sons manquants sont synthétisés à part."""
        if reglage not in NOMS:
            return
        self.reglage = reglage
        cle = ORDRE[0] if reglage == TOUR_A_TOUR else reglage
        self.changer(cle)

    def changer(self, cle):
        if cle == self.cle and self.prete:
            return
        self.couper()
        self.cle, self.m = cle, MORCEAUX[cle]
        self.t_morceau = 0.0
        self.prec = 3
        if self.ok:
            self.preparer()

    # ------------------------------------------------------------ synthèse
    def son(self, echantillons):
        """liste de flottants [-1, 1] -> pygame.Sound au format du mélangeur"""
        if self.format in (-16, 16):
            a = array("h", (int(v * 32000) for v in echantillons))
        else:
            a = array("f", echantillons)
        if self.canaux == 2:
            b = array(a.typecode, bytes(len(a) * 2 * a.itemsize))
            b[0::2] = a
            b[1::2] = a
            a = b
        return pygame.mixer.Sound(buffer=a.tobytes())

    def boucle_nappe(self, note):
        """2 s de son tenu, nombre entier de périodes pour boucler sans clic ; l'enveloppe est faite par le mélangeur.

        Fréquences au demi-hertz près (moins de 4 centièmes de ton d'écart), désaccord très lent (0,5 Hz)
        et plus faible dans le grave, pour éviter le battement qui « ronronne »."""
        sr = self.freq
        L = 2 * sr
        f1 = round(freq(note) * 2) / 2
        f2 = f1 + .5
        f3 = 2 * f1
        mix2 = .14 if note < 52 else .30
        w1, w2, w3 = (2 * math.pi * f / sr for f in (f1, f2, f3))
        return self.son([.55 * math.sin(w1 * n) + mix2 * math.sin(w2 * n) + .06 * math.sin(w3 * n)
                         for n in range(L)])

    def pincement(self, note, duree=1.8, brillance=1.0):
        sr = self.freq
        f = freq(note)
        w = 2 * math.pi * f / sr
        k = 4.2 / (sr * duree)
        att = int(sr * .004)
        b2, b3 = .32 * brillance, .12 * brillance
        out = []
        for n in range(int(sr * duree)):
            env = math.exp(-k * n) * (n / att if n < att else 1.0)
            x = w * n
            out.append(env * .55 * (math.sin(x) + b2 * math.sin(2 * x) * math.exp(-k * 2 * n) + b3 * math.sin(3 * x) * math.exp(-k * 3 * n)))
        return self.son(out)

    def tambour(self):
        """Un coup de tambour grave : un « boum » qui descend, plus un peu de souffle."""
        sr = self.freq
        rng = random.Random(3)
        out = []
        for n in range(int(sr * .5)):
            t = n / sr
            f = 55 + 60 * math.exp(-t * 18)
            out.append(.8 * math.exp(-t * 9) * math.sin(2 * math.pi * f * t) + .12 * math.exp(-t * 40) * (rng.random() * 2 - 1))
        return self.son(out)

    def synthetiser(self, cle):
        m = MORCEAUX[cle]
        try:
            with self.verrou:
                for acc in m["accords"]:
                    for note in acc:
                        if ("n", note) not in self.sons:
                            self.sons[("n", note)] = self.boucle_nappe(note)
                for note in m["basses"]:
                    if ("b", note) not in self.sons:
                        self.sons[("b", note)] = self.pincement(note, 2.2, .35)
                for note in m["gamme"]:
                    if ("m", note, m["brillance"]) not in self.sons:
                        self.sons[("m", note, m["brillance"])] = self.pincement(note, 1.9, m["brillance"])
                if m["tambour"] and ("t",) not in self.sons:
                    self.sons[("t",)] = self.tambour()
            if cle == self.cle:
                self.prete = True
        except Exception:        # pas de son : le jeu continue en silence
            self.ok = False

    # ------------------------------------------------------------ lecture
    def basculer(self):
        self.active = not self.active
        if not self.active:
            self.couper()
        return self.active

    def couper(self):
        for c in self.nappe:
            c.fadeout(800)
        self.nappe = []
        if self.ok:
            for cle, s in list(self.sons.items()):
                if cle[0] in ("m", "b"):
                    s.fadeout(600)
        self.basse = None
        self.demi = -1
        self.t = 0.0

    def jouer(self, cle, volume):
        s = self.sons.get(cle)
        if s is None:
            return None
        c = s.play(loops=-1 if cle[0] == "n" else 0, fade_ms=1500 if cle[0] == "n" else 0)
        if c:
            c.set_volume(volume * self.volume)
        return c

    def maj(self, dt):
        if not (self.ok and self.prete and self.active):
            return
        self.t += dt
        self.t_morceau += dt
        temps = self.m["temps"]
        if self.reglage == TOUR_A_TOUR and self.t_morceau > DUREE_TOUR and (self.demi + 1) % 16 == 0:
            self.changer(ORDRE[(ORDRE.index(self.cle) + 1) % len(ORDRE)])      # à la fin d'un accord
            return
        while self.t >= (self.demi + 1) * temps / 2:
            self.demi += 1
            self.demi_temps(self.demi)

    def frapper_basse(self, note, volume):
        if self.basse is not None:
            self.basse.fadeout(150)
        self.basse = self.jouer(("b", note), volume)

    def demi_temps(self, d):
        m = self.m
        accords, basses, gamme = m["accords"], m["basses"], m["gamme"]
        mesure, pos = divmod(d, 16)          # un accord = 8 temps = 16 demi-temps
        k = mesure % 4
        acc = accords[k]
        if pos == 0:
            for c in self.nappe:
                c.fadeout(1200)        # fondu court : l'accord précédent ne frotte pas contre le suivant
            self.nappe = [c for c in (self.jouer(("n", n), v) for n, v in zip(acc, m["nappe"])) if c]
            self.frapper_basse(basses[k], .30)
        elif pos == 8 and self.rng.random() < .5:
            self.frapper_basse(basses[k], .18)
        if m["tambour"] and mesure > 0 and pos % 4 == 0:     # tambours : temps forts, et un roulement en fin d'accord
            self.jouer(("t",), .34 if pos % 8 == 0 else .2)
        elif m["tambour"] and mesure > 0 and pos in (13, 15) and self.rng.random() < .6:
            self.jouer(("t",), .14)
        # la mélodie se tait un accord sur quatre, et pendant le tout premier
        if mesure == 0 or mesure % 4 == 3 and (mesure // 4) % 2:
            return
        p_fort, p_faible = m["proba"]
        proba = p_fort if pos % 4 == 0 else p_faible
        if self.rng.random() > proba:
            return
        notes_acc = {n % 12 for n in acc}
        choix, poids = [], []
        for idx, n in enumerate(gamme):
            ecart = abs(idx - self.prec)
            if ecart > 3:
                continue
            p = (3.0 if n % 12 in notes_acc else 1.0) * (1.6 if 0 < ecart <= 1 else 1.0 if ecart else .35)
            choix.append(idx)
            poids.append(p)
        self.prec = self.rng.choices(choix, poids)[0]
        self.jouer(("m", gamme[self.prec], m["brillance"]), .30 if pos % 4 == 0 else .22)
