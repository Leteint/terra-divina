"""Boucle principale : menu, parties (solo contre l'IA, réseau local, bac à sable)."""
import math
import random
import socket
import threading

import pygame

from .regles import (DUREE_ARMAGEDDON, N, W, H, FPS, MAXH, ZOOM_MIN, ZOOM_MAX, SURF_W, SURF_H, CAMPS, DEPARTS, NOMS_PEUPLES, MAX_CAMPS,
                     POUVOIRS, MODELER, SEISME, APPEL, MARAIS, MONTAGNE, CHEVALIER, DELUGE, ARMAGEDDON, NIVEAUX,
                     CADENCE_RESEAU, PORT_TCP, FORCE_NIVEAU, COTE_EMPRISE, clamp)
from .monde import Monde
from .ia import IA
from .musique import Musique, NOMS as NOMS_MUSIQUES, ORDRE as ORDRE_MUSIQUES, TOUR_A_TOUR
from .parametres import Parametres, ACTIONS as ACTIONS_TOUCHES, DETAILS, NOMS_DETAILS
from .plateforme import ANDROID, nom_appareil, autoriser_diffusion
from . import reseau
from .rendu import Rendu, iso, inverse_iso, MER_PROFONDE, teinte, melange, sprite_habitation, rang_force, RANGS
from .langues import tr, tr_msg, msg, NOM_LANGUE, CODES as LANGUES_CODES
from .documentation import pages_documentation, dessiner_page
from .interface import (panneau, texte, titre_dore, icone_flamme, icone_peuple, icone_maison, icone_pouvoir,
                        Bouton, Saisie, OR, OR_SOMBRE, TEXTE, GRIS, ENCRE, texte_largeur)

ROUGE_ERREUR = (255, 120, 100)
VERT = (150, 230, 140)
DESCRIPTIONS = [
    "Clic gauche ou E : élever · clic droit ou A : abaisser",
    "Clic ou Entrée : la terre tremble autour du point visé (détruit les habitations)",
    "Clic ou Entrée : plantez le drapeau — vos fidèles s'y rassemblent et attaquent",
    "Clic : un marécage sur la zone visée, même chez l'ennemi (il engloutit les fidèles)",
    "Clic : une montagne surgit sur la zone visée, même hors de votre territoire",
    "Clic : point de rassemblement, vos fidèles s'y unissent en un chevalier · relancer (6) : il part raser l'ennemi",
    "Clic n'importe où : les eaux montent, tout le relief descend d'un niveau",
    "Éclate aussitôt au centre, puis plus aucun pouvoir — le peuple à la plus grande force totale (pas la foi) l'emporte",
]
ACTIONS = {SEISME: "seisme", APPEL: "appel", MARAIS: "marais", MONTAGNE: "montagne",
           CHEVALIER: "chevalier", DELUGE: "deluge", ARMAGEDDON: "armageddon"}   # pouvoir -> nom de l'action (aussi sur le réseau)
OUTILS_TACTILES = [  # (nom, outil, sens) : barre d'outils du téléphone
    ("Élever", MODELER, 1), ("Abaisser", MODELER, -1),
    ("Séisme", SEISME, 0), ("Appel", APPEL, 0), ("Marécage", MARAIS, 0), ("Montagne", MONTAGNE, 0),
    ("Chevalier", CHEVALIER, 0), ("Déluge", DELUGE, 0), ("Armageddon", ARMAGEDDON, 0),
]
APPUI_BREF = .45      # toucher plus court : une action (au relâcher)
APPUI_LONG = .65      # doigt posé sans bouger plus longtemps : action longue (Élever -> retirer de la terre)
GLISSE = 22           # pixels de déplacement au-delà desquels le doigt fait défiler la vue (pas d'action)
REPOS_GESTE = .3      # après un glisser ou un pincement, les touchers sont ignorés ce temps-là

FLECHES = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}   # toujours actives
SENS = {"gauche": (-1, 0), "droite": (1, 0), "haut": (0, -1), "bas": (0, 1)}   # touches réglables
POUVOIR_KP = {getattr(pygame, f"K_KP{k + 1}"): k for k in range(8)}          # pavé numérique, toujours actif


# ====================================================================== caméra
class Camera:
    def __init__(self):
        self.zoom = 1.0
        self.x = self.y = 0.0

    def centrer(self, wx, wy):
        self.x, self.y = wx - W / 2 / self.zoom, wy - H / 2 / self.zoom
        self.borner()

    def zoomer(self, facteur, mx=W / 2, my=H / 2):
        avant = self.zoom
        self.zoom = clamp(round(self.zoom * facteur, 3), ZOOM_MIN, ZOOM_MAX)
        if self.zoom != avant:
            self.x += mx / avant - mx / self.zoom
            self.y += my / avant - my / self.zoom
            self.borner()

    def borner(self):
        vw, vh = W / self.zoom, H / self.zoom
        for attr, taille, vue in (("x", SURF_W, vw), ("y", SURF_H, vh)):
            lo, hi = -150 / self.zoom, taille - vue + 150 / self.zoom
            setattr(self, attr, (taille - vue) / 2 if lo > hi else clamp(getattr(self, attr), lo, hi))

    def vers_monde(self, mx, my):
        return self.x + mx / self.zoom, self.y + my / self.zoom

    def vue(self):
        return pygame.Rect(int(self.x) - 2, int(self.y) - 2, int(W / self.zoom) + 6, int(H / self.zoom) + 6)


class Compositeur:
    """Dessine la vue de la caméra à l'écran : directement à 100 % et au-delà (à la résolution de l'écran),
    via une image plus grande réduite en dessous de 100 % (et, en détails faibles, une image plus petite agrandie
    au-delà)."""

    def __init__(self):
        self.tampon = None

    def dessiner(self, ecran, rendu, cam, secousse, **kw):
        z = cam.zoom
        ox = math.floor(cam.x + secousse[0])
        oy = math.floor(cam.y + secousse[1])
        if z > 1.001 and rendu.niveau >= 1:     # agrandi (détails moyens ou élevés) : dessiné directement
            # à la résolution de l'écran ; en détails faibles, l'image à 100 % est simplement agrandie (plus rapide)
            rendu.dessiner(kw.pop("monde"), kw.pop("t"), ecran, (cam.x + secousse[0], cam.y + secousse[1]),
                           zoom=z, echelle=z, **kw)
            if rendu.niveau >= 2:
                ecran.blit(rendu.voile_ecran((W, H)), (0, 0))
            return
        if abs(z - 1) < 1e-3:
            rendu.dessiner(kw.pop("monde"), kw.pop("t"), ecran, (ox, oy), zoom=z, **kw)
            if rendu.niveau >= 2:
                ecran.blit(rendu.voile_ecran((W, H)), (0, 0))
            return
        taille = (max(1, round(W / z)), max(1, round(H / z)))
        if self.tampon is None or self.tampon.get_size() != taille:
            self.tampon = pygame.Surface(taille).convert() if pygame.display.get_surface() else pygame.Surface(taille)
        rendu.dessiner(kw.pop("monde"), kw.pop("t"), self.tampon, (ox, oy), zoom=z, **kw)
        pygame.transform.scale(self.tampon, (W, H), ecran)
        if rendu.niveau >= 2:
            ecran.blit(rendu.voile_ecran((W, H)), (0, 0))


