"""Boucle principale : menu, parties (solo contre l'IA, réseau local, bac à sable)."""
import math
import random
import socket
import threading

import pygame

from .regles import (N, W, H, FPS, MAXH, ZOOM_MIN, ZOOM_MAX, SURF_W, SURF_H, CAMPS, DEPARTS,
                     POUVOIRS, MODELER, SEISME, APPEL, NIVEAUX, CADENCE_RESEAU, PORT_TCP, clamp)
from .monde import Monde
from .ia import IA
from .musique import Musique
from . import reseau
from .rendu import Rendu, iso, inverse_iso, MER_PROFONDE, teinte, melange, sprite_habitation, rang_force, RANGS
from .interface import (panneau, texte, titre_dore, icone_flamme, icone_peuple, icone_maison, icone_pouvoir,
                        Bouton, Saisie, OR, OR_SOMBRE, TEXTE, GRIS)

ROUGE_ERREUR = (255, 120, 100)
VERT = (150, 230, 140)
DESCRIPTIONS = [
    "Clic gauche ou E : élever · clic droit ou A : abaisser · R : aplanir autour",
    "Clic ou Entrée : la terre tremble autour du point visé (détruit les habitations)",
    "Clic ou Entrée : plantez le drapeau — vos fidèles s'y rassemblent et attaquent",
]
DIRECTIONS = {   # touche -> déplacement à l'écran (dx, dy)
    pygame.K_LEFT: (-1, 0), pygame.K_q: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_d: (1, 0),
    pygame.K_UP: (0, -1), pygame.K_z: (0, -1), pygame.K_DOWN: (0, 1), pygame.K_s: (0, 1),
}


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
    """Dessine la vue de la caméra à l'écran : directement à 100 %, sinon via une petite image agrandie."""

    def __init__(self):
        self.tampon = None

    def dessiner(self, ecran, rendu, cam, secousse, **kw):
        z = cam.zoom
        ox = math.floor(cam.x + secousse[0])
        oy = math.floor(cam.y + secousse[1])
        if abs(z - 1) < 1e-3:
            rendu.dessiner(kw.pop("monde"), kw.pop("t"), ecran, (ox, oy), zoom=z, **kw)
            return
        taille = (max(1, round(W / z)), max(1, round(H / z)))
        if self.tampon is None or self.tampon.get_size() != taille:
            self.tampon = pygame.Surface(taille).convert() if pygame.display.get_surface() else pygame.Surface(taille)
        rendu.dessiner(kw.pop("monde"), kw.pop("t"), self.tampon, (ox, oy), zoom=z, **kw)
        pygame.transform.scale(self.tampon, (W, H), ecran)


