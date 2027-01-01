"""Réglages du joueur (musique, niveau de détail, touches), gardés d'une partie à l'autre dans un petit
fichier JSON : dossier de configuration de l'utilisateur sur PC, stockage privé de l'application sur Android."""
import json
import os
import sys

import pygame

from .plateforme import ANDROID
from .langues import CODES as LANGUES_CODES, langue_systeme, regler as regler_langue, tr

DETAILS = ["faible", "moyen", "eleve"]
NOMS_DETAILS = {"faible": "faible", "moyen": "moyen", "eleve": "élevé"}
# rythme de la partie : (code, libellé, facteur)
NAISSANCES = [("normales", "normales", 1.0), ("lentes", "lentes (×1,5)", 1.5), ("tres_lentes", "très lentes (×2)", 2.0),
              ("rares", "rares (×3)", 3.0)]             # facteur appliqué au temps entre deux naissances
VITESSES = [("tres_lente", "très lente (50 %)", .5), ("lente", "lente (75 %)", .75), ("normale", "normale (100 %)", 1.0),
            ("rapide", "rapide (150 %)", 1.5)]          # vitesse de tout le jeu

# (action, libellé, touche par défaut) ; "k:<code>" = touche (selon la disposition du clavier),
# "s:<code>" = position physique (les chiffres du haut, qu'on soit en AZERTY ou en QWERTY)
ACTIONS = [
    ("haut", "Curseur vers le haut", f"k:{pygame.K_z}"),
    ("bas", "Curseur vers le bas", f"k:{pygame.K_s}"),
    ("gauche", "Curseur à gauche", f"k:{pygame.K_q}"),
    ("droite", "Curseur à droite", f"k:{pygame.K_d}"),
    ("elever", "Élever la terre", f"k:{pygame.K_e}"),
    ("abaisser", "Abaisser la terre", f"k:{pygame.K_a}"),
    ("lancer", "Lancer le pouvoir choisi", f"k:{pygame.K_RETURN}"),
    ("maison", "Habitation suivante", f"k:{pygame.K_TAB}"),
    ("p0", "Pouvoir : modeler", f"s:{pygame.KSCAN_1}"),
    ("p1", "Pouvoir : séisme", f"s:{pygame.KSCAN_2}"),
    ("p2", "Pouvoir : appel aux armes", f"s:{pygame.KSCAN_3}"),
    ("p3", "Pouvoir : marécage", f"s:{pygame.KSCAN_4}"),
    ("p4", "Pouvoir : montagne", f"s:{pygame.KSCAN_5}"),
    ("p5", "Pouvoir : chevalier", f"s:{pygame.KSCAN_6}"),
    ("p6", "Pouvoir : déluge", f"s:{pygame.KSCAN_7}"),
    ("p7", "Pouvoir : Armageddon", f"s:{pygame.KSCAN_8}"),
    ("pause", "Pause", f"k:{pygame.K_SPACE}"),
    ("zoom_plus", "Zoom avant", f"k:{pygame.K_PAGEUP}"),
    ("zoom_moins", "Zoom arrière", f"k:{pygame.K_PAGEDOWN}"),
    ("aide", "Aide", f"k:{pygame.K_F1}"),
    ("territoire", "Montrer le territoire", f"k:{pygame.K_t}"),
    ("grille", "Grille du terrain", f"k:{pygame.K_g}"),
    ("musique", "Musique oui / non", f"k:{pygame.K_m}"),
    ("nouvelle", "Nouvelle île (deux fois)", f"k:{pygame.K_n}"),
]
DEFAUTS_TOUCHES = {a: d for a, _, d in ACTIONS}
# touches qui marchent toujours, en plus : on ne peut pas les réattribuer
RESERVEES = {pygame.K_ESCAPE, pygame.K_F11, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN}

NOMS_TOUCHES = {"return": "Entrée", "tab": "Tab", "space": "Espace", "backspace": "Retour arrière",
                "page up": "Page préc.", "page down": "Page suiv.", "left shift": "Maj gauche",
                "right shift": "Maj droite", "left ctrl": "Ctrl gauche", "right ctrl": "Ctrl droite",
                "delete": "Suppr", "insert": "Inser", "home": "Origine", "end": "Fin", "keypad enter": "Entrée (pavé)"}


def dossier():
    if ANDROID:
        return os.environ.get("ANDROID_PRIVATE") or os.getcwd()
    if sys.platform.startswith("win"):
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "TerraDivina")
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "terra-divina")


