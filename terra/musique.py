"""Musique d'ambiance composée à la volée : nappes d'accords + mélodie de harpe en ré mineur.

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


# Ré mineur : i – VI – III – VII (Rém, Si♭, Fa, Do), accords « ouverts » (tierce et quinte à l'octave
# supérieure) : des tierces serrées dans le grave sonnent boueuses et grondent
ACCORDS = [(50, 57, 65), (46, 53, 62), (53, 60, 69), (48, 55, 64)]
BASSES = [38, 34, 41, 36]
GAMME = [62, 65, 67, 69, 72, 74, 77, 79, 81]      # ré mineur pentatonique, ré4 → la5
TEMPS = .75                                      # durée d'un temps (80 à la noire)


class Musique:
    def __init__(self, active=True):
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
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 2, 1024)
            self.freq, self.format, self.canaux = pygame.mixer.get_init()
            pygame.mixer.set_num_channels(24)
            self.ok = True
        except (pygame.error, NotImplementedError, ImportError):   # pas de son disponible : le jeu reste muet
            return
        threading.Thread(target=self.synthetiser, daemon=True).start()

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

    def synthetiser(self):
        try:
            for acc in ACCORDS:
                for note in acc:
                    if ("n", note) not in self.sons:
                        self.sons[("n", note)] = self.boucle_nappe(note)
            for note in BASSES:
                self.sons[("b", note)] = self.pincement(note, 2.2, .35)
            for note in GAMME:
                self.sons[("m", note)] = self.pincement(note, 1.9)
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
            for n in GAMME:
                s = self.sons.get(("m", n))
                if s:
                    s.fadeout(600)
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
        while self.t >= (self.demi + 1) * TEMPS / 2:
            self.demi += 1
            self.demi_temps(self.demi)

    def frapper_basse(self, note, volume):
        if self.basse is not None:
            self.basse.fadeout(150)
        self.basse = self.jouer(("b", note), volume)

    def demi_temps(self, d):
        mesure, pos = divmod(d, 16)          # un accord = 8 temps = 16 demi-temps
        k = mesure % 4
        acc = ACCORDS[k]
        if pos == 0:
            for c in self.nappe:
                c.fadeout(1200)        # fondu court : l'accord précédent ne frotte pas contre le suivant
            self.nappe = [c for c in (self.jouer(("n", n), v) for n, v in zip(acc, (.15, .12, .10))) if c]
            self.frapper_basse(BASSES[k], .30)
        elif pos == 8 and self.rng.random() < .5:
            self.frapper_basse(BASSES[k], .18)
        # la mélodie se tait un accord sur quatre, et pendant le tout premier
        if mesure == 0 or mesure % 4 == 3 and (mesure // 4) % 2:
            return
        proba = .5 if pos % 4 == 0 else .22
        if self.rng.random() > proba:
            return
        notes_acc = {n % 12 for n in acc}
        choix, poids = [], []
        for idx, n in enumerate(GAMME):
            ecart = abs(idx - self.prec)
            if ecart > 3:
                continue
            p = (3.0 if n % 12 in notes_acc else 1.0) * (1.6 if 0 < ecart <= 1 else 1.0 if ecart else .35)
            choix.append(idx)
            poids.append(p)
        self.prec = self.rng.choices(choix, poids)[0]
        self.jouer(("m", GAMME[self.prec]), .30 if pos % 4 == 0 else .22)