# ====================================================================== partie
class Partie:
    """mode : "solo" (contre l'IA), "bac" (bac à sable), "hote", "client" ou "demo" (fond du menu)."""

    def __init__(self, app, mode, niveau_ia="normal", connexion=None, hote=None):
        self.app = app
        self.mode = mode
        self.niveau_ia = niveau_ia
        self.connexion = connexion
        self.hote = hote
        self.camp = 1 if mode == "client" else 0
        self.rendu = Rendu()
        self.compositeur = Compositeur()
        self.cam = Camera()
        self.outil = MODELER
        self.pause = False
        self.aide = mode in ("solo", "bac", "hote", "client")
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
        self.nouvelle_partie()

    # ------------------------------------------------------------ mise en place
    def nouvelle_partie(self):
        if self.mode == "client":
            self.monde = Monde(generer=False)
            self.monde.sales = None
        else:
            self.monde = Monde(camps=1 if self.mode == "bac" else 2, influence=self.mode != "bac")
        self.ias = []
        if self.mode == "solo":
            self.ias = [IA(self.monde, 1, self.niveau_ia)]
        elif self.mode == "demo":
            self.ias = [IA(self.monde, 0, "difficile"), IA(self.monde, 1, "difficile")]
            for ia in self.ias:
                ia.t_attaque = 60
        self.rendu.version = -1
        self.rendu.terrain = None
        self.gagnant_vu = None
        self.t_fin = 0.0
        fx, fy = DEPARTS[self.camp] if self.mode != "bac" else (.5, .5)
        self.cam.zoom = 1.0 if self.mode != "demo" else .9
        self.cam.centrer(*iso(fx * N, fy * N, 3))
        self.version_envoyee = -1
        self.kc = (int(fx * N), int(fy * N))
        if self.mode in ("solo", "hote", "client"):
            self.dire("Deux îles : élevez la terre dans la mer pour jeter un pont vers l'ennemi", OR, 9)

    def dire(self, txt, col=OR, duree=3.5):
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
        if typ == "aplanir":
            return m.aplanir(camp, i, j)
        return None

    def executer(self, typ, i, j, d=0):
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
            x, y = iso(hab.i + .5, hab.j + .5, m.altitude(hab.i + .5, hab.j + .5))
            if abs(wx - x) < 13 and -26 - hab.niveau * 4 < wy - y < 6:
                d = abs(wx - x) + abs(wy - y + 8)
                if d < bd:
                    best, bd = hab, d
        return best

    # ------------------------------------------------------------ zones d'interface
    def rect_pouvoir(self, k):
        return pygame.Rect(14 + k * 78, H - 86, 70, 70)

    def rect_mini(self):
        return pygame.Rect(W - 252, H - 150, 240, 138)

    def clic_interface(self, pos, bouton):
        for k in range(3):
            if self.rect_pouvoir(k).collidepoint(pos):
                self.outil = k
                return True
        r = self.rect_mini()
        if r.collidepoint(pos):
            k = (r.w - 10) / SURF_W
            self.cam.centrer((pos[0] - r.x - 5) / k, (pos[1] - r.y - 5) / k)
            return True
        return False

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
        elif self.outil == SEISME:
            self.executer("seisme", s[0], s[1])
            self.outil = MODELER
        elif self.outil == APPEL:
            self.executer("appel", s[0], s[1])
            self.outil = MODELER

    # ------------------------------------------------------------ événements
    def evenement(self, e):
        if e.type == pygame.KEYDOWN:
            k = e.key
            sc = getattr(e, "scancode", 0)
            if k in DIRECTIONS:
                self.passer_clavier()
                self.deplacer_curseur(appuyee=k)
                self.t_dep = .28
                return
            if k in (pygame.K_e, pygame.K_a, pygame.K_r, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_BACKSPACE):
                self.passer_clavier()
                self.action_clavier(k)
                self.t_act = .35
                return
            if k == pygame.K_TAB:
                self.passer_clavier()
                self.maison_suivante(-1 if e.mod & pygame.KMOD_SHIFT else 1)
                return
            if k == pygame.K_ESCAPE:
                if self.outil != MODELER:
                    self.outil = MODELER
                else:
                    self.quitter()
                return
            if k == pygame.K_SPACE:
                if self.mode == "client":
                    if self.connexion:
                        self.connexion.envoyer({"t": "pause"})
                else:
                    self.pause = not self.pause
            elif k == pygame.K_n and self.mode != "client":
                if self.t - self.t_n < 2.5 or self.monde.gagnant is not None:
                    self.nouvelle_partie()
                    self.dire("Nouvelle île !")
                else:
                    self.t_n = self.t
                    self.dire("Encore N : nouvelle île", OR, 2.5)
            elif k in (pygame.K_F1, pygame.K_h):
                self.aide = not self.aide
                self.t_aide = 1e9
            elif k == pygame.K_g:
                self.rendu.grille = not self.rendu.grille
                self.rendu.terrain = None
                self.rendu.version = -1
                self.monde.sales = None
            elif k == pygame.K_t:
                self.territoire = not self.territoire
            elif sc in (pygame.KSCAN_1, pygame.KSCAN_KP_1) or k == pygame.K_KP1:
                self.outil = MODELER            # touches 1 2 3 du haut du clavier, quelle que soit la disposition
            elif sc in (pygame.KSCAN_2, pygame.KSCAN_KP_2) or k == pygame.K_KP2:
                self.outil = SEISME
            elif sc in (pygame.KSCAN_3, pygame.KSCAN_KP_3) or k == pygame.K_KP3:
                self.outil = APPEL
            elif k in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS, pygame.K_PAGEUP):
                self.cam.zoomer(1.25)
            elif k in (pygame.K_MINUS, pygame.K_KP_MINUS, pygame.K_PAGEDOWN):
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

    # ------------------------------------------------------------ jeu au clavier
    def passer_clavier(self):
        if not self.clavier:
            self.clavier = True
            if self.kc is None:
                self.kc = self.sommet_sous(W // 2, H // 2) or (N // 2, N // 2)

    def deplacer_curseur(self, pas=1, appuyee=None):
        k = pygame.key.get_pressed()
        dx = dy = 0
        for touche, (a, b) in DIRECTIONS.items():
            if k[touche] or touche == appuyee:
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

    def action_clavier(self, k):
        if self.monde.gagnant is not None:
            if k in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.t_fin > 1 and self.mode != "client":
                self.nouvelle_partie()
            return
        if self.perdu or self.attente_etat or self.kc is None:
            return
        i, j = self.kc
        if k in (pygame.K_a, pygame.K_BACKSPACE):
            if self.outil != MODELER:
                self.outil = MODELER
            else:
                self.executer("agir", i, j, -1)
        elif k == pygame.K_r:
            self.outil = MODELER
            self.executer("aplanir", i, j)
        elif k == pygame.K_e or self.outil == MODELER:
            self.outil = MODELER
            self.executer("agir", i, j, 1)
        elif self.outil == SEISME:
            self.executer("seisme", i, j)
            self.outil = MODELER
        elif self.outil == APPEL:
            self.executer("appel", i, j)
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
        if any(k[t] for t in DIRECTIONS):
            self.t_dep -= dt
            if self.t_dep <= 0:
                self.deplacer_curseur()
                self.t_dep = .065
        for t in (pygame.K_e, pygame.K_a, pygame.K_r):
            if k[t]:
                self.t_act -= dt
                if self.t_act <= 0:
                    self.action_clavier(t)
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
        if self.clavier and self.kc:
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
        if self.clavier:
            return self.kc
        pos = pygame.mouse.get_pos()
        if pygame.mouse.get_focused() and not self.survol_interface(pos):
            return self.sommet_sous(*pos)
        return None

    def quitter(self):
        if self.connexion:
            self.connexion.fermer()
        if self.hote:
            self.hote.fermer()
        self.app.aller(Menu(self.app))

    # ------------------------------------------------------------ réseau
    def reseau_hote(self, dt):
        c = self.connexion
        if c is None:
            return
        for msg in c.recus():
            t = msg.get("t")
            if t in ("agir", "seisme", "appel", "aplanir"):
                try:
                    i, j, d = int(msg.get("i", -1)), int(msg.get("j", -1)), int(msg.get("d", 0))
                except (TypeError, ValueError):
                    continue
                if 0 <= i <= N and 0 <= j <= N:
                    err = self.appliquer(1, t, i, j, d)
                    if err:
                        c.envoyer({"t": "msg", "texte": err})
            elif t == "pause":
                self.pause = not self.pause
        if not c.vivante:
            self.connexion = None
            self.ias = [IA(self.monde, 1, "normal")]
            self.mode = "solo"
            self.dire("Le second joueur est parti : l'ordinateur prend sa place", ROUGE_ERREUR, 6)
            return
        self.t_reseau -= dt
        if self.t_reseau <= 0:
            self.t_reseau = CADENCE_RESEAU
            m = self.monde
            e = m.etat(m.version != self.version_envoyee)
            self.version_envoyee = m.version
            e.update(t="etat", eff=[[a, round(x, 2), round(y, 2), c_] for a, x, y, c_ in self.tampon_eff[-80:]],
                     evt=self.tampon_evt[-10:], pause=self.pause)
            self.tampon_eff, self.tampon_evt = [], []
            c.envoyer(e)

    def reseau_client(self, dt):
        c = self.connexion
        for msg in c.recus():
            t = msg.get("t")
            if t == "etat":
                self.recevoir_etat(msg)
            elif t == "msg":
                self.dire(str(msg.get("texte", ""))[:80], ROUGE_ERREUR, 2)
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
        eff = []
        for e in d.get("eff", []):
            try:
                eff.append((str(e[0]), float(e[1]), float(e[2]), int(e[3])))
            except (TypeError, ValueError, IndexError):
                pass
        self.rendu.ajouter_effets(m, eff)
        for camp, txt in d.get("evt", []):
            self.annoncer(camp, str(txt)[:80])
        if self.attente_etat:
            self.attente_etat = False
            self.cam.centrer(*iso(DEPARTS[1][0] * N, DEPARTS[1][1] * N, 3))

    def positions_affichees(self):
        if self.mode != "client":
            return None
        u = clamp(self.t_interp / CADENCE_RESEAU, 0, 1)
        return {k: (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u) for k, (x0, y0, x1, y1) in self.interp.items()}

    def annoncer(self, camp, txt):
        if camp in (-1, self.camp) and self.mode != "demo":
            mauvais = any(mot in txt for mot in ("perdu", "frappe", "disparu"))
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
        b = pygame.mouse.get_pressed()
        if self.mode != "demo" and not self.clavier and self.outil == MODELER and (b[0] or b[2]):
            pos = pygame.mouse.get_pos()
            if not any(self.rect_pouvoir(k).collidepoint(pos) for k in range(3)) and not self.rect_mini().collidepoint(pos):
                self.repete -= dt
                if self.repete <= 0:
                    self.action_souris(1 if b[0] else 3, pos)
                    self.repete = .12
        if self.mode == "client":
            self.reseau_client(dt)
        else:
            if not self.pause:
                for ia in self.ias:
                    ia.maj(dt)
                self.monde.maj(dt)
            eff, evt = self.monde.vider()
            self.rendu.ajouter_effets(self.monde, eff)
            for camp, txt in evt:
                self.annoncer(camp, txt)
            if self.mode == "hote":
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
        return any(self.rect_pouvoir(k).collidepoint(pos) for k in range(3)) or self.rect_mini().collidepoint(pos)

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
        nom = "Bac à sable" if not duel else f"Dieu {CAMPS[c][0].lower()}"
        texte(ecran, nom, (56, 14), 15, TEXTE, gras=True)
        texte(ecran, {"solo": f"contre l'ordinateur ({self.niveau_ia})", "hote": "réseau local (hôte)",
                      "client": "réseau local", "bac": "aucun adversaire"}.get(self.mode, ""), (56, 33), 12, GRIS)
        x = 250
        icone_flamme(ecran, x, 30, 1.2, self.t)
        texte(ecran, f"{m.foi[c]:.0f}", (x + 14, 13), 20, (255, 226, 150), gras=True)
        barre = pygame.Rect(x + 14, 39, 130, 6)
        pygame.draw.rect(ecran, (30, 30, 40), barre, border_radius=3)
        k = clamp(m.foi[c] / 300, 0, 1)
        pygame.draw.rect(ecran, (236, 150, 50), (barre.x, barre.y, int(barre.w * k), barre.h), border_radius=3)
        for cout in (POUVOIRS[APPEL][1], POUVOIRS[SEISME][1]):
            xx = barre.x + int(barre.w * cout / 300)
            pygame.draw.line(ecran, (255, 255, 255), (xx, barre.y - 2), (xx, barre.bottom + 1), 1)
        pop, nh, nf = m.stats(c)
        x = 430
        icone_peuple(ecran, x, 34, coul)
        texte(ecran, f"{pop}", (x + 14, 18), 18, TEXTE, gras=True)
        x = 520
        icone_maison(ecran, x, 32, CAMPS[c][3])
        texte(ecran, f"{nh}", (x + 13, 18), 18, TEXTE, gras=True)
        texte(ecran, f"{nf} en route", (x + 50, 22), 13, GRIS)
        if duel:
            p0, p1 = m.stats(0)[0], m.stats(1)[0]
            r = pygame.Rect(720, 22, 300, 16)
            k = .5 if p0 + p1 == 0 else p0 / (p0 + p1)
            pygame.draw.rect(ecran, CAMPS[1][1], r, border_radius=8)
            pygame.draw.rect(ecran, CAMPS[0][1], (r.x, r.y, int(r.w * k), r.h), border_top_left_radius=8, border_bottom_left_radius=8)
            pygame.draw.rect(ecran, OR, r, 1, border_radius=8)
            texte(ecran, str(p0), (r.x + 8, r.y), 12, (255, 255, 255), gras=True)
            texte(ecran, str(p1), (r.right - 8, r.y), 12, (255, 255, 255), gras=True, droite=True)
            texte(ecran, "Bleu", (r.x - 8, r.y), 12, CAMPS[0][1], gras=True, droite=True)
            texte(ecran, "Rouge", (r.right + 8, r.y), 12, CAMPS[1][1], gras=True)
        mm, ss = divmod(int(m.temps), 60)
        texte(ecran, f"{mm:02d}:{ss:02d}", (W - 22, 13), 16, TEXTE, gras=True, droite=True)
        texte(ecran, f"zoom {self.cam.zoom * 100:.0f} %", (W - 22, 34), 12, GRIS, droite=True)
        # ---- pouvoirs
        souris = pygame.mouse.get_pos()
        for k, (nom_p, cout, touche) in enumerate(POUVOIRS):
            r = self.rect_pouvoir(k)
            dispo = m.foi[c] >= max(cout, 1)
            choisi = self.outil == k
            panneau(ecran, r, 215, OR if choisi else OR_SOMBRE, 10, (60, 46, 24) if choisi else (16, 20, 34))
            if choisi:
                pygame.draw.rect(ecran, OR, r.inflate(4, 4), 2, border_radius=12)
            icone_pouvoir(ecran, k, (r.centerx, r.centery - 4), dispo)
            texte(ecran, touche, (r.x + 6, r.y + 3), 12, OR, gras=True)
            texte(ecran, "1/sommet" if k == 0 else str(cout), (r.centerx, r.bottom - 17), 11,
                  (255, 226, 150) if dispo else GRIS, centre=True)
            if r.collidepoint(souris):
                panneau(ecran, pygame.Rect(14, H - 132, 520, 38), 220)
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
            txt = f"{nom} {['bleu', 'rouge'][f.camp]} · force {f.pop}{etat}"
            sx, sy = self.ecran_de(f.x, f.y)
            largeur = 18 + len(txt) * 7
            bx = clamp(sx + 16, 0, W - largeur)
            by = clamp(sy + 10, 70, H - 120)
            panneau(ecran, pygame.Rect(bx, by, largeur, 26), 225)
            texte(ecran, txt, (bx + 9, by + 5), 13, TEXTE)
        elif self.clavier and self.kc:
            i, j = self.kc
            for a, b in ((i, j), (i - 1, j), (i, j - 1), (i - 1, j - 1)):
                hab = m.habitations.get((a, b))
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
                txt = f"{nomh} {['bleu', 'rouge'][hab.camp]}{'e' if hab.niveau < 3 else ''} · {hab.pop}/{NIVEAUX[hab.niveau][2]} habitants"
                largeur = 18 + len(txt) * 7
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
            texte(ecran, "PAUSE", (W // 2, H // 2 - 40), 48, OR, serif=True, centre=True)
        if self.attente_etat:
            texte(ecran, "Connexion à l'hôte…", (W // 2, H // 2), 28, OR, serif=True, centre=True)
        if m.gagnant is not None:
            self.ecran_fin(ecran)

    def panneau_aide(self, ecran):
        lignes = [
            ("Clavier", "flèches / ZQSD : curseur (Maj : plus vite)"),
            ("", "E : élever · A : abaisser · R : aplanir autour"),
            ("", "Tab : vos habitations · Entrée : lancer le pouvoir"),
            ("Souris", "clic gauche : élever · clic droit : abaisser"),
            ("Pouvoirs", "touches 1, 2, 3 ou clic sur les boutons en bas"),
            ("Zoom", "molette ou + / -   ·   Origine : 100 %"),
            ("Divers", "Espace : pause · T : territoire · M : musique"),
            ("", "F11 : plein écran · N N : nouvelle île · Échap : menu"),
            ("But", "aplanissez : vos fidèles bâtissent plus grand"),
            ("", "vous n'agissez que sur votre territoire (pointillés)"),
        ]
        if self.monde.ncamps > 1:
            lignes.append(("", "faites disparaître le peuple adverse pour gagner"))
        lignes.append(("", "F1 : masquer cette aide"))
        r = pygame.Rect(W - 470, 66, 458, 22 + 21 * len(lignes))
        panneau(ecran, r, 200)
        for n, (a, b) in enumerate(lignes):
            texte(ecran, a, (r.x + 12, r.y + 10 + 21 * n), 13, OR, gras=True)
            texte(ecran, b, (r.x + 92, r.y + 10 + 21 * n), 13, TEXTE)

    def ecran_fin(self, ecran):
        a = clamp(self.t_fin / 1.2, 0, 1)
        voile = pygame.Surface((W, H), pygame.SRCALPHA)
        voile.fill((6, 8, 16, int(150 * a)))
        ecran.blit(voile, (0, 0))
        gagne = self.monde.gagnant == self.camp
        img = titre_dore("Victoire !" if gagne else "Défaite…", 84)
        if not gagne:
            img = img.copy()
            img.fill((255, 150, 140, 255), special_flags=pygame.BLEND_RGBA_MULT)
        img.set_alpha(int(255 * a))
        ecran.blit(img, (W // 2 - img.get_width() // 2, H // 2 - 130))
        sous = ("Votre peuple règne seul sur l'île." if gagne else "Votre peuple a disparu de l'île.")
        texte(ecran, sous, (W // 2, H // 2 - 10), 22, TEXTE, centre=True)
        mm, ss = divmod(int(self.monde.temps), 60)
        texte(ecran, f"Durée : {mm} min {ss:02d} s   ·   Noyés : {self.monde.noyes[self.camp]}", (W // 2, H // 2 + 24), 15, GRIS, centre=True)
        if self.mode == "client":
            texte(ecran, "L'hôte peut relancer une partie (N)   ·   Échap : menu", (W // 2, H // 2 + 70), 17, OR, centre=True)
        else:
            texte(ecran, "Clic, Entrée ou N : nouvelle île   ·   Échap : menu", (W // 2, H // 2 + 70), 17, OR, centre=True)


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
        self.construire()

    def construire(self):
        cx, y0 = W // 2, 300
        b = []

        def bouton(n, libelle, action, sous=None, largeur=380, actif=True):
            b.append(Bouton((cx - largeur // 2, y0 + n * 68, largeur, 56), libelle, action, 20, actif, sous))

        if self.page == "principal":
            bouton(0, "Jouer contre l'ordinateur", lambda: self.aller("solo"), "un dieu rival, une île")
            bouton(1, "Partie en réseau local", lambda: self.aller("reseau"), "deux PC sur le même réseau")
            bouton(2, "Bac à sable", lambda: self.app.aller(Partie(self.app, "bac")), "modeler en paix, sans adversaire")
            bouton(3, "Quitter", self.app.quitter)
        elif self.page == "solo":
            for n, (niv, sous) in enumerate((("facile", "il prend son temps"), ("normal", "un adversaire honnête"),
                                             ("difficile", "rapide et agressif"))):
                bouton(n, niv.capitalize(), (lambda nv=niv: self.app.aller(Partie(self.app, "solo", nv))), sous)
            bouton(3, "Retour", lambda: self.aller("principal"))
        elif self.page == "reseau":
            bouton(0, "Héberger une partie", self.heberger, "vous jouez les bleus")
            bouton(1, "Rejoindre une partie", lambda: self.aller("rejoindre"), "vous jouez les rouges")
            bouton(2, "Retour", lambda: self.aller("principal"))
        elif self.page == "heberger":
            bouton(3, "Annuler", lambda: self.aller("reseau"))
        elif self.page == "rejoindre":
            if self.ecouteur is None:
                self.ecouteur = reseau.Ecouteur()
            if self.saisie is None:
                self.saisie = Saisie((cx - 190, y0 + 230, 260, 44), "192.168.1.")
            for n, (ip, nom, port) in enumerate(self.parties[:3]):
                b.append(Bouton((cx - 250, y0 + 22 + n * 62, 500, 52), nom, (lambda a=ip, p=port: self.connecter(a, p)),
                                18, True, f"{ip} — cliquer pour rejoindre"))
            b.append(Bouton((cx + 80, y0 + 230, 110, 44), "Rejoindre", lambda: self.connecter(self.saisie.valeur.strip()), 16))
            b.append(Bouton((cx - 190, y0 + 300, 380, 50), "Retour", lambda: self.aller("reseau"), 18))
        self.boutons = b

    def heberger(self):
        try:
            self.hote = reseau.Hote(f"Partie de {socket.gethostname()}"[:40])
        except OSError as e:
            self.aller("reseau", f"Impossible d'ouvrir le port {PORT_TCP} : {e.strerror or e}")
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
                res["err"] = str(e)
        th = threading.Thread(target=tache, daemon=True)
        th.start()
        self.essai = (th, res)
        self.message = f"Connexion à {adresse}…"

    def evenement(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            if self.page == "principal":
                self.app.quitter()
            else:
                self.aller("reseau" if self.page in ("heberger", "rejoindre") else "principal")
            return
        if e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
            pygame.display.toggle_fullscreen()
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
        if self.page == "heberger" and self.hote and self.hote.connexion:
            hote, self.hote = self.hote, None
            self.app.aller(Partie(self.app, "hote", connexion=hote.connexion, hote=hote))
            return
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
                conn, _ = res["ok"]
                if self.ecouteur:
                    self.ecouteur.fermer()
                    self.ecouteur = None
                self.app.aller(Partie(self.app, "client", connexion=conn))
            else:
                self.message = "Échec : " + res.get("err", "inconnu")

    def dessiner(self, ecran):
        self.app.demo.dessiner(ecran)
        voile = pygame.Surface((W, H), pygame.SRCALPHA)
        for y in range(0, H, 4):
            a = int(70 + 90 * abs(y - H * .55) / H)
            pygame.draw.rect(voile, (6, 10, 24, a), (0, y, W, 4))
        ecran.blit(voile, (0, 0))
        flot = math.sin(self.t * 1.2) * 4
        ecran.blit(self.titre, (W // 2 - self.titre.get_width() // 2, 70 + flot))
        texte(ecran, "Façonnez la terre. Guidez vos fidèles. Faites reculer le dieu rival.",
              (W // 2, 200), 18, (230, 222, 200), centre=True)
        sous_titres = {"solo": "Choisissez la force de votre rival", "reseau": "Deux PC sur le même réseau local",
                       "heberger": "", "rejoindre": "Parties trouvées sur le réseau local"}
        if self.page in sous_titres and sous_titres[self.page]:
            texte(ecran, sous_titres[self.page], (W // 2, 258), 17, OR, gras=True, centre=True)
        if self.page == "heberger":
            pts = "." * (1 + int(self.t * 2) % 3)
            panneau(ecran, pygame.Rect(W // 2 - 300, 290, 600, 180), 210)
            texte(ecran, f"En attente d'un second joueur{pts}", (W // 2, 310), 22, OR, gras=True, centre=True)
            texte(ecran, f"Adresse de ce PC : {reseau.adresse_locale()}", (W // 2, 352), 18, TEXTE, centre=True)
            texte(ecran, "Sur l'autre PC : Partie en réseau local → Rejoindre une partie.", (W // 2, 390), 15, GRIS, centre=True)
            texte(ecran, "La partie y apparaît toute seule (sinon, saisir l'adresse ci-dessus).", (W // 2, 414), 15, GRIS, centre=True)
        if self.page == "rejoindre":
            if not self.parties:
                pts = "." * (1 + int(self.t * 2) % 3)
                texte(ecran, f"Recherche des parties{pts}", (W // 2, 330), 17, GRIS, centre=True)
            texte(ecran, "ou adresse IP de l'hôte :", (W // 2 - 190, 505), 14, GRIS)
            self.saisie.dessiner(ecran, 1 / FPS)
        for b in self.boutons:
            b.dessiner(ecran)
        if self.message:
            texte(ecran, self.message, (W // 2, H - 60), 16, ROUGE_ERREUR if self.message.startswith(("Échec", "Impossible")) else OR, centre=True)
        texte(ecran, "Terra Divina — logiciel libre (GNU GPL v3)", (W - 14, H - 24), 12, (140, 140, 150), droite=True)
        mus = self.app.musique
        etat = "activée" if mus.active else "coupée"
        texte(ecran, f"↑ ↓ + Entrée : choisir   ·   M : musique {etat}", (14, H - 24), 12, (160, 160, 170))


# ====================================================================== application
class Application:
    def __init__(self, ecran=None):
        if ecran is None:
            pygame.init()
            pygame.display.set_caption("Terra Divina")
            ecran = pygame.display.set_mode((W, H), pygame.SCALED | pygame.RESIZABLE)
            try:
                icone = sprite_habitation(4, 0)
                pygame.display.set_icon(icone.subsurface(icone.get_bounding_rect()))
            except pygame.error:
                pass
        pygame.key.set_repeat()
        pygame.key.start_text_input()
        self.ecran = ecran
        self.demo = None
        self.actif = True
        self.defilement_bord = True     # défilement quand la souris touche le bord de l'écran
        self.musique = Musique()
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
                if e.type == pygame.QUIT:
                    self.actif = False
                elif e.type == pygame.KEYDOWN and e.key == pygame.K_m and \
                        not (isinstance(self.scene, Menu) and self.scene.page == "rejoindre"):
                    actif = self.musique.basculer()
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