class Parametres:
    def __init__(self, chemin=None):
        self.chemin = chemin or os.path.join(dossier(), "parametres.json")
        self.musique = "ile"
        self.musique_active = True
        self.details = "faible" if ANDROID else "moyen"
        self.touches = dict(DEFAUTS_TOUCHES)
        self.langue = langue_systeme()       # la langue de l'appareil, si le jeu la connaît
        self.naissances = "normales"
        self.vitesse = "normale"
        self.charger()
        regler_langue(self.langue)

    def charger(self):
        try:
            with open(self.chemin, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return
        if isinstance(d.get("musique"), str):
            self.musique = d["musique"]
        self.musique_active = bool(d.get("musique_active", True))
        if d.get("details") in DETAILS:
            self.details = d["details"]
        if d.get("langue") in LANGUES_CODES:
            self.langue = d["langue"]
        if d.get("naissances") in [c for c, _, _ in NAISSANCES]:
            self.naissances = d["naissances"]
        if d.get("vitesse") in [c for c, _, _ in VITESSES]:
            self.vitesse = d["vitesse"]
        for a, v in (d.get("touches") or {}).items():
            if a in DEFAUTS_TOUCHES and isinstance(v, str) and v[:2] in ("k:", "s:") and v[2:].isdigit():
                self.touches[a] = v

    def enregistrer(self):
        try:
            os.makedirs(os.path.dirname(self.chemin), exist_ok=True)
            with open(self.chemin, "w", encoding="utf-8") as f:
                json.dump({"musique": self.musique, "musique_active": self.musique_active,
                           "details": self.details, "langue": self.langue,
                           "naissances": self.naissances, "vitesse": self.vitesse, "touches": self.touches}, f, ensure_ascii=False, indent=1)
        except OSError:
            pass                    # pas de disque inscriptible : les réglages valent pour cette séance

    # ------------------------------------------------------------ touches
    def est(self, e, action):
        """L'événement clavier `e` correspond-il à l'action ?"""
        t = self.touches.get(action, "")
        if t.startswith("k:"):
            return e.key == int(t[2:])
        if t.startswith("s:"):
            return getattr(e, "scancode", -1) == int(t[2:])
        return False

    def tenue(self, action, pressees):
        """La touche de l'action est-elle enfoncée (pour les actions qui se répètent) ?"""
        t = self.touches.get(action, "")
        if t.startswith("k:"):
            try:
                return bool(pressees[int(t[2:])])
            except (IndexError, KeyError):
                return False
        return False

    def attribuer(self, action, e):
        """Donne à l'action la touche pressée ; si une autre action l'avait, elles échangent leurs touches."""
        if e.key in RESERVEES:
            return False
        nouvelle = f"k:{e.key}" if e.key else f"s:{e.scancode}"
        ancienne = self.touches[action]
        for a, v in self.touches.items():
            if a != action and (v == nouvelle or self.meme_touche(v, e)):
                self.touches[a] = ancienne
        self.touches[action] = nouvelle
        self.enregistrer()
        return True

    @staticmethod
    def meme_touche(v, e):
        return v.startswith("s:") and getattr(e, "scancode", -1) == int(v[2:])

    def nom(self, action):
        t = self.touches.get(action, "")
        if t.startswith("s:"):
            chiffres = {pygame.KSCAN_1 + k: str(k + 1) for k in range(9)}
            return chiffres.get(int(t[2:]), tr("touche {n}", n=t[2:]))
        try:
            n = pygame.key.name(int(t[2:]))
        except (ValueError, pygame.error):
            return "?"
        if n[:1] == "f" and n[1:].isdigit():
            return n.upper()
        return tr(NOMS_TOUCHES.get(n, n.upper() if len(n) == 1 else n)) or "?"

    @staticmethod
    def _choix(liste, code):
        return next((x for x in liste if x[0] == code), liste[0])

    def facteur_naissances(self):
        return self._choix(NAISSANCES, self.naissances)[2]

    def facteur_vitesse(self):
        return self._choix(VITESSES, self.vitesse)[2]

    def nom_naissances(self):
        return self._choix(NAISSANCES, self.naissances)[1]

    def nom_vitesse(self):
        return self._choix(VITESSES, self.vitesse)[1]

    def suivant(self, quoi):
        liste = NAISSANCES if quoi == "naissances" else VITESSES
        codes = [c for c, _, _ in liste]
        setattr(self, quoi, codes[(codes.index(getattr(self, quoi)) + 1) % len(codes)])
        self.enregistrer()

    def changer_langue(self, code):
        self.langue = code if code in LANGUES_CODES else "fr"
        regler_langue(self.langue)
        self.enregistrer()

    def remettre_touches(self):
        self.touches = dict(DEFAUTS_TOUCHES)
        self.enregistrer()