# ====================================================================== partie
class Partie:
    """mode : "solo" (contre l'IA), "bac" (bac à sable), "hote" (joue les bleus face à un joueur du réseau),
    "serveur" (ne joue pas : deux joueurs du réseau s'affrontent), "client" ou "demo" (fond du menu)."""

    def __init__(self, app, mode, niveau_ia="normal", connexion=None, hote=None, camp=None, peuples=2, equipes=False):
        self.app = app
        self.mode = mode
        self.peuples = peuples              # nombre de peuples (2 à 4)
        self.equipes = equipes and peuples == 4   # 2 contre 2 : bleus + verts contre rouges + jaunes
        self.niveau_ia = niveau_ia
        self.connexion = connexion
        self.hote = hote
        self.camp = camp if camp is not None else (1 if mode == "client" else 0)
        self.liens = list(hote.liens) if hote is not None else []      # (camp, connexion) des joueurs distants
        self.rendu = Rendu(app.param.details)
        self.compositeur = Compositeur()
        self.cam = Camera()
        self.outil = MODELER
        self.pause = False
        self.aide = mode in ("solo", "bac", "hote", "client")
        self.spectateur = mode == "serveur"
        self.t_aide = 14.0
        self.territoire = True
        self.messages = []
        self.t = 0.0
        self.repete = 0.0
        self.t_reseau = 0.0
        self.version_envoyee = -1
        self.tampon_eff, self.tampon_evt = [], []
        self.interp = {}                    # client : id -> (x0, y0, x1, y1)
        self.t_interp = 0.0
        self.attente_etat = mode == "client"
        self.perdu = False
        self.gagnant_vu = None
        self.t_fin = 0.0
        self.clavier = False                # True : on vise avec le curseur clavier, pas la souris
        self.kc = None                      # sommet visé au clavier
        self.t_dep = 0.0                    # répétition des déplacements du curseur
        self.t_act = 0.0                    # répétition des actions maintenues (E, A, R)
        self.t_n = -9.0                     # N doit être pressée deux fois
        self.i_maison = 0
        self.outil_t = 0                    # outil choisi dans la barre tactile
        self.doigts = {}                    # id -> [x, y, x0, y0, t0, bougé, interface]
        self.pincement = None               # (distance initiale, zoom initial)
        self.t_tenu = 0.0
        self.t_geste = -9.0
        self.nouvelle_partie()

    # ------------------------------------------------------------ mise en place
    def nouvelle_partie(self):
        self.retro = None
        self.t_retro = 0.0
        self.graphe = None
        if self.mode == "client":
            self.monde = Monde(generer=False)
            self.monde.sales = None
        else:
            self.monde = Monde(camps=1 if self.mode == "bac" else self.peuples, influence=self.mode != "bac",
                               equipes=self.equipes and self.mode != "bac")
            self.monde.lenteur = self.app.param.facteur_naissances()
        self.vitesse = self.app.param.facteur_vitesse() if self.mode != "demo" else 1.0
        self.ias = []
        if self.mode == "solo":
            self.ias = [IA(self.monde, c, self.niveau_ia) for c in range(1, self.peuples)]
        elif self.mode in ("serveur", "hote"):  # places libres ou joueur parti : l'ordinateur joue
            presents = {c for c, _ in self.liens} | ({0} if self.mode == "hote" else set())
            self.ias = [IA(self.monde, c, "normal") for c in range(self.peuples) if c not in presents]
        elif self.mode == "demo":
            self.ias = [IA(self.monde, 0, "difficile"), IA(self.monde, 1, "difficile")]
            for ia in self.ias:
                ia.t_attaque = 60
        self.rendu.version = -1
        self.rendu.terrain = None
        self.gagnant_vu = None
        self.t_fin = 0.0
        fx, fy = self.monde.departs[min(self.camp, len(self.monde.departs) - 1)] if self.mode != "bac" else (.5, .5)
        self.cam.zoom = 1.0 if self.mode != "demo" else .9
        self.cam.centrer(*iso(fx * N, fy * N, 3))
        self.version_envoyee = -1
        self.kc = (int(fx * N), int(fy * N))
        if self.mode in ("solo", "hote", "client", "serveur"):
            n = self.monde.ncamps
            if self.monde.en_equipes:
                self.dire("Deux contre deux : bleus et verts contre rouges et jaunes", OR, 9)
            elif n > 2:
                self.dire(msg("{n} peuples, chacun sur son île : le dernier en vie l'emporte", n=n), OR, 9)
            self.dire("Élevez la terre dans la mer pour jeter un pont vers l'ennemi", OR, 9)

    def dire(self, txt, col=OR, duree=3.5):
        txt = tr_msg(txt)                   # texte français ou [modèle, valeurs] -> langue choisie
        self.messages = [m for m in self.messages if m[0] != txt][-3:]
        self.messages.append([txt, col, duree])

    # ------------------------------------------------------------ actions
    def appliquer(self, camp, typ, i, j, d=0):
        m = self.monde
        if typ == "agir":
            return m.agir(camp, i, j, 1 if d > 0 else -1)
        if typ == "seisme":
            return m.seisme(camp, i, j)
        if typ == "appel":
            return m.appel(camp, i, j)
        if typ in ("marais", "montagne", "chevalier", "deluge", "armageddon"):
            return {"marais": m.marecage, "montagne": m.montagne, "chevalier": m.chevalier,
                    "deluge": m.deluge, "armageddon": m.armageddon_}[typ](camp, i, j)
        return None

    def executer(self, typ, i, j, d=0):
        if self.spectateur:
            self.dire("Ce PC sert la partie : il ne joue pas", GRIS, 1.5)
            return
        if self.camp in self.monde.elimines:
            self.dire("Votre peuple a disparu : vous regardez la suite", GRIS, 2)
            return
        if self.mode == "client":
            if self.connexion and self.connexion.vivante:
                self.connexion.envoyer({"t": typ, "i": i, "j": j, "d": d})
            return
        err = self.appliquer(self.camp, typ, i, j, d)
        if err:
            self.dire(err, ROUGE_ERREUR, 2)

    def sommet_sous(self, mx, my):
        m = self.monde
        wx, wy = self.cam.vers_monde(mx, my)
        best, bd = None, 20 ** 2
        vus = set()
        for h in range(MAXH + 1):
            fi, fj = inverse_iso(wx, wy, h)
            for a in range(int(fi) - 1, int(fi) + 3):
                for b in range(int(fj) - 1, int(fj) + 3):
                    if not (0 <= a <= N and 0 <= b <= N) or (a, b) in vus:
                        continue
                    vus.add((a, b))
                    x, y = iso(a, b, m.h[a][b])
                    d = (x - wx) ** 2 + (y - wy) ** 2 - (a + b) * .5   # à distance égale, le plus en avant
                    if d < bd:
                        best, bd = (a, b), d
        return best

    def habitation_sous(self, mx, my):
        wx, wy = self.cam.vers_monde(mx, my)
        m = self.monde
        best, bd = None, 1e9
        for hab in m.habitations.values():
            cx, cy = hab.centre()
            x, y = iso(cx, cy, m.h[hab.i][hab.j])
            c = COTE_EMPRISE[hab.niveau]
            if abs(wx - x) < 13 * c and -26 - hab.niveau * 6 - c * 6 < wy - y < 6 * c:
                d = abs(wx - x) + abs(wy - y + 8)
                if d < bd:
                    best, bd = hab, d
        return best

    # ------------------------------------------------------------ zones d'interface
    def rect_outil(self, k):
        return pygame.Rect(12 + k * 92, H - 100, 84, 88)

    def rect_menu(self):
        return pygame.Rect(W - 78, 64, 66, 50)

    def rects_pause(self):
        return pygame.Rect(W // 2 - 170, H // 2 + 10, 340, 60), pygame.Rect(W // 2 - 170, H // 2 + 86, 340, 60)

    def rect_pouvoir(self, k):
        return pygame.Rect(14 + k * 78, H - 86, 70, 70)

    def rect_mini(self):
        return pygame.Rect(W - 252, H - 150, 240, 138)

    def clic_interface(self, pos, bouton):
        for k in range(len(POUVOIRS)):
            if self.rect_pouvoir(k).collidepoint(pos):
                self.choisir_outil(k)
                return True
        r = self.rect_mini()
        if r.collidepoint(pos):
            k = (r.w - 10) / SURF_W
            self.cam.centrer((pos[0] - r.x - 5) / k, (pos[1] - r.y - 5) / k)
            return True
        return False

    def choisir_outil(self, k):
        """Choisir un pouvoir. L'Armageddon ne se vise pas : il éclate aussitôt au centre de la carte."""
        if k == CHEVALIER and self.monde.rassemblement[self.camp] is not None:
            self.outil, self.outil_t = MODELER, 0   # rassemblement en cours : on envoie le chevalier au combat
            self.executer("chevalier", 0, 0)
            return
        if k == ARMAGEDDON:
            self.outil, self.outil_t = MODELER, 0
            if self.monde.gagnant is None and not self.perdu and not self.attente_etat:
                self.executer("armageddon", N // 2, N // 2)
        else:
            self.outil = k

    def action_souris(self, bouton, pos):
        if self.monde.gagnant is not None or self.perdu or self.attente_etat:
            return
        s = self.sommet_sous(*pos)
        if s is None:
            return
        if self.outil == MODELER:
            self.executer("agir", s[0], s[1], 1 if bouton == 1 else -1)
        elif bouton == 3:
            self.outil = MODELER
        else:
            self.executer(ACTIONS[self.outil], s[0], s[1])
            self.outil = MODELER

    # ------------------------------------------------------------ événements
    def evenement(self, e):
        if e.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
            self.app.tactile = True
            self.doigt(e)
            return
        if getattr(e, "touch", False) and e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP,
                                                    pygame.MOUSEMOTION, pygame.MOUSEWHEEL):
            return                          # clic simulé par Android à partir d'un doigt : déjà traité
        if e.type == pygame.KEYDOWN:
            k = e.key
            P = self.app.param
            sens = self.sens_touche(e)
            if sens:
                self.passer_clavier()
                self.deplacer_curseur(appuyee=sens)
                self.t_dep = .28
                return
            act = next((a for a in ("elever", "abaisser", "lancer") if P.est(e, a)), None)
            if act is None and k in (pygame.K_KP_ENTER, pygame.K_BACKSPACE):
                act = "lancer" if k == pygame.K_KP_ENTER else "abaisser"
            if act:
                self.passer_clavier()
                self.action_clavier(act)
                self.t_act = .35
                return
            if P.est(e, "maison"):
                self.passer_clavier()
                self.maison_suivante(-1 if e.mod & pygame.KMOD_SHIFT else 1)
                return
            if k == pygame.K_ESCAPE and self.app.tactile and self.mode != "client" and self.monde.gagnant is None:
                self.pause = not self.pause     # bouton « retour » du téléphone : pause (on quitte depuis la pause)
                return
            if k == pygame.K_ESCAPE:
                if self.outil != MODELER:
                    self.outil = MODELER
                else:
                    self.quitter()
                return
            pouvoir = next((n for n in range(8) if P.est(e, f"p{n}")), POUVOIR_KP.get(k))
            if P.est(e, "pause"):
                if self.mode == "client":
                    if self.connexion:
                        self.connexion.envoyer({"t": "pause"})
                else:
                    self.pause = not self.pause
            elif P.est(e, "nouvelle") and self.mode != "client":
                if self.t - self.t_n < 2.5 or self.monde.gagnant is not None:
                    self.nouvelle_partie()
                    self.dire("Nouvelle île !")
                else:
                    self.t_n = self.t
                    self.dire(msg("Encore {t} : nouvelle île", t=P.nom("nouvelle")), OR, 2.5)
            elif P.est(e, "aide"):
                self.aide = not self.aide
                self.t_aide = 1e9
            elif P.est(e, "grille"):
                self.rendu.grille = not self.rendu.grille
                self.rendu.terrain = None
                self.rendu.version = -1
                self.monde.sales = None
            elif P.est(e, "territoire"):
                self.territoire = not self.territoire
            elif pouvoir is not None:
                self.choisir_outil(pouvoir)
            elif P.est(e, "zoom_plus") or k in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS):
                self.cam.zoomer(1.25)
            elif P.est(e, "zoom_moins") or k in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.cam.zoomer(1 / 1.25)
            elif k in (pygame.K_HOME, pygame.K_KP0):
                self.cam.zoomer(1 / self.cam.zoom)
            elif k == pygame.K_F11:
                pygame.display.toggle_fullscreen()
        elif e.type == pygame.MOUSEMOTION and self.clavier and abs(e.rel[0]) + abs(e.rel[1]) > 6:
            self.clavier = False
        elif e.type == pygame.MOUSEWHEEL and e.y:
            mx, my = pygame.mouse.get_pos()
            self.cam.zoomer(1.15 ** e.y, mx, my)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
            if self.monde.gagnant is not None and self.t_fin > 1 and self.mode != "client" and e.button == 1:
                self.nouvelle_partie()
                return
            if not self.clic_interface(e.pos, e.button):
                self.clavier = False
                self.action_souris(e.button, e.pos)
                self.repete = .35

    # ------------------------------------------------------------ jeu au doigt
    def doigt(self, e):
        x, y = e.x * W, e.y * H
        d = self.doigts
        if e.type == pygame.FINGERDOWN:
            interface = self.toucher_interface((x, y))
            d[e.finger_id] = [x, y, x, y, self.t, False, interface, None if interface else self.sommet_sous(x, y)]
            if len(d) == 2:
                (ax, ay, *_), (bx, by, *_) = d.values()
                self.pincement = (max(20.0, math.hypot(ax - bx, ay - by)), self.cam.zoom, (ax + bx) / 2, (ay + by) / 2)
                for v in d.values():
                    v[5] = True             # un geste à deux doigts n'est jamais un toucher
            self.t_tenu = APPUI_LONG
        elif e.type == pygame.FINGERMOTION:
            v = d.get(e.finger_id)
            if v is None:
                return
            px, py = v[0], v[1]
            v[0], v[1] = x, y
            if len(d) >= 2 and self.pincement:
                (ax, ay, *_), (bx, by, *_) = list(d.values())[:2]
                dist0, z0, mx0, my0 = self.pincement
                mx, my = (ax + bx) / 2, (ay + by) / 2
                self.cam.zoomer(z0 * math.hypot(ax - bx, ay - by) / dist0 / self.cam.zoom, mx, my)
                self.cam.x -= (mx - mx0) / self.cam.zoom
                self.cam.y -= (my - my0) / self.cam.zoom
                self.pincement = (dist0, z0, mx, my)
                self.cam.borner()
            elif not v[6]:
                if math.hypot(x - v[2], y - v[3]) > GLISSE:
                    v[5] = True
                if v[5]:                    # glisser : déplacer la vue
                    self.cam.x -= (x - px) / self.cam.zoom
                    self.cam.y -= (y - py) / self.cam.zoom
                    self.cam.borner()
        else:
            v = d.pop(e.finger_id, None)
            if len(d) < 2:
                self.pincement = None
            if v is not None and v[5]:
                self.t_geste = self.t     # fin d'un glisser ou d'un pincement
            if v is None or v[6] or v[5] or self.t - self.t_geste < REPOS_GESTE:
                return
            if self.monde.gagnant is not None:
                if self.t_fin > 1 and self.mode != "client":
                    self.nouvelle_partie()
                return
            if self.t - v[4] < APPUI_BREF:  # un toucher bref : on agit une fois
                self.action_tactile((x, y))

    def toucher_interface(self, pos):
        """Toucher sur l'interface (barre d'outils, menu, mini-carte, pause). True si consommé."""
        if self.pause and self.mode != "client":
            r1, r2 = self.rects_pause()
            if r1.collidepoint(pos):
                self.pause = False
            elif r2.collidepoint(pos):
                self.quitter()
            return True
        if self.rect_menu().collidepoint(pos):
            if self.mode == "client":
                self.quitter()
            else:
                self.pause = True
            return True
        for k in range(len(OUTILS_TACTILES)):
            if self.rect_outil(k).collidepoint(pos):
                if OUTILS_TACTILES[k][1] == ARMAGEDDON or (OUTILS_TACTILES[k][1] == CHEVALIER and self.monde.rassemblement[self.camp] is not None):
                    self.choisir_outil(ARMAGEDDON)
                else:
                    self.outil_t = k
                    self.outil = OUTILS_TACTILES[k][1]
                return True
        r = self.rect_mini()
        if r.collidepoint(pos):
            kk = (r.w - 10) / SURF_W
            self.cam.centrer((pos[0] - r.x - 5) / kk, (pos[1] - r.y - 5) / kk)
            return True
        return pos[1] < 64

    def action_tactile(self, pos):
        if self.perdu or self.attente_etat:
            return
        s = self.sommet_sous(*pos)
        if s is None:
            return
        self.kc = s
        nom, outil, sens = OUTILS_TACTILES[self.outil_t]
        if outil == MODELER:
            self.executer("agir", s[0], s[1], sens)
        else:
            self.executer(ACTIONS[outil], s[0], s[1])
            self.outil_t, self.outil = 0, MODELER

    def tactile_maj(self, dt):
        """Doigt posé sans bouger : Élever -> au bout d'un moment on retire de la terre (et on continue) ;
        Abaisser se répète."""
        if len(self.doigts) != 1:
            return
        v = next(iter(self.doigts.values()))
        if v[5] or v[6] or OUTILS_TACTILES[self.outil_t][1] != MODELER:
            return
        self.t_tenu -= dt
        if self.t_tenu <= 0:
            v[4] = -1e9                     # ce n'est plus un toucher bref : rien au relâcher
            s = v[7]                        # le sommet touché au départ (il bouge à l'écran quand on le modèle)
            sens = OUTILS_TACTILES[self.outil_t][2]
            if s is not None and not (self.perdu or self.attente_etat):
                self.kc = s
                self.executer("agir", s[0], s[1], -1)   # Élever ou Abaisser maintenus : on retire
            self.t_tenu = .3

    def anneau_appui(self, ecran):
        """Sur Élever, un anneau se remplit sous le doigt posé : plein, on retire de la terre."""
        if len(self.doigts) != 1 or OUTILS_TACTILES[self.outil_t][1] != MODELER or OUTILS_TACTILES[self.outil_t][2] <= 0:
            return
        v = next(iter(self.doigts.values()))
        if v[5] or v[6]:
            return
        u = (self.t - v[4]) / APPUI_LONG if v[4] > -1e8 else 1.0
        if u < .25:
            return
        r = pygame.Rect(0, 0, 70, 70)
        r.center = (int(v[0]), int(v[1]))
        pygame.draw.circle(ecran, (20, 20, 30), r.center, 35, 3)
        pygame.draw.arc(ecran, (240, 120, 70) if u >= 1 else (255, 226, 150), r, math.pi / 2, math.pi / 2 + 6.283 * min(1, u), 5)

    # ------------------------------------------------------------ jeu au clavier
    def passer_clavier(self):
        if not self.clavier:
            self.clavier = True
            if self.kc is None:
                self.kc = self.sommet_sous(W // 2, H // 2) or (N // 2, N // 2)

    def sens_touche(self, e):
        """Déplacement (dx, dy) demandé par une touche : flèches, ou touches réglées (ZQSD par défaut)."""
        if e.key in FLECHES:
            return FLECHES[e.key]
        return next((d for a, d in SENS.items() if self.app.param.est(e, a)), None)

    def sens_tenus(self, k):
        """Directions dont la touche est enfoncée."""
        out = [d for t, d in FLECHES.items() if k[t]]
        out += [d for a, d in SENS.items() if self.app.param.tenue(a, k)]
        return out

    def deplacer_curseur(self, pas=1, appuyee=None):
        k = pygame.key.get_pressed()
        dx = dy = 0
        for a, b in set(self.sens_tenus(k) + ([appuyee] if appuyee else [])):
            dx, dy = dx + a, dy + b
        dx, dy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
        if not dx and not dy:
            return
        # à l'écran : droite = (+i, -j), bas = (+i, +j)
        di, dj = dx + dy, dy - dx
        di, dj = (di > 0) - (di < 0), (dj > 0) - (dj < 0)
        if k[pygame.K_LSHIFT] or k[pygame.K_RSHIFT]:
            pas = 3
        i, j = self.kc
        self.kc = (int(clamp(i + di * pas, 1, N - 1)), int(clamp(j + dj * pas, 1, N - 1)))

    def action_clavier(self, act):
        """act : "elever", "abaisser" ou "lancer" (le pouvoir choisi)."""
        if self.monde.gagnant is not None:
            if act == "lancer" and self.t_fin > 1 and self.mode != "client":
                self.nouvelle_partie()
            return
        if self.perdu or self.attente_etat or self.kc is None:
            return
        i, j = self.kc
        if act == "abaisser":
            if self.outil != MODELER:
                self.outil = MODELER
            else:
                self.executer("agir", i, j, -1)
        elif act == "elever" or self.outil == MODELER:
            self.outil = MODELER
            self.executer("agir", i, j, 1)
        else:
            self.executer(ACTIONS[self.outil], i, j)
            self.outil = MODELER

    def maison_suivante(self, sens):
        mien = sorted((h for h in self.monde.habitations.values() if h.camp == self.camp),
                      key=lambda h: (-h.niveau, -h.pop, h.i, h.j))
        if not mien:
            return
        self.i_maison = (self.i_maison + sens) % len(mien)
        h = mien[self.i_maison]
        self.kc = (h.i, h.j)
        self.cam.centrer(*iso(h.i + .5, h.j + .5, self.monde.h[h.i][h.j]))

    def clavier_maj(self, dt):
        if not self.clavier or self.kc is None:
            return
        k = pygame.key.get_pressed()
        if self.sens_tenus(k):
            self.t_dep -= dt
            if self.t_dep <= 0:
                self.deplacer_curseur()
                self.t_dep = .065
        for act in ("elever", "abaisser"):
            if self.app.param.tenue(act, k):
                self.t_act -= dt
                if self.t_act <= 0:
                    self.action_clavier(act)
                    self.t_act = .14
                break
        # la caméra suit le curseur
        i, j = self.kc
        x, y = iso(i, j, self.monde.h[i][j])
        z = self.cam.zoom
        sx, sy = (x - self.cam.x) * z, (y - self.cam.y) * z
        ddx = (sx - W * .25 if sx < W * .25 else sx - W * .75 if sx > W * .75 else 0)
        ddy = (sy - 150 if sy < 150 else sy - (H - 210) if sy > H - 210 else 0)
        if ddx or ddy:
            f = min(1.0, dt * 9)
            self.cam.x += ddx * f / z
            self.cam.y += ddy * f / z
            self.cam.borner()

    def ecran_de(self, x, y):
        """Coordonnées monde (cases) -> position à l'écran."""
        px, py = iso(x, y, self.monde.altitude(x, y))
        return (px - self.cam.x) * self.cam.zoom, (py - self.cam.y) * self.cam.zoom

    def fidele_sous(self):
        """Fidèle sous la souris ou sous le curseur clavier (pour sa jauge de force)."""
        if self.app.tactile:
            if len(self.doigts) != 1:
                return None
            v = next(iter(self.doigts.values()))
            if v[6]:
                return None
            mx, my = v[0], v[1]
        elif self.clavier and self.kc:
            i, j = self.kc
            px, py = iso(i, j, self.monde.h[i][j])
            mx, my = (px - self.cam.x) * self.cam.zoom, (py - self.cam.y) * self.cam.zoom
        else:
            if not pygame.mouse.get_focused():
                return None
            mx, my = pygame.mouse.get_pos()
            if self.survol_interface((mx, my)):
                return None
        pos = self.positions_affichees()
        best, bd = None, (18 * max(1.0, self.cam.zoom)) ** 2
        for f in self.monde.fideles:
            x, y = pos.get(f.id, (f.x, f.y)) if pos else (f.x, f.y)
            sx, sy = self.ecran_de(x, y)
            d = (sx - mx) ** 2 + (sy - 12 * self.cam.zoom - my) ** 2
            if d < bd:
                best, bd = f, d
        return best

    def point_vise(self):
        """Sommet visé : curseur clavier ou souris (None si la souris est sur l'interface)."""
        if self.app.tactile:
            return self.kc if self.doigts else None
        if self.clavier:
            return self.kc
        pos = pygame.mouse.get_pos()
        if pygame.mouse.get_focused() and not self.survol_interface(pos):
            return self.sommet_sous(*pos)
        return None

    def quitter(self):
        if self.connexion:
            self.connexion.fermer()
        for _, c in self.liens:
            c.fermer()
        if self.hote:
            self.hote.fermer()
        self.app.aller(Menu(self.app))

    # ------------------------------------------------------------ réseau
    def reseau_hote(self, dt):
        if not self.liens:
            return
        for camp, c in list(self.liens):
            for paquet in c.recus():
                t = paquet.get("t")
                if t == "agir" or t in ACTIONS.values():
                    try:
                        i, j, d = int(paquet.get("i", -1)), int(paquet.get("j", -1)), int(paquet.get("d", 0))
                    except (TypeError, ValueError):
                        continue
                    if 0 <= i <= N and 0 <= j <= N and camp not in self.monde.elimines:
                        err = self.appliquer(camp, t, i, j, d)
                        if err:
                            c.envoyer({"t": "msg", "texte": err})
                elif t == "pause":
                    self.pause = not self.pause
            if not c.vivante:               # un joueur est parti : l'ordinateur prend sa place
                self.liens.remove((camp, c))
                self.ias.append(IA(self.monde, camp, "normal"))
                self.dire(msg("Le joueur des {p} est parti : l'ordinateur prend sa place", p=NOMS_PEUPLES[camp]), ROUGE_ERREUR, 6)
                if self.mode == "hote" and not self.liens:
                    self.mode = "solo"
                    self.connexion = None
        if not self.liens:
            return
        self.t_reseau -= dt
        if self.t_reseau <= 0:
            self.t_reseau = CADENCE_RESEAU
            m = self.monde
            e = m.etat(m.version != self.version_envoyee)
            self.version_envoyee = m.version
            e.update(t="etat", eff=[[a, round(x, 2), round(y, 2), c_] for a, x, y, c_ in self.tampon_eff[-80:]],
                     evt=self.tampon_evt[-10:], pause=self.pause)
            if m.gagnant is not None and self.t_retro <= 0:     # la rétrospective, de temps en temps
                e["retro"] = m.retrospective()
                self.t_retro = 3.0
            self.t_retro -= CADENCE_RESEAU
            self.tampon_eff, self.tampon_evt = [], []
            for _, c in self.liens:
                c.envoyer(e)

    def reseau_client(self, dt):
        c = self.connexion
        for paquet in c.recus():
            t = paquet.get("t")
            if t == "etat":
                self.recevoir_etat(paquet)
            elif t == "msg":
                x = paquet.get("texte", "")
                ok = isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and isinstance(x[1], dict)
                self.dire(x if ok else str(x)[:80], ROUGE_ERREUR, 2)
        if not c.vivante and not self.perdu:
            self.perdu = True
            self.dire("Connexion perdue avec l'hôte — Échap pour revenir au menu", ROUGE_ERREUR, 1e9)

    def recevoir_etat(self, d):
        m = self.monde
        try:
            courant = self.positions_affichees()
            m.charger_etat(d)
        except (KeyError, TypeError, ValueError, IndexError):
            return
        self.interp = {}
        for f in m.fideles:
            x0, y0 = courant.get(f.id, (f.x, f.y))
            if abs(x0 - f.x) + abs(y0 - f.y) > 2:
                x0, y0 = f.x, f.y
            self.interp[f.id] = (x0, y0, f.x, f.y)
        self.t_interp = 0.0
        self.pause = bool(d.get("pause"))
        if isinstance(d.get("retro"), dict):
            self.retro = d["retro"]
            self.graphe = None
        eff = []
        for e in d.get("eff", []):
            try:
                eff.append((str(e[0]), float(e[1]), float(e[2]), int(e[3])))
            except (TypeError, ValueError, IndexError):
                pass
        self.rendu.ajouter_effets(m, eff)
        for camp, txt in d.get("evt", []):
            self.annoncer(camp, txt if isinstance(txt, list) and len(txt) == 2 and isinstance(txt[0], str)
                          and isinstance(txt[1], dict) else str(txt)[:80])
        if self.attente_etat:
            self.attente_etat = False
            fx, fy = m.departs[min(self.camp, len(m.departs) - 1)]
            self.cam.centrer(*iso(fx * N, fy * N, 3))
            self.kc = (int(fx * N), int(fy * N))

    def positions_affichees(self):
        if self.mode != "client":
            return None
        u = clamp(self.t_interp / CADENCE_RESEAU, 0, 1)
        return {k: (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u) for k, (x0, y0, x1, y1) in self.interp.items()}

    def annoncer(self, camp, txt):
        if camp in (-1, self.camp) and self.mode != "demo":
            fr = txt[0] if isinstance(txt, list) else str(txt)
            mauvais = any(mot in fr for mot in ("perdu", "frappe", "disparu"))
            self.dire(txt, ROUGE_ERREUR if mauvais else OR)

    # ------------------------------------------------------------ mise à jour
    def maj(self, dt):
        self.t += dt
        self.t_interp += dt
        self.t_aide -= dt
        if self.t_aide < 0 and self.t_aide > -1:
            self.aide = False
        if self.mode == "demo":
            self.cam.x += math.cos(self.t * .05) * 14 * dt
            self.cam.y += math.sin(self.t * .07) * 9 * dt
            self.cam.borner()
        else:
            self.camera_clavier(dt)
            self.clavier_maj(dt)
            self.tactile_maj(dt)
        b = pygame.mouse.get_pressed()
        if self.mode != "demo" and not self.clavier and self.outil == MODELER and (b[0] or b[2]):
            pos = pygame.mouse.get_pos()
            if not any(self.rect_pouvoir(k).collidepoint(pos) for k in range(len(POUVOIRS))) and not self.rect_mini().collidepoint(pos):
                self.repete -= dt
                if self.repete <= 0:
                    self.action_souris(1 if b[0] else 3, pos)
                    self.repete = .12
        if self.mode == "client":
            self.reseau_client(dt)
        else:
            if not self.pause:
                dt_jeu = dt * self.vitesse          # vitesse globale choisie dans les paramètres
                for ia in self.ias:
                    ia.maj(dt_jeu)
                self.monde.maj(dt_jeu)
            eff, evt = self.monde.vider()
            self.rendu.ajouter_effets(self.monde, eff)
            for camp, txt in evt:
                self.annoncer(camp, txt)
            if self.mode in ("hote", "serveur"):
                self.tampon_eff += eff
                self.tampon_evt += evt
                self.reseau_hote(dt)
        if not self.pause:
            self.rendu.maj(dt)
        for msg in self.messages:
            msg[2] -= dt
        self.messages = [m for m in self.messages if m[2] > 0]
        g = self.monde.gagnant
        if g is not None:
            self.t_fin += dt
            if self.gagnant_vu is None:
                self.gagnant_vu = g
                if self.mode == "demo":
                    pass
            if self.mode == "demo" and self.t_fin > 6:
                self.nouvelle_partie()
        else:
            self.gagnant_vu = None
            self.t_fin = 0.0

    def camera_clavier(self, dt):
        v = 720 * dt / self.cam.zoom
        mx, my = pygame.mouse.get_pos()
        focus = pygame.mouse.get_focused() and self.app.defilement_bord
        focus = focus and not self.clavier
        if focus and mx < 4:
            self.cam.x -= v
        if focus and mx > W - 5:
            self.cam.x += v
        if focus and my < 4:
            self.cam.y -= v
        if focus and my > H - 5:
            self.cam.y += v
        self.cam.borner()

    # ------------------------------------------------------------ dessin
    def dessiner_monde(self, ecran):
        m = self.monde
        curseur = None
        if self.mode != "demo" and m.gagnant is None and not self.attente_etat:
            s = self.point_vise()
            if s:
                permis = m.peut_agir(self.camp, *s) if self.outil == MODELER else True
                curseur = (s[0], s[1], self.outil, permis, self.camp)
        f = self.fidele_sous() if self.mode != "demo" else None
        self.survole = f
        self.compositeur.dessiner(ecran, self.rendu, self.cam, self.rendu.decalage_secousse(self.t), monde=m, t=self.t,
                                  selection=f.id if f else None,
                                  positions=self.positions_affichees(), curseur=curseur, camp_local=self.camp,
                                  territoire=self.territoire and self.mode != "demo")

    def survol_interface(self, pos):
        if pos[1] < 64:
            return True
        if self.app.tactile:
            return (any(self.rect_outil(k).collidepoint(pos) for k in range(len(OUTILS_TACTILES))) or self.rect_mini().collidepoint(pos)
                    or self.rect_menu().collidepoint(pos))
        return any(self.rect_pouvoir(k).collidepoint(pos) for k in range(len(POUVOIRS))) or self.rect_mini().collidepoint(pos)

    def dessiner(self, ecran):
        self.dessiner_monde(ecran)
        if self.mode == "demo":
            return
        self.hud(ecran)

    def hud(self, ecran):
        m = self.monde
        c = self.camp
        coul = CAMPS[c][1]
        duel = m.ncamps > 1
        # ---- bandeau du haut
        panneau(ecran, pygame.Rect(8, 8, W - 16, 48), 205)
        pygame.draw.circle(ecran, CAMPS[c][2], (34, 32), 15)
        pygame.draw.circle(ecran, coul, (34, 32), 12)
        pygame.draw.circle(ecran, OR, (34, 32), 15, 2)
        nom = "Bac à sable" if not duel else tr("Dieu des {p}", p=tr(NOMS_PEUPLES[c]))
        texte(ecran, nom, (56, 14), 15, TEXTE, gras=True)
        rivaux = m.ncamps - 1
        sous = {"solo": tr("contre l'ordinateur ({niv})", niv=tr(self.niveau_ia)) if rivaux <= 1 else
                tr("contre {n} ordinateurs ({niv})", n=rivaux, niv=tr(self.niveau_ia)),
                "hote": "réseau local (hôte)",
                "client": "réseau local", "bac": "aucun adversaire",
                "serveur": "serveur : ce PC regarde la partie"}.get(self.mode, "")
        taille = 12
        while taille > 9 and texte_largeur(sous, taille) > 178:     # certaines langues sont plus longues
            taille -= 1
        texte(ecran, sous, (56, 33 + (12 - taille)), taille, GRIS)
        x = 250
        icone_flamme(ecran, x, 30, 1.2, self.t)
        texte(ecran, f"{m.foi[c]:.0f}", (x + 14, 13), 20, (255, 226, 150), gras=True)
        barre = pygame.Rect(x + 14, 39, 130, 6)
        pygame.draw.rect(ecran, (30, 30, 40), barre, border_radius=3)
        k = clamp(m.foi[c] / 500, 0, 1)
        pygame.draw.rect(ecran, (236, 150, 50), (barre.x, barre.y, int(barre.w * k), barre.h), border_radius=3)
        for _, cout, _ in POUVOIRS[1:]:
            xx = barre.x + int(barre.w * cout / 500)
            pygame.draw.line(ecran, (255, 255, 255), (xx, barre.y - 2), (xx, barre.bottom + 1), 1)
        pop, nh, nf = m.stats(c)
        x = 430
        icone_peuple(ecran, x, 34, coul)
        texte(ecran, f"{pop}", (x + 14, 14), 18, TEXTE, gras=True)
        texte(ecran, "force", (x + 14, 35), 11, GRIS)
        x = 515
        icone_maison(ecran, x, 32, CAMPS[c][3])
        texte(ecran, f"{nh}", (x + 13, 14), 18, TEXTE, gras=True)
        texte(ecran, tr("{n} en route", n=nf), (x + 13, 35), 11, GRIS)
        if duel:                            # part de force de chaque peuple
            ordre = sorted(range(m.ncamps), key=lambda k: (m.equipe[k], k))    # en équipes : alliés côte à côte
            forces = [m.stats(k)[0] for k in range(m.ncamps)]
            tot = sum(forces)
            r = pygame.Rect(720, 22, 300, 16)
            pygame.draw.rect(ecran, (40, 40, 50), r, border_radius=8)
            x0 = r.x
            for n, k in enumerate(ordre):
                f = forces[k]
                w = r.w * (f / tot if tot else 1 / m.ncamps)
                if n == m.ncamps - 1:
                    w = r.right - x0
                if m.en_equipes and n and m.equipe[k] != m.equipe[ordre[n - 1]]:
                    pygame.draw.line(ecran, OR, (int(x0), r.y - 3), (int(x0), r.bottom + 2), 2)
                if w >= 1:
                    pygame.draw.rect(ecran, CAMPS[k][1], (int(x0), r.y, int(w + .5), r.h))
                    if w > 34:
                        texte(ecran, str(f), (int(x0 + w / 2), r.y), 12, (255, 255, 255), gras=True, centre=True)
                x0 += w
            pygame.draw.rect(ecran, OR, r, 1, border_radius=3)
            if m.en_equipes:
                texte(ecran, "Équipes", (r.x - 8, r.y), 12, OR, gras=True, droite=True)
            if m.ncamps == 2:
                texte(ecran, "Bleu", (r.x - 8, r.y), 12, CAMPS[0][1], gras=True, droite=True)
                texte(ecran, "Rouge", (r.right + 8, r.y), 12, CAMPS[1][1], gras=True)
        mm, ss = divmod(int(m.temps), 60)
        texte(ecran, f"{mm:02d}:{ss:02d}", (W - 22, 13), 16, TEXTE, gras=True, droite=True)
        texte(ecran, tr("zoom {z} %", z=f"{self.cam.zoom * 100:.0f}"), (W - 22, 34), 12, GRIS, droite=True)
        if m.armageddon and m.gagnant is None:
            reste = max(0, int(DUREE_ARMAGEDDON - m.t_armageddon))
            texte(ecran, tr("Bataille finale : encore {n} s, puis le plus fort l'emporte", n=reste),
                  (W // 2, 64), 15, (255, 120, 100), gras=True, centre=True)
        # ---- pouvoirs
        souris = pygame.mouse.get_pos() if not self.app.tactile else (-99, -99)
        if self.app.tactile:
            self.barre_tactile(ecran)
        for k, (nom_p, cout, touche) in enumerate(POUVOIRS if not self.app.tactile else ()):
            r = self.rect_pouvoir(k)
            dispo = m.foi[c] >= max(cout, 1) and not m.armageddon
            ras = m.rassemblement[c] if k == CHEVALIER else None
            if ras is not None:
                dispo = True
            choisi = self.outil == k or ras is not None
            panneau(ecran, r, 215, OR if choisi else OR_SOMBRE, 10, (60, 46, 24) if choisi else (16, 20, 34))
            if choisi:
                pygame.draw.rect(ecran, OR, r.inflate(4, 4), 2, border_radius=12)
            icone_pouvoir(ecran, k, (r.centerx, r.centery - 4), dispo)
            texte(ecran, touche, (r.x + 6, r.y + 3), 12, OR, gras=True)
            texte(ecran, "1/sommet" if k == 0 else tr("attaque {n} s", n=int(ras[2])) if ras else str(cout), (r.centerx, r.bottom - 17), 11,
                  (255, 226, 150) if dispo else GRIS, centre=True)
            if r.collidepoint(souris):
                panneau(ecran, pygame.Rect(14, H - 132, max(520, texte_largeur(DESCRIPTIONS[k], 12) + 24), 38), 220)
                texte(ecran, nom_p, (24, H - 128), 14, OR, gras=True)
                texte(ecran, DESCRIPTIONS[k], (24, H - 112), 12, TEXTE)
        # ---- mini-carte
        r = self.rect_mini()
        panneau(ecran, r, 220)
        mini = self.rendu.mini_carte(r.w - 10)
        ecran.blit(mini, (r.x + 5, r.y + 5))
        kk = (r.w - 10) / SURF_W
        for hab in m.habitations.values():
            x, y = iso(hab.i + .5, hab.j + .5, m.h[hab.i][hab.j])
            pygame.draw.rect(ecran, CAMPS[hab.camp][1], (r.x + 5 + x * kk - 1, r.y + 5 + y * kk - 1, 3, 3))
        v = self.cam.vue()
        cadre = pygame.Rect(r.x + 5 + v.x * kk, r.y + 5 + v.y * kk, v.w * kk, v.h * kk).clip(r)
        pygame.draw.rect(ecran, (255, 255, 255), cadre, 1)
        # ---- bulle d'information
        hab = None
        f = getattr(self, "survole", None)
        if f is not None:
            nom = RANGS[rang_force(f.pop)]
            etat = " · au combat !" if f.duel is not None else ""
            txt = tr("{t}{e}", t=tr("{nom} ({p}) · force {f}", nom=tr(nom), p=tr(NOMS_PEUPLES[f.camp]), f=f.pop), e=tr(etat))
            sx, sy = self.ecran_de(f.x, f.y)
            largeur = 18 + texte_largeur(txt, 13)
            bx = clamp(sx + 16, 0, W - largeur)
            by = clamp(sy + 10, 70, H - 120)
            panneau(ecran, pygame.Rect(bx, by, largeur, 26), 225)
            texte(ecran, txt, (bx + 9, by + 5), 13, TEXTE)
        elif self.clavier and self.kc:
            i, j = self.kc
            for a, b in ((i, j), (i - 1, j), (i, j - 1), (i - 1, j - 1)):
                hab = m.occupant(a, b)
                if hab:
                    break
            if hab:
                x, y = iso(i, j, m.h[i][j])
                souris = (int((x - self.cam.x) * self.cam.zoom), int((y - self.cam.y) * self.cam.zoom))
        elif not self.survol_interface(souris):
            hab = self.habitation_sous(*souris)
        if hab is not None:
            if True:
                nomh = NIVEAUX[hab.niveau][0]
                txt = tr("{nom} ({p}) · {pop}/{cap} habitants de force {fh} · force {f}", nom=tr(nomh),
                         p=tr(NOMS_PEUPLES[hab.camp]), pop=hab.pop, cap=NIVEAUX[hab.niveau][2],
                         fh=FORCE_NIVEAU[hab.niveau], f=hab.force())
                largeur = 18 + texte_largeur(txt, 13)
                bx = clamp(souris[0] + 16, 0, W - largeur)
                panneau(ecran, pygame.Rect(bx, souris[1] + 18, largeur, 26), 225)
                texte(ecran, txt, (bx + 9, souris[1] + 23), 13, TEXTE)
        # ---- messages
        y = 70
        for txt, col, vie in self.messages[-4:]:
            a = clamp(vie / .6, 0, 1)
            img = titre_cache(txt, col)
            img.set_alpha(int(255 * a))
            ecran.blit(img, (W // 2 - img.get_width() // 2, y))
            y += 30
        # ---- aide
        if self.aide:
            self.panneau_aide(ecran)
        if self.pause:
            texte(ecran, "PAUSE", (W // 2, H // 2 - 70), 48, OR, serif=True, centre=True)
            if self.app.tactile and self.mode != "client":
                for r, txt in zip(self.rects_pause(), ("Reprendre", "Quitter la partie")):
                    panneau(ecran, r, 235, OR, 12)
                    texte(ecran, txt, (r.centerx, r.centery - 12), 22, (255, 236, 170), gras=True, centre=True)
        if self.attente_etat:
            texte(ecran, "Connexion à l'hôte…", (W // 2, H // 2), 28, OR, serif=True, centre=True)
        if c in m.elimines and m.gagnant is None:
            texte(ecran, "Votre peuple a disparu — votre allié se bat encore   ·   Échap : menu" if m.allies(c) else
                  "Votre peuple a disparu — vous regardez la suite   ·   Échap : menu", (W // 2, H - 122), 18,
                  ROUGE_ERREUR, gras=True, centre=True)
        if m.gagnant is not None:
            self.ecran_fin(ecran)

    def barre_tactile(self, ecran):
        m, c = self.monde, self.camp
        self.anneau_appui(ecran)
        for k, (nom, outil, sens) in enumerate(OUTILS_TACTILES):
            r = self.rect_outil(k)
            cout = POUVOIRS[outil][1]
            dispo = m.foi[c] >= max(cout, 1) and not m.armageddon
            ras = m.rassemblement[c] if outil == CHEVALIER else None
            if ras is not None:
                dispo = True
            choisi = self.outil_t == k or ras is not None
            panneau(ecran, r, 220, OR if choisi else OR_SOMBRE, 12, (60, 46, 24) if choisi else (16, 20, 34))
            if choisi:
                pygame.draw.rect(ecran, OR, r.inflate(4, 4), 3, border_radius=14)
            cx, cy = r.centerx, r.centery - 8
            col = (255, 236, 160) if dispo else GRIS
            if outil != MODELER:
                icone_pouvoir(ecran, outil, (cx, cy), dispo)
            elif sens > 0:
                pygame.draw.polygon(ecran, (110, 170, 80), [(cx - 22, cy + 14), (cx, cy - 4), (cx + 22, cy + 14)])
                pygame.draw.polygon(ecran, col, [(cx - 9, cy - 4), (cx, cy - 18), (cx + 9, cy - 4)])
                pygame.draw.rect(ecran, col, (cx - 3, cy - 5, 6, 8))
            elif sens < 0:
                pygame.draw.polygon(ecran, (110, 170, 80), [(cx - 22, cy + 14), (cx, cy + 2), (cx + 22, cy + 14)])
                pygame.draw.polygon(ecran, col, [(cx - 9, cy - 8), (cx, cy + 4), (cx + 9, cy - 8)])
                pygame.draw.rect(ecran, col, (cx - 3, cy - 17, 6, 9))
            else:
                pygame.draw.polygon(ecran, (110, 170, 80), [(cx - 24, cy + 12), (cx - 14, cy + 2), (cx + 14, cy + 2), (cx + 24, cy + 12)])
                pygame.draw.line(ecran, col, (cx - 16, cy - 6), (cx + 16, cy - 6), 3)
                pygame.draw.polygon(ecran, col, [(cx - 18, cy - 6), (cx - 12, cy - 11), (cx - 12, cy - 1)])
                pygame.draw.polygon(ecran, col, [(cx + 18, cy - 6), (cx + 12, cy - 11), (cx + 12, cy - 1)])
            nom = tr(nom)
            texte(ecran, nom, (r.centerx, r.bottom - 34), 14 if len(nom) <= 9 else 12 if len(nom) <= 11 else 10, col, gras=True, centre=True)
            texte(ecran, tr("attaque {n} s", n=int(ras[2])) if ras else str(cout) if cout else "", (r.centerx, r.bottom - 17), 12, col, centre=True)
        r = self.rect_menu()
        panneau(ecran, r, 220, OR_SOMBRE, 12)
        if self.mode == "client":
            texte(ecran, "Quitter", (r.centerx, r.centery - 9), 14, OR, gras=True, centre=True)
        else:
            for dx in (-7, 5):
                pygame.draw.rect(ecran, OR, (r.centerx + dx, r.centery - 12, 6, 24), border_radius=2)

    def panneau_aide(self, ecran):
        if self.app.tactile:
            lignes = [
                ("Toucher", "applique l’outil choisi en bas (Élever maintenu : retire de la terre)"),
                ("Glisser", "déplace la vue · deux doigts : zoom"),
                ("Outils", "élever, abaisser, puis les 7 sorts"),
                ("But", "aplanissez : vos fidèles bâtissent plus grand"),
                ("", "élevez la terre dans la mer pour atteindre l'ennemi"),
                ("", "faites disparaître le peuple adverse pour gagner"),
                ("", "cette aide disparaît toute seule"),
            ]
            col = max(86, max(texte_largeur(a, 15, True) for a, _ in lignes) + 14)
            larg = min(W - 24, col + max(texte_largeur(b, 15) for _, b in lignes) + 26)
            r = pygame.Rect(W - 12 - larg, 140, larg, 22 + 24 * len(lignes))
            panneau(ecran, r, 200)
            for n, (a, b) in enumerate(lignes):
                texte(ecran, a, (r.x + 12, r.y + 10 + 24 * n), 15, OR, gras=True)
                texte(ecran, b, (r.x + 12 + col, r.y + 10 + 24 * n), 15, TEXTE)
            return
        t = self.app.param.nom
        lignes = [
            ("Clavier", tr("flèches / {t} : curseur (Maj : plus vite)", t=t('haut') + t('gauche') + t('bas') + t('droite'))),
            ("", tr("{a} : élever · {b} : abaisser", a=t('elever'), b=t('abaisser'))),
            ("", tr("{a} : vos habitations · {b} : lancer le pouvoir", a=t('maison'), b=t('lancer'))),
            ("Souris", "clic gauche : élever · clic droit : abaisser"),
            ("Pouvoirs", tr("touches {a} à {b} ou clic sur les boutons en bas", a=t('p0'), b=t('p7'))),
            ("Zoom", tr("molette ou + / -   ·   {a} / {b}   ·   Origine : 100 %", a=t('zoom_plus'), b=t('zoom_moins'))),
            ("Divers", tr("{a} : pause · {b} : territoire · {c} : musique", a=t('pause'), b=t('territoire'), c=t('musique'))),
            ("", tr("F11 : plein écran · {a} {a} : nouvelle île · Échap : menu", a=t('nouvelle'))),
            ("", "touches à choisir : menu → Paramètres"),
            ("But", "aplanissez : vos fidèles bâtissent plus grand"),
            ("", "vous n'agissez que sur votre territoire (pointillés)"),
        ]
        if self.monde.en_equipes:
            lignes.append(("", "avec votre allié, faites disparaître l'équipe adverse"))
        elif self.monde.ncamps > 1:
            lignes.append(("", "faites disparaître le peuple adverse pour gagner"))
        lignes.append(("", "F1 : masquer cette aide"))
        col = max(80, max(texte_largeur(a, 13, True) for a, _ in lignes) + 14)    # selon la langue
        larg = min(W - 24, col + max(texte_largeur(b, 13) for _, b in lignes) + 26)
        r = pygame.Rect(W - 12 - larg, 140, larg, 22 + 21 * len(lignes))
        panneau(ecran, r, 200)
        for n, (a, b) in enumerate(lignes):
            texte(ecran, a, (r.x + 12, r.y + 10 + 21 * n), 13, OR, gras=True)
            texte(ecran, b, (r.x + 12 + col, r.y + 10 + 21 * n), 13, TEXTE)

    def ecran_fin(self, ecran):
        a = clamp(self.t_fin / 1.2, 0, 1)
        voile = pygame.Surface((W, H), pygame.SRCALPHA)
        voile.fill((6, 8, 16, int(200 * a)))
        ecran.blit(voile, (0, 0))
        m = self.monde
        gagne = m.gagnant is not None and not m.hostile(m.gagnant, self.camp) and not self.spectateur
        img = titre_dore("Victoire !" if gagne else "Fin de la partie" if self.spectateur else "Défaite…", 62)
        if not gagne and not self.spectateur:
            img = img.copy()
            img.fill((255, 150, 140, 255), special_flags=pygame.BLEND_RGBA_MULT)
        img.set_alpha(int(255 * a))
        ecran.blit(img, (W // 2 - img.get_width() // 2, 18))
        mm, ss = divmod(int(self.monde.temps), 60)
        nom_g = NOMS_PEUPLES[self.monde.gagnant] if self.monde.gagnant is not None else "?"
        if m.en_equipes:
            eq = [NOMS_PEUPLES[k] for k in range(m.ncamps) if not m.hostile(k, m.gagnant)] if m.gagnant is not None else []
            sous = ("Votre équipe règne sur les îles." if gagne else
                    tr("Les {a} et les {b} règnent sur les îles.", a=tr(eq[0]), b=tr(eq[-1])) if eq else "")
        elif self.spectateur:
            sous = tr("Les {p} règnent seuls sur l'île." if m.ncamps <= 2 else "Les {p} règnent seuls sur les îles.", p=tr(nom_g))
        else:
            sous = ("Votre peuple règne seul sur l'île." if gagne else
                    "Votre peuple a disparu de l'île." if self.monde.ncamps <= 2 else tr("Les {p} règnent seuls sur les îles.", p=tr(nom_g)))
        texte(ecran, tr("{texte}   ·   durée {m} min {s} s", texte=tr(sous), m=mm, s=f"{ss:02d}"), (W // 2, 104), 18, TEXTE, centre=True)
        retro = self.retro if self.mode == "client" else self.monde.retrospective()
        if retro and len(retro.get("hist", [])) >= 2:
            self.retrospective(ecran, retro, clamp((self.t_fin - .4) / 2.2, 0, 1))
        else:
            texte(ecran, "Rétrospective en attente de l'hôte…" if self.mode == "client" else "Partie trop courte pour une rétrospective",
                  (W // 2, H // 2), 16, GRIS, centre=True)
        if self.mode == "client":
            texte(ecran, "L'hôte peut relancer une partie (N)   ·   Échap : menu", (W // 2, H - 34), 17, OR, centre=True)
        else:
            texte(ecran, "Clic, Entrée ou N : nouvelle île   ·   Échap : menu", (W // 2, H - 34), 17, OR, centre=True)

    # ------------------------------------------------------------ rétrospective
    def retrospective(self, ecran, retro, u):
        """Courbes de force des deux peuples au fil du temps, avec les coups portés par chacun."""
        cle = (len(retro["hist"]), len(retro["jr"]), self.camp)
        if self.graphe is None or self.graphe[0] != cle:
            self.graphe = (cle,) + self.dessiner_graphe(retro)
        _, surf, zone = self.graphe
        r = surf.get_rect(topleft=(W // 2 - surf.get_width() // 2, 136))
        ecran.blit(surf, r)
        if u < 1:                               # les courbes se déroulent de gauche à droite
            cache = pygame.Rect(r.x + zone.x + int(zone.w * u), r.y + zone.y - 4, zone.w - int(zone.w * u) + 2, zone.h + 8)
            pygame.draw.rect(ecran, (14, 18, 32), cache.clip(r.inflate(-4, -4)))

    def dessiner_graphe(self, retro):
        hist = [h for h in retro["hist"] if isinstance(h, list) and len(h) >= 5 and len(h) % 2 == 1]
        nc = (len(hist[-1]) - 1) // 2 if hist else 2
        hist = [h for h in hist if len(h) == 1 + 2 * nc]
        jr = [e for e in retro["jr"] if isinstance(e, list) and len(e) >= 3]
        F = lambda h, c: h[1 + c]                  # force du peuple c
        D = lambda h, c: h[1 + nc + c]             # ses demeures
        L, Hh = 1120, 500 + 20 * max(0, nc - 2)
        s = pygame.Surface((L, Hh))             # opaque : rien ne transparaît derrière le graphique
        s.fill((14, 18, 32))
        pygame.draw.rect(s, OR_SOMBRE, s.get_rect(), 2)
        zone = pygame.Rect(78, 44, L - 78 - 64, 236 - 40 * max(0, nc - 2))   # courbes
        rh = 62 if nc <= 2 else (Hh - 40 - 20 * nc - zone.bottom - 40) // nc   # hauteur de la ligne de chaque peuple
        tmax = max(1.0, hist[-1][0])
        fmax = max(10, max(F(h, c) for h in hist for c in range(nc)))
        dmax = max(4, max(D(h, c) for h in hist for c in range(nc)))
        X = lambda t: zone.x + zone.w * clamp(t / tmax, 0, 1)
        Yf = lambda f: zone.bottom - zone.h * f / (fmax * 1.08)
        Yd = lambda d: zone.bottom - zone.h * d / (dmax * 1.08)
        # quadrillage et axes
        pas_f = 10 ** max(0, len(str(int(fmax))) - 1)
        if fmax / pas_f < 3:
            pas_f //= 2 or 1
        for v in range(0, int(fmax * 1.08) + 1, max(1, pas_f)):
            y = Yf(v)
            pygame.draw.line(s, (40, 46, 66), (zone.x, y), (zone.right, y))
            texte(s, f"{v}", (zone.x - 8, y - 7), 11, GRIS, droite=True, ombre=False)
        pas_t = 60 if tmax <= 900 else 120 if tmax <= 1800 else 300
        for v in range(0, int(tmax) + 1, pas_t):
            x = X(v)
            pygame.draw.line(s, (40, 46, 66), (x, zone.y), (x, zone.bottom))
            texte(s, tr("{n} min", n=v // 60), (x, zone.bottom + 5), 11, GRIS, centre=True, ombre=False)
        for v in range(0, int(dmax * 1.08) + 1, max(1, int(dmax // 4) or 1)):
            texte(s, f"{v}", (zone.right + 8, Yd(v) - 7), 11, (150, 150, 165), ombre=False)
        pygame.draw.rect(s, (70, 76, 100), zone, 1)
        texte(s, "force du peuple", (zone.x, 14), 13, TEXTE, gras=True)
        lx = zone.x + texte_largeur("force du peuple", 13, True) + 12      # la légende suit le titre, quelle que soit la langue
        texte(s, "— trait plein : force (habitants × force de leur demeure)   ·   pointillés : nombre de demeures (échelle de droite)",
              (lx, 15), 12 if texte_largeur("— trait plein : force (habitants × force de leur demeure)   ·   pointillés : "
                                            "nombre de demeures (échelle de droite)", 12) < zone.right - lx else 10, GRIS, ombre=False)
        # courbes : aire teintée + trait de force, pointillés des demeures
        for c in reversed(range(nc)):
            col = CAMPS[c][1]
            pts = [(X(h[0]), Yf(F(h, c))) for h in hist]
            aire = pygame.Surface((L, Hh), pygame.SRCALPHA)
            pygame.draw.polygon(aire, col + (46,), [(pts[0][0], zone.bottom)] + pts + [(pts[-1][0], zone.bottom)])
            s.blit(aire, (0, 0))
            pygame.draw.lines(s, melange(col, (255, 255, 255), .15), False, pts, 3)
            dpts = [(X(h[0]), Yd(D(h, c))) for h in hist]
            for k in range(0, len(dpts) - 1, 2):
                pygame.draw.line(s, melange(col, (255, 255, 255), .45), dpts[k], dpts[k + 1], 1)
        # sommets de force
        for c in range(nc):
            h = max(hist, key=lambda h: F(h, c))
            x, y = X(h[0]), Yf(F(h, c))
            pygame.draw.circle(s, (255, 255, 255), (int(x), int(y)), 4)
            pygame.draw.circle(s, CAMPS[c][1], (int(x), int(y)), 3)
            texte(s, f"{F(h, c)}", (x + 7, y - 16), 12, melange(CAMPS[c][1], (255, 255, 255), .4), gras=True)
        # coups portés : une ligne par peuple, sous les courbes
        noms = {c: NOMS_PEUPLES[c].capitalize() for c in range(nc)}
        seau = 20.0
        icones = {}
        for c in range(nc):
            y0 = zone.bottom + 40 + c * rh
            bas = y0 + rh - 18                  # ligne de base des barres
            col = CAMPS[c][1]
            texte(s, noms[c], (zone.x - 8, y0 + rh // 2 - 18), 13, melange(col, (255, 255, 255), .35), gras=True, droite=True)
            if self.monde.en_equipes:
                texte(s, tr("équipe {n}", n=self.monde.equipe[c] + 1), (zone.x - 8, y0 + rh // 2 - 2), 10, GRIS, droite=True, ombre=False)
            pygame.draw.line(s, (50, 56, 78), (zone.x, bas), (zone.right, bas))
            fin = next((e[0] for e in jr if e[1] == c and e[2] == "elimine"), None)
            if fin is not None:                 # peuple éliminé : une croix à l'heure de sa disparition
                x = X(fin)
                pygame.draw.line(s, (240, 90, 80), (x - 5, bas - 16), (x + 5, bas - 6), 2)
                pygame.draw.line(s, (240, 90, 80), (x - 5, bas - 6), (x + 5, bas - 16), 2)
            prises = {}
            for t, camp, quoi in jr:
                if camp == c and quoi in ("prise", "rase"):
                    b = int(t // seau)
                    prises[b] = prises.get(b, 0) + 1
            pic = max(prises.values(), default=1)
            for b, n in prises.items():       # barres : demeures prises ou rasées toutes les 20 s
                x = X(b * seau)
                w = max(2, X((b + 1) * seau) - x - 1)
                hb = max(2, min(20, rh - 24) * n / max(pic, 4))
                pygame.draw.rect(s, melange(col, (255, 255, 255), .2), (x, bas - hb, w, hb))
            dernier, dy = -99, 0
            for t, camp, quoi in sorted((e for e in jr if e[1] == c and isinstance(e[2], int) and e[2] > 0), key=lambda e: e[0]):
                x = X(t)
                dy = 0 if x - dernier > 14 else -10 if dy == 0 else 0
                dernier = x
                ic = icones.get(quoi)
                if ic is None:
                    tmp = pygame.Surface((46, 46), pygame.SRCALPHA)
                    icone_pouvoir(tmp, quoi, (23, 23), True)
                    ic = icones[quoi] = pygame.transform.smoothscale(tmp, (20, 20))
                s.blit(ic, (x - 10, y0 + 2 + (dy if rh > 40 else 0)))
            for t, camp, quoi in jr:
                if camp == c and quoi == "charge":      # le chevalier part à l'attaque
                    x = X(t)
                    pygame.draw.line(s, (255, 226, 120), (x, bas - min(22, rh - 10)), (x, bas), 2)
        # bilan
        y = Hh - 26 - 20 * nc
        for c in range(nc):
            fm = max(F(h, c) for h in hist)
            dm = max(D(h, c) for h in hist)
            pr = sum(1 for e in jr if e[1] == c and e[2] == "prise")
            ra = sum(1 for e in jr if e[1] == c and e[2] == "rase")
            so = sum(1 for e in jr if e[1] == c and isinstance(e[2], int))
            txt = tr("{p} : force max {fm} · {dm} demeures au plus · {pr} demeures prises · {ra} rasées par le chevalier"
                     " · {so} sorts · {mo} morts hors des demeures", p=tr(noms[c]), fm=fm, dm=dm, pr=pr, ra=ra, so=so,
                     mo=self.monde.noyes[c])
            texte(s, txt, (L // 2, y + c * 20), 13 if nc <= 2 else 12, melange(CAMPS[c][1], (255, 255, 255), .45), centre=True)
        texte(s, "icônes : sorts lancés   ·   barres : demeures prises   ·   trait doré : un chevalier part à l'attaque",
              (L // 2, zone.bottom + 22), 11, GRIS, centre=True, ombre=False)
        return s, zone

_cache_titres = {}


def titre_cache(txt, col):
    cle = (txt, col)
    if cle not in _cache_titres:
        if len(_cache_titres) > 60:
            _cache_titres.clear()
        from .rendu import police
        p = police(20, gras=True)
        img = p.render(txt, True, col)
        s = pygame.Surface((img.get_width() + 24, img.get_height() + 8), pygame.SRCALPHA)
        pygame.draw.rect(s, (8, 10, 20, 170), s.get_rect(), border_radius=12)
        s.blit(p.render(txt, True, (0, 0, 0)), (13, 5))
        s.blit(img, (12, 4))
        _cache_titres[cle] = s
    return _cache_titres[cle]


# ====================================================================== menu
class Menu:
    def __init__(self, app, page="principal", message=None):
        self.app = app
        self.page = page
        self.message = message
        self.hote = None
        self.ecouteur = None
        self.saisie = None
        self.essai = None               # connexion en cours : [thread, résultat]
        self.t = 0.0
        self.t_liste = 0.0
        self.parties = []
        self.sel = None                 # bouton choisi au clavier
        self.attente_touche = None      # page des touches : action qui attend sa nouvelle touche
        self.doc = 0                    # page de documentation affichée
        if app.demo is None:
            app.demo = Partie(app, "demo")
        self.titre = titre_dore("Terra Divina", 92)
        self.construire()

    def aller(self, page, message=None):
        if self.hote and page != "heberger":
            self.hote.fermer()
            self.hote = None
        if self.ecouteur and page != "rejoindre":
            self.ecouteur.fermer()
            self.ecouteur = None
        self.page, self.message = page, message
        self.sel = 0 if self.sel is not None else None
        if page == "rejoindre":
            pygame.key.start_text_input()
        else:
            pygame.key.stop_text_input()
        self.construire()

    def construire(self):
        cx, y0 = W // 2, 300
        b = []

        serre = self.page in ("principal", "parametres")       # six ou sept boutons : un peu plus serrés
        pas, haut = (58, 52) if self.page == "parametres" else (64, 56)

        def bouton(n, libelle, action, sous=None, largeur=380, actif=True):
            if serre:
                b.append(Bouton((cx - largeur // 2, y0 - 60 + n * pas, largeur, haut), libelle, action, 20, actif, sous))
            else:
                b.append(Bouton((cx - largeur // 2, y0 + n * 68, largeur, 56), libelle, action, 20, actif, sous))

        if self.page == "principal":
            bouton(0, "Jouer contre l'ordinateur", lambda: self.aller("solo"), "1 à 3 dieux rivaux", largeur=460)
            bouton(1, "Partie en réseau local", lambda: self.aller("reseau"), "PC et téléphones sur le même réseau, 2 à 4 peuples", largeur=460)
            bouton(2, "Bac à sable", lambda: self.app.aller(Partie(self.app, "bac")), "modeler en paix, sans adversaire", largeur=460)
            bouton(3, "Documentation", lambda: self.aller("doc"), "les règles, les pouvoirs, les commandes", largeur=460)
            bouton(4, "Paramètres", lambda: self.aller("parametres"), "langue, musique, graphismes, touches", largeur=460)
            bouton(5, "Quitter", self.app.quitter, largeur=460)
        elif self.page == "doc":
            n = len(pages_documentation())
            self.doc = int(clamp(self.doc, 0, n - 1))
            yb = H - 74
            b.append(Bouton((cx - 470, yb, 220, 46), "◀ Précédent", lambda: self.page_doc(-1), 18, self.doc > 0))
            b.append(Bouton((cx - 235, yb, 220, 46), "Sommaire", lambda: self.page_doc(-self.doc), 18, self.doc > 0))
            b.append(Bouton((cx + 15, yb, 220, 46), "Suivant ▶", lambda: self.page_doc(1), 18, self.doc < n - 1))
            b.append(Bouton((cx + 250, yb, 220, 46), "Retour", lambda: self.aller("principal"), 18))
            if self.doc == 0:                   # sommaire : un bouton par chapitre
                for k, (titre, _, _) in enumerate(pages_documentation()[1:]):
                    col, lig = divmod(k, (n - 1 + 1) // 2)
                    b.append(Bouton((cx - 440 + col * 450, 250 + lig * 50, 430, 42), titre,
                                    (lambda p=k + 1: self.page_doc(p - self.doc)), 17))
        elif self.page == "parametres":
            P, mus = self.app.param, self.app.musique
            bouton(0, tr("Langue : {l}", l=NOM_LANGUE[P.langue]), self.langue_suivante, "Français, English, Español, Deutsch, Русский",
                   largeur=460)
            bouton(1, tr("Musique : {m}", m=tr(NOMS_MUSIQUES.get(P.musique, '?'))), self.musique_suivante, "cliquer pour changer de morceau",
                   largeur=460)
            bouton(2, "Musique activée" if mus.active else "Musique coupée", self.basculer_musique,
                   tr("touche {t} en jeu", t=P.nom('musique')), largeur=460)
            bouton(3, tr("Détails graphiques : {d}", d=tr(NOMS_DETAILS[P.details])), self.details_suivants,
                   "faible : le plus rapide · moyen · élevé : le plus beau", largeur=460)
            bouton(4, "Rythme de la partie", lambda: self.aller("rythme"), tr("naissances {n} · vitesse {v}",
                   n=tr(P.nom_naissances()), v=tr(P.nom_vitesse())), largeur=460)
            bouton(5, "Touches du clavier", lambda: self.aller("touches"), "les choisir une à une", largeur=460)
            bouton(6, "Retour", lambda: self.aller("principal"), largeur=460)
        elif self.page == "rythme":
            P = self.app.param
            bouton(0, tr("Naissances : {n}", n=tr(P.nom_naissances())), lambda: self.rythme_suivant("naissances"),
                   "temps entre deux naissances dans une demeure", largeur=520)
            bouton(1, tr("Vitesse du jeu : {v}", v=tr(P.nom_vitesse())), lambda: self.rythme_suivant("vitesse"),
                   "tout le jeu : marche, naissances, foi, ordinateur", largeur=520)
            bouton(3, "Retour", lambda: self.aller("parametres"), largeur=520)
        elif self.page == "touches":
            P = self.app.param
            for n, (act, lib, _) in enumerate(ACTIONS_TOUCHES):
                col, lig = divmod(n, 13)
                touche = "appuyez sur une touche…" if self.attente_touche == act else P.nom(act)
                b.append(BoutonTouche((W // 2 - 540 + col * 550, 222 + lig * 31, 530, 28), lib, touche,
                                      (lambda a=act: self.capturer(a)), self.attente_touche == act))
            b.append(Bouton((W // 2 - 300, 650, 280, 40), "Touches par défaut", self.touches_defaut, 17))
            b.append(Bouton((W // 2 + 20, 650, 280, 40), "Retour", lambda: self.aller("parametres"), 17))
        elif self.page == "solo":
            n_riv = self.app.peuples - 1
            txt = ("Rivaux : 1 (duel, deux îles)" if n_riv == 1 else
                   "Équipes : vous et les verts contre 2" if self.app.equipes else tr("Rivaux : {n} ({p} peuples, quatre îles)", n=n_riv, p=n_riv + 1))
            bouton(0, txt, self.peuples_suivants, "cliquer pour changer : 1, 2, 3 rivaux ou 2 contre 2", largeur=460)
            for n, (niv, sous) in enumerate((("facile", "il prend son temps"), ("normal", "un adversaire honnête"),
                                             ("difficile", "rapide et agressif"))):
                bouton(n + 1, niv.capitalize(), (lambda nv=niv: self.app.aller(Partie(self.app, "solo", nv, peuples=self.app.peuples,
                                                                                       equipes=self.app.equipes))),
                       sous, largeur=460)
            bouton(4, "Retour", lambda: self.aller("principal"), largeur=460)
        elif self.page == "reseau":
            n = self.app.peuples
            bouton(0, "Peuples : 4, deux contre deux" if self.app.equipes else tr("Peuples : {n}, chacun pour soi", n=n) if n > 2 else tr("Peuples : {n}", n=n),
                   self.peuples_suivants, "2, 3, 4 ou 2 contre 2 ; les places libres : l'ordinateur", largeur=460)
            bouton(1, "Héberger une partie", self.heberger, "vous jouez les bleus, face à un autre joueur" if n == 2 else
                   tr("vous jouez les bleus, jusqu'à {n} autres joueurs", n=n - 1),
                   largeur=460)
            bouton(2, "Rejoindre une partie", lambda: self.aller("rejoindre"), "un PC ou un téléphone qui héberge", largeur=460)
            bouton(3, tr("Serveur pour {n} joueurs", n=n), lambda: self.heberger(serveur=True),
                   "ce PC ne joue pas : les téléphones s'affrontent", largeur=460)
            bouton(4, "Retour", lambda: self.aller("principal"), largeur=460)
        elif self.page == "heberger":
            assez = self.hote is not None and len(self.hote.liens) >= 1
            bouton(2, "Lancer la partie maintenant", self.lancer_reseau, "l'ordinateur prend les places libres", actif=assez)
            bouton(3, "Annuler", lambda: self.aller("reseau"))
        elif self.page == "rejoindre":
            if self.ecouteur is None:
                autoriser_diffusion()
                self.ecouteur = reseau.Ecouteur()
            if self.saisie is None:
                self.saisie = Saisie((cx - 190, y0 + 230, 260, 44), "192.168.1.")
            for n, (ip, nom, port) in enumerate(self.parties[:3]):
                b.append(Bouton((cx - 250, y0 + 22 + n * 62, 500, 52), nom, (lambda a=ip, p=port: self.connecter(a, p)),
                                18, True, tr("{ip} — cliquer pour rejoindre", ip=ip)))
            b.append(Bouton((cx + 80, y0 + 230, 110, 44), "Rejoindre", lambda: self.connecter(self.saisie.valeur.strip()), 16))
            b.append(Bouton((cx - 190, y0 + 300, 380, 50), "Retour", lambda: self.aller("reseau"), 18))
        self.boutons = b

    # ------------------------------------------------------------ paramètres
    def musique_suivante(self):
        P = self.app.param
        choix = ORDRE_MUSIQUES + [TOUR_A_TOUR]
        P.musique = choix[(choix.index(P.musique) + 1) % len(choix)] if P.musique in choix else choix[0]
        self.app.musique.choisir(P.musique)
        if not self.app.musique.active:
            self.basculer_musique()
        P.enregistrer()
        self.construire()

    def basculer_musique(self):
        self.app.param.musique_active = self.app.musique.basculer()
        self.app.param.enregistrer()
        self.construire()

    def details_suivants(self):
        P = self.app.param
        P.details = DETAILS[(DETAILS.index(P.details) + 1) % len(DETAILS)]
        P.enregistrer()
        if self.app.demo is not None:
            self.app.demo.rendu.regler_details(P.details)
        self.construire()

    def rythme_suivant(self, quoi):
        self.app.param.suivant(quoi)
        self.construire()

    def langue_suivante(self):
        P = self.app.param
        P.changer_langue(LANGUES_CODES[(LANGUES_CODES.index(P.langue) + 1) % len(LANGUES_CODES)])
        self.construire()

    def page_doc(self, pas):
        self.doc = int(clamp(self.doc + pas, 0, len(pages_documentation()) - 1))
        self.sel = None
        self.construire()

    def capturer(self, action):
        self.attente_touche = action
        self.message = "Appuyez sur la nouvelle touche (Échap : annuler)"
        self.construire()

    def touches_defaut(self):
        self.app.param.remettre_touches()
        self.message = "Touches remises par défaut"
        self.construire()

    def peuples_suivants(self):
        a = self.app                                            # 2 -> 3 -> 4 -> 4 en équipes -> 2
        if a.peuples == 4 and not a.equipes:
            a.equipes = True
        else:
            a.peuples, a.equipes = 2 + (a.peuples - 1) % 3, False
        self.construire()

    def lancer_reseau(self):
        hote, self.hote = self.hote, None
        if hote is None or not hote.liens:
            self.hote = hote
            return
        hote.clore_inscriptions()
        mode = "serveur" if hote.serveur else "hote"
        self.app.aller(Partie(self.app, mode, connexion=hote.connexion, hote=hote, peuples=self.app.peuples,
                              equipes=self.app.equipes))

    def heberger(self, serveur=False):
        n = self.app.peuples
        places = n if serveur else n - 1
        try:
            nom = tr("Partie de {n}", n=nom_appareil()) if not serveur else tr("Serveur {n}", n=nom_appareil())
            if n > 2:
                nom = f"{nom[:22]} ({tr('2 contre 2') if self.app.equipes else tr('{n} peuples', n=n)})"
            self.hote = reseau.Hote(nom[:34], places=places, serveur=serveur)
        except OSError as e:
            self.aller("reseau", msg("Impossible d'ouvrir le port {p} : {e}", p=PORT_TCP, e=str(e.strerror or e)))
            return
        self.aller("heberger")

    def connecter(self, adresse, port=PORT_TCP):
        if not adresse or self.essai:
            return
        res = {}

        def tache():
            try:
                res["ok"] = reseau.rejoindre(adresse, port)
            except ConnectionError as e:
                res["err"] = list(e.args) if len(e.args) == 2 and isinstance(e.args[1], dict) else str(e)
        th = threading.Thread(target=tache, daemon=True)
        th.start()
        self.essai = (th, res)
        self.message = msg("Connexion à {a}…", a=adresse)

    def evenement(self, e):
        if self.attente_touche and e.type == pygame.KEYDOWN:
            act, self.attente_touche = self.attente_touche, None
            if e.key == pygame.K_ESCAPE:
                self.message = None
            elif self.app.param.attribuer(act, e):
                self.message = msg("{a} : {t}", a=dict((a, l) for a, l, _ in ACTIONS_TOUCHES)[act], t=self.app.param.nom(act))
            else:
                self.message = "Échec : cette touche est réservée (Échap, F11, flèches)"
            self.construire()
            return
        if self.attente_touche and e.type == pygame.MOUSEBUTTONDOWN:
            self.attente_touche = None
            self.message = None
            self.construire()
            return
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            if self.page in ("touches", "rythme"):
                self.aller("parametres")
            elif self.page == "principal":
                self.app.quitter()
            else:
                self.aller("reseau" if self.page in ("heberger", "rejoindre") else "principal")
            return
        if e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
            pygame.display.toggle_fullscreen()
            return
        if self.page == "doc" and e.type == pygame.KEYDOWN and e.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_PAGEUP,
                                                                       pygame.K_PAGEDOWN, pygame.K_HOME):
            self.page_doc(-self.doc if e.key == pygame.K_HOME else -1 if e.key in (pygame.K_LEFT, pygame.K_PAGEUP) else 1)
            return
        actifs = [n for n, b in enumerate(self.boutons) if b.actif]
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_UP, pygame.K_DOWN, pygame.K_TAB) and actifs:
            sens = -1 if e.key == pygame.K_UP or (e.key == pygame.K_TAB and e.mod & pygame.KMOD_SHIFT) else 1
            if self.sel not in actifs:
                self.sel = actifs[0 if sens > 0 else -1]
            else:
                self.sel = actifs[(actifs.index(self.sel) + sens) % len(actifs)]
            return
        if e.type == pygame.MOUSEMOTION and abs(e.rel[0]) + abs(e.rel[1]) > 6:
            self.sel = None
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE) \
                and self.sel is not None and self.sel < len(self.boutons) and self.boutons[self.sel].actif:
            self.boutons[self.sel].action()
            return
        if self.page == "rejoindre" and self.saisie:
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.connecter(self.saisie.valeur.strip())
                return
            if self.saisie.evenement(e):
                return
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for b in self.boutons:
                if b.clic(e.pos):
                    b.action()
                    return

    def maj(self, dt):
        self.t += dt
        self.app.demo.maj(dt)
        souris = pygame.mouse.get_pos() if self.sel is None else (-9, -9)
        for n, b in enumerate(self.boutons):
            b.maj(dt, b.rect.center if n == self.sel else souris)
        if self.page == "heberger" and self.hote:
            if self.hote.complet():
                self.lancer_reseau()
                return
            if (len(self.hote.liens) >= 1) != self.boutons[0].actif if self.boutons else False:
                self.construire()           # le bouton « Lancer » s'allume dès qu'un joueur est là
        if self.page == "rejoindre":
            self.t_liste -= dt
            if self.t_liste <= 0 and self.ecouteur:
                self.t_liste = .5
                ici = reseau.adresse_locale()
                vues = self.ecouteur.lister()
                # sur ce même PC, la partie est vue deux fois (adresse locale + 127.0.0.1)
                if any(ip == ici for ip, _, _ in vues):
                    vues = [v for v in vues if not v[0].startswith("127.")]
                if vues != self.parties:
                    self.parties = vues
                    self.construire()
        if self.essai and not self.essai[0].is_alive():
            res = self.essai[1]
            self.essai = None
            if "ok" in res:
                conn, rep = res["ok"]
                if self.ecouteur:
                    self.ecouteur.fermer()
                    self.ecouteur = None
                camp = rep.get("camp", 1)
                self.app.aller(Partie(self.app, "client", connexion=conn, camp=camp if camp in range(MAX_CAMPS) else 1))
            else:
                self.message = msg("Échec : {e}", e=tr_msg(res.get("err", "inconnu")))

    def dessiner(self, ecran):
        self.app.demo.dessiner(ecran)
        voile = pygame.Surface((W, H), pygame.SRCALPHA)
        for y in range(0, H, 4):
            a = int(70 + 90 * abs(y - H * .55) / H)
            pygame.draw.rect(voile, (6, 10, 24, a), (0, y, W, 4))
        ecran.blit(voile, (0, 0))
        flot = math.sin(self.t * 1.2) * 4
        if self.page == "doc":
            dessiner_page(ecran, self.doc, self.app.param)
        else:
            ecran.blit(self.titre, (W // 2 - self.titre.get_width() // 2, 70 + flot))
        if self.page not in ("touches", "doc"):
            texte(ecran, "Façonnez la terre. Guidez vos fidèles. Faites reculer le dieu rival.",
                  (W // 2, 200), 18, (230, 222, 200), centre=True)
        sous_titres = {"solo": "Choisissez la force de votre rival", "reseau": "Plusieurs appareils sur le même réseau local",
                       "heberger": "", "rejoindre": "Parties trouvées sur le réseau local", "parametres": "",
                       "rythme": "Pour les parties lancées depuis cet appareil (en réseau : celui qui héberge)",
                       "touches": "Cliquez une action (ou ↑ ↓ + Entrée), puis appuyez sur sa nouvelle touche"}
        if self.page in sous_titres and sous_titres[self.page]:
            texte(ecran, sous_titres[self.page], (W // 2, 196 if self.page == "touches" else 258), 17, OR, gras=True, centre=True)
        if self.page == "heberger":
            pts = "." * (1 + int(self.t * 2) % 3)
            panneau(ecran, pygame.Rect(W // 2 - 300, 290, 600, 142), 210)
            serveur = self.hote is not None and self.hote.serveur
            places = self.hote.places if self.hote else 1
            venus = len(self.hote.liens) if self.hote else 0
            if serveur:
                titre = tr("{t}{p}", t=tr("Serveur : {v}/{p} joueurs connectés", v=venus, p=places), p=pts)
                aide = "Sur chaque téléphone ou PC : Partie en réseau local → Rejoindre une partie."
            elif places == 1:
                titre = tr("{t}{p}", t=tr("En attente d'un second joueur"), p=pts)
                aide = "Sur l'autre appareil : Partie en réseau local → Rejoindre une partie."
            else:
                titre = tr("{t}{p}", t=tr("Joueurs connectés : {v}/{p}", v=venus, p=places), p=pts)
                aide = "Sur les autres appareils : Partie en réseau local → Rejoindre une partie."
            texte(ecran, titre, (W // 2, 310), 22, OR, gras=True, centre=True)
            texte(ecran, tr("Adresse de cet appareil : {a}", a=reseau.adresse_locale()), (W // 2, 352), 18, TEXTE, centre=True)
            texte(ecran, aide, (W // 2, 390), 15, GRIS, centre=True)
            texte(ecran, "La partie y apparaît toute seule (sinon, saisir l'adresse ci-dessus).", (W // 2, 414), 15, GRIS, centre=True)
        if self.page == "rejoindre":
            if not self.parties:
                pts = "." * (1 + int(self.t * 2) % 3)
                texte(ecran, tr("{t}{p}", t=tr("Recherche des parties"), p=pts), (W // 2, 330), 17, GRIS, centre=True)
            texte(ecran, "ou adresse IP de l'hôte :", (W // 2 - 190, 505), 14, GRIS)
            self.saisie.dessiner(ecran, 1 / FPS)
        for b in self.boutons:
            b.dessiner(ecran)
        if self.message:
            fr = self.message[0] if isinstance(self.message, list) else str(self.message)
            texte(ecran, tr_msg(self.message), (W // 2, 624 if self.page == "touches" else H - 60), 16,
                  ROUGE_ERREUR if fr.startswith(("Échec", "Impossible")) else OR, centre=True)
        texte(ecran, "Terra Divina — logiciel libre (GNU GPL v3)", (W - 14, H - 24), 12, (140, 140, 150), droite=True)
        mus = self.app.musique
        texte(ecran, "↑ ↓ + Entrée : choisir   ·   M : musique activée" if mus.active else "↑ ↓ + Entrée : choisir   ·   M : musique coupée", (14, H - 24), 12, (160, 160, 170))


class BoutonTouche(Bouton):
    """Ligne de la page des touches : l'action à gauche, sa touche à droite."""
    def __init__(self, rect, libelle, touche, action, attend=False):
        super().__init__(rect, libelle, action, 15)
        self.touche, self.attend = touche, attend

    def dessiner(self, ecran):
        r = self.rect
        fond = melange(ENCRE, (60, 48, 30), max(self.survol, .8 if self.attend else 0))
        panneau(ecran, r, 225, melange(OR_SOMBRE, OR, self.survol), 8, fond)
        texte(ecran, self.libelle, (r.x + 12, r.y + 5), 15, melange(TEXTE, (255, 236, 170), self.survol))
        texte(ecran, self.touche, (r.right - 12, r.y + 5), 15, OR if not self.attend else VERT, gras=True, droite=True)


# ====================================================================== application
class Application:
    def __init__(self, ecran=None):
        if ecran is None:
            pygame.init()
            pygame.display.set_caption("Terra Divina")
            ecran = pygame.display.set_mode((W, H), (pygame.SCALED | pygame.FULLSCREEN) if ANDROID
                                            else (pygame.SCALED | pygame.RESIZABLE))
            try:
                icone = sprite_habitation(4, 0)
                pygame.display.set_icon(icone.subsurface(icone.get_bounding_rect()))
            except pygame.error:
                pass
        pygame.key.set_repeat()
        pygame.key.stop_text_input()        # le clavier virtuel n'apparaît que pour saisir une adresse
        self.tactile = ANDROID
        self.ecran = ecran
        self.demo = None
        self.actif = True
        self.defilement_bord = not ANDROID  # défilement quand la souris touche le bord de l'écran
        self.param = Parametres()
        self.peuples = 2                    # choisi dans le menu : 2, 3 ou 4 peuples
        self.equipes = False                # à 4 : deux contre deux
        self.musique = Musique(self.param.musique_active, self.param.musique)
        self.scene = None
        self.scene = Menu(self)

    def aller(self, scene):
        self.scene = scene

    def quitter(self):
        self.actif = False

    def boucle(self):
        horloge = pygame.time.Clock()
        while self.actif:
            dt = min(horloge.tick(FPS) / 1000, .05)
            for e in pygame.event.get():
                if e.type == pygame.KEYDOWN and e.key == pygame.K_AC_BACK:
                    e = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, scancode=0, mod=0, unicode="")
                if e.type == pygame.QUIT:
                    self.actif = False
                elif e.type == pygame.KEYDOWN and self.param.est(e, "musique") and \
                        not (isinstance(self.scene, Menu) and (self.scene.page == "rejoindre" or self.scene.attente_touche)):
                    actif = self.musique.basculer()
                    self.param.musique_active = actif
                    self.param.enregistrer()
                    if isinstance(self.scene, Menu):
                        self.scene.construire()
                    if isinstance(self.scene, Partie):
                        self.scene.dire("Musique activée" if actif else "Musique coupée", OR, 1.5)
                else:
                    self.scene.evenement(e)
            self.musique.maj(dt)
            self.scene.maj(dt)
            self.scene.dessiner(self.ecran)
            pygame.display.flip()
        if isinstance(self.scene, Partie):
            if self.scene.connexion:
                self.scene.connexion.fermer()
            if self.scene.hote:
                self.scene.hote.fermer()
        pygame.quit()
