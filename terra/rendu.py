"""Dessin du monde : relief éclairé, eau animée, végétation, bâtiments, fidèles, effets."""
import math
import os
import random

import pygame

from .regles import (NIVEAUX, FORCE_MAX, COTE_EMPRISE, N, MAXH, TW, TH, HS, ORIGINE_X, ORIGINE_Y, SURF_W, SURF_H,
                     CAMPS, RAYON_SEISME, clamp)

NV = N + 1
SEUIL_VIE_ROUGE = .35
MER_PROFONDE = (22, 66, 138)
MER_HAUTE = (72, 178, 196)
DOSSIER_POLICES = os.path.join(os.path.dirname(__file__), "polices")
_polices = {}


def convertir(surf, alpha=True):
    """Convertit au format de l'écran (blits bien plus rapides) si une fenêtre existe."""
    if pygame.display.get_surface() is None:
        return surf
    return surf.convert_alpha() if alpha else surf.convert()


def police(taille, gras=False, serif=False):
    cle = (taille, gras, serif)
    if cle not in _polices:
        nom = "DejaVuSerif-Bold.ttf" if serif else ("DejaVuSans-Bold.ttf" if gras else "DejaVuSans.ttf")
        try:
            _polices[cle] = pygame.font.Font(os.path.join(DOSSIER_POLICES, nom), taille)
        except (OSError, FileNotFoundError):
            _polices[cle] = pygame.font.SysFont("dejavusans,arial", taille, bold=gras)
    return _polices[cle]


def iso(i, j, h):
    return (ORIGINE_X + (i - j) * TW / 2, ORIGINE_Y + (i + j) * TH / 2 - h * HS)


def inverse_iso(sx, sy, h):
    X = (sx - ORIGINE_X) / (TW / 2)
    Y = (sy - ORIGINE_Y + h * HS) / (TH / 2)
    return (X + Y) / 2, (Y - X) / 2


def melange(c1, c2, t):
    return (int(c1[0] + (c2[0] - c1[0]) * t), int(c1[1] + (c2[1] - c1[1]) * t), int(c1[2] + (c2[2] - c1[2]) * t))


def teinte(c, k):
    return (int(clamp(c[0] * k, 0, 255)), int(clamp(c[1] * k, 0, 255)), int(clamp(c[2] * k, 0, 255)))


def hachage(i, j, graine=0):
    v = (i * 73856093) ^ (j * 19349663) ^ (graine * 83492791)
    v = (v ^ (v >> 13)) * 1274126177
    return ((v ^ (v >> 16)) & 0xFFFF) / 65535.0


PALETTE = [  # (altitude moyenne, couleur)
    (0.0, (226, 212, 156)), (0.8, (216, 200, 138)), (1.05, (128, 184, 80)), (2.5, (100, 166, 66)),
    (4.0, (72, 138, 54)), (5.0, (84, 116, 62)), (5.6, (126, 118, 102)), (6.5, (150, 144, 134)),
    (7.0, (224, 228, 234)), (8.0, (248, 250, 252)),
]


def couleur_altitude(moy):
    for (h0, c0), (h1, c1) in zip(PALETTE, PALETTE[1:]):
        if moy <= h1:
            return melange(c0, c1, (moy - h0) / (h1 - h0))
    return PALETTE[-1][1]


_L = (-0.62, 0.22, 0.75)
_Ln = math.sqrt(sum(v * v for v in _L))
LUMIERE = tuple(v / _Ln for v in _L)


def eclairage(c):
    """Facteur de luminosité d'une case selon sa pente (lumière venant du haut-gauche de l'écran)."""
    gx = ((c[1] + c[2]) - (c[0] + c[3])) * .5
    gy = ((c[2] + c[3]) - (c[0] + c[1])) * .5
    nx, ny, nz = -gx * .62, -gy * .62, 1.0
    n = math.sqrt(nx * nx + ny * ny + nz * nz)
    d = (nx * LUMIERE[0] + ny * LUMIERE[1] + nz * LUMIERE[2]) / n
    return clamp(.3 + .7 * d / LUMIERE[2], .55, 1.3)


# ====================================================================== sprites
def _pg(s, col, pts, contour=True):
    pygame.draw.polygon(s, col, pts)
    if contour:
        pygame.draw.polygon(s, teinte(col, .72), pts, 1)


class Croquis:
    """Petit outil pour dessiner des volumes isométriques dans un sprite."""

    def __init__(self, taille=(104, 104), ancre=(52, 82), k=1.0, kz=1.0):
        """k : échelle au sol (emprise de la demeure), kz : échelle des hauteurs."""
        self.s = pygame.Surface(taille, pygame.SRCALPHA)
        self.ax, self.ay = ancre
        self.k, self.kz = k, kz

    def p(self, i, j, z=0.0):
        k = self.k
        return (self.ax + (i - j) * k * TW / 2, self.ay + (i + j) * k * TH / 2 - z * self.kz)

    def ombre(self, a, b, ox=0.0, oy=0.0, decal=.16, alpha=70):
        o = pygame.Surface(self.s.get_size(), pygame.SRCALPHA)
        pts = [self.p(ox - a + decal, oy + b + decal * .4), self.p(ox + a + decal, oy + b + decal * .4),
               self.p(ox + a + decal, oy - b + decal * .4), self.p(ox - a + decal, oy - b + decal * .4)]
        pygame.draw.polygon(o, (0, 0, 0, alpha), pts)
        self.s.blit(o, (0, 0))

    def boite(self, ox, oy, a, b, h, mur, z0=0.0, toit=None, couleur_toit=None, toit_h=0.0, haut=None):
        p = self.p
        L, F, R, B = p(ox - a, oy + b, z0), p(ox + a, oy + b, z0), p(ox + a, oy - b, z0), p(ox - a, oy - b, z0)
        up = lambda P, dz=h: (P[0], P[1] - dz)
        Lh, Fh, Rh, Bh = up(L), up(F), up(R), up(B)
        _pg(self.s, teinte(mur, 1.0), [L, F, Fh, Lh])
        _pg(self.s, teinte(mur, .74), [F, R, Rh, Fh])
        ct = couleur_toit or mur
        zt = z0 + h
        if toit is None:
            _pg(self.s, haut or teinte(mur, 1.12), [Bh, Rh, Fh, Lh])
        elif toit == "pignon":
            e = .05
            l2, f2, r2, b2 = p(ox - a - e, oy + b + e, zt), p(ox + a + e, oy + b + e, zt), \
                p(ox + a + e, oy - b - e, zt), p(ox - a - e, oy - b - e, zt)
            rb, rf = p(ox - a - e, oy, zt + toit_h), p(ox + a + e, oy, zt + toit_h)
            _pg(self.s, teinte(mur, .74), [Fh, Rh, p(ox + a, oy, zt + toit_h)])
            _pg(self.s, teinte(ct, .78), [b2, r2, rf, rb])
            _pg(self.s, teinte(ct, 1.04), [l2, f2, rf, rb])
            pygame.draw.line(self.s, teinte(ct, 1.25), rb, rf, 1)
        elif toit == "pyramide":
            e = .05
            l2, f2, r2 = p(ox - a - e, oy + b + e, zt), p(ox + a + e, oy + b + e, zt), p(ox + a + e, oy - b - e, zt)
            sommet = p(ox, oy, zt + toit_h)
            _pg(self.s, teinte(ct, 1.05), [l2, f2, sommet])
            _pg(self.s, teinte(ct, .78), [f2, r2, sommet])
        elif toit == "creneaux":
            _pg(self.s, haut or teinte(mur, 1.12), [Bh, Rh, Fh, Lh])
            n = max(2, int(round(a * 2 / .1)))
            for k in range(n + 1):
                if k % 2 == 0:
                    t = k / n
                    for (x0, y0), (x1, y1) in (((ox - a, oy + b), (ox + a, oy + b)), ((ox + a, oy + b), (ox + a, oy - b))):
                        ci, cj = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                        self.boite(ci, cj, .035, .035, 3, mur, z0=zt)
        return {"L": L, "F": F, "R": R, "haut": zt}

    def fenetre(self, P0, P1, u0, u1, z0, z1, col=(52, 42, 40)):
        q = lambda u, z: (P0[0] + (P1[0] - P0[0]) * u, P0[1] + (P1[1] - P0[1]) * u - z)
        pygame.draw.polygon(self.s, col, [q(u0, z0), q(u1, z0), q(u1, z1), q(u0, z1)])

    def drapeau(self, x, y, haut, camp, taille=1.0):
        coul = CAMPS[camp][1]
        pygame.draw.line(self.s, (78, 58, 40), (x, y), (x, y - haut), 1)
        w, hh = 9 * taille, 6 * taille
        pts = [(x + 1, y - haut), (x + 1 + w, y - haut + hh * .35), (x + 1 + w * .9, y - haut + hh * .8), (x + 1, y - haut + hh)]
        pygame.draw.polygon(self.s, coul, pts)
        pygame.draw.polygon(self.s, CAMPS[camp][2], pts, 1)


ECHELLE_SPRITE = [(1, 1), (1, 1), (1.8, 1.35), (1.85, 1.45), (2.75, 1.7)]   # (sol, hauteur) par type


def sprite_habitation(niveau, camp):
    """Sprite d'une demeure ; l'ancre (52·k, 82·k) est le centre de son emprise au sol."""
    k, kz = ECHELLE_SPRITE[niveau]
    c = Croquis((int(104 * k), int(104 * k)), (int(52 * k), int(82 * k)), k, kz)
    toit = CAMPS[camp][3]
    platre, bois, pierre = (234, 224, 204), (146, 100, 60), (170, 166, 158)
    if niveau == 0:                                     # tente
        c.ombre(.24, .24)
        L, F, R = c.p(-.24, .24), c.p(.24, .24), c.p(.24, -.24)
        sommet = c.p(0, 0, 15)
        toile = (232, 216, 178)
        _pg(c.s, toile, [L, F, sommet])
        _pg(c.s, teinte(toile, .78), [F, R, sommet])
        m = ((L[0] + F[0]) / 2, (L[1] + F[1]) / 2)
        pygame.draw.polygon(c.s, (70, 50, 40), [(m[0] - 2, m[1]), (m[0] + 3, m[1] + 1), (sommet[0] + .5, sommet[1] + 7)])
        pygame.draw.line(c.s, CAMPS[camp][1], ((L[0] + sommet[0]) / 2, (L[1] + sommet[1]) / 2),
                         ((F[0] + sommet[0]) / 2, (F[1] + sommet[1]) / 2), 2)
        c.drapeau(sommet[0], sommet[1], 6, camp, .7)
    elif niveau == 1:                                   # hutte
        c.ombre(.24, .24)
        k = c.boite(0, 0, .2, .2, 7, bois, toit="pyramide", couleur_toit=(214, 184, 98), toit_h=10)
        c.fenetre(k["L"], k["F"], .4, .62, 0, 5, (48, 34, 26))
        s = c.p(0, 0, k["haut"] + 10)
        c.drapeau(s[0], s[1], 7, camp, .8)
    elif niveau == 2:                                   # maison
        c.ombre(.3, .24)
        c.boite(.16, -.12, .035, .035, 16, (150, 92, 70))       # cheminée (derrière)
        k = c.boite(0, 0, .28, .2, 10, platre, toit="pignon", couleur_toit=toit, toit_h=8)
        c.fenetre(k["L"], k["F"], .14, .36, 3, 7)
        c.fenetre(k["L"], k["F"], .6, .78, 0, 7, (96, 62, 40))   # porte
        c.fenetre(k["F"], k["R"], .3, .62, 3, 7, (44, 36, 36))
        s = c.p(-.3, 0, k["haut"] + 8)
        c.drapeau(s[0], s[1], 7, camp, .8)
    elif niveau == 3:                                   # manoir
        c.ombre(.4, .3)
        k = c.boite(.05, .02, .34, .22, 12, platre, toit="pignon", couleur_toit=toit, toit_h=9)
        for u in (.1, .32, .74):
            c.fenetre(k["L"], k["F"], u, u + .12, 4, 9)
        c.fenetre(k["L"], k["F"], .5, .62, 0, 8, (96, 62, 40))
        c.fenetre(k["F"], k["R"], .25, .5, 4, 9)
        t = c.boite(-.24, .2, .12, .12, 22, (226, 214, 192), toit="pyramide", couleur_toit=toit, toit_h=11)
        c.fenetre(t["L"], t["F"], .35, .65, 12, 17)
        s = c.p(-.24, .2, t["haut"] + 11)
        c.drapeau(s[0], s[1], 9, camp, 1)
    else:                                               # château
        c.ombre(.46, .46, alpha=80)
        for (ox, oy) in ((-.4, -.4),):
            c.boite(ox, oy, .1, .1, 16, pierre, toit="creneaux")
        k = c.boite(0, 0, .42, .42, 9, pierre, toit="creneaux", haut=(150, 146, 138))
        d = c.boite(-.04, -.04, .2, .2, 24, (180, 176, 168), toit="creneaux")
        c.fenetre(d["L"], d["F"], .4, .6, 13, 19, (40, 36, 40))
        c.fenetre(d["F"], d["R"], .4, .6, 13, 19, (40, 36, 40))
        for (ox, oy) in ((.4, -.4), (-.4, .4), (.4, .4)):
            c.boite(ox, oy, .1, .1, 16, pierre, toit="pyramide", couleur_toit=toit, toit_h=9)
        c.fenetre(k["L"], k["F"], .42, .6, 0, 7, (54, 40, 32))   # porte
        s = c.p(-.04, -.04, d["haut"] + 3)
        c.drapeau(s[0], s[1], 14, camp, 1.3)
    return c.s


RANGS = ["Vagabond", "Paysan", "Milicien", "Chevalier", "Prince"]


SEUILS_RANGS = [3, 12, 36, 120]     # force d'une tente, hutte, maison, manoir pleins


def rang_force(force):
    """Apparence d'un fidèle selon sa force : vagabond, paysan, milicien, chevalier, prince."""
    for k, seuil in enumerate(SEUILS_RANGS):
        if force <= seuil:
            return k
    return 4


def dessiner_perso(s, rang, camp, pas, rebond, attaque):
    """Un personnage sur une surface 20×32, pieds en (10, 28). attaque : None, 0 (arme levée) ou 1 (frappe)."""
    coul, sombre = CAMPS[camp][1], CAMPS[camp][2]
    peau, peau_s = (240, 206, 170), (214, 176, 140)
    ligne, rect, cercle, poly = pygame.draw.line, pygame.draw.rect, pygame.draw.circle, pygame.draw.polygon
    pygame.draw.ellipse(s, (0, 0, 0, 70), (4, 25, 12, 5))
    taille = (0, 1, 1, 2, 3)[rang]                 # les puissants sont un peu plus grands
    y0 = 28 - rebond
    yh = y0 - 6 - taille                           # hanches
    yt = yh - 7 - taille                           # haut du buste
    cx = 10
    # ---- cape du prince, derrière tout le reste
    if rang == 4:
        poly(s, sombre, [(cx - 3, yt + 1), (cx + 3, yt + 1), (cx + 6, y0 - 1), (cx - 6, y0 - 1)])
        ligne(s, coul, (cx - 5, y0 - 2), (cx + 5, y0 - 2), 1)
    # ---- jambes
    jambes = {0: (122, 104, 84), 1: (104, 78, 50), 2: (80, 60, 42), 3: (150, 154, 164), 4: (236, 228, 214)}[rang]
    ligne(s, jambes, (cx - 1, yh), (cx - 1 - pas, y0), 2)
    ligne(s, jambes, (cx + 1, yh), (cx + 1 + pas, y0), 2)
    if rang >= 3:                                  # bottes
        ligne(s, (60, 44, 34), (cx - 2 - pas, y0), (cx - pas, y0), 2)
        ligne(s, (60, 44, 34), (cx + pas, y0), (cx + 2 + pas, y0), 2)
    # ---- buste
    if rang == 0:                                  # haillons rapiécés, dos voûté
        poly(s, (118, 104, 86), [(cx - 3, yt + 1), (cx + 3, yt), (cx + 4, yh + 1), (cx - 1, yh + 2), (cx - 3, yh)])
        rect(s, (96, 84, 70), (cx + 1, yt + 2, 2, 3))
        s.set_at((cx - 2, yh), coul)                # un reste de tissu aux couleurs du camp
        s.set_at((cx - 1, yh), coul)
        s.set_at((cx - 2, yh - 1), coul)
    elif rang == 3:                                # cotte de mailles + tabard aux couleurs du camp
        rect(s, (168, 172, 182), (cx - 4, yt, 8, yh - yt + 1), border_radius=2)
        rect(s, coul, (cx - 2, yt + 1, 4, yh - yt + 1))
        ligne(s, (250, 230, 120), (cx, yt + 2), (cx, yt + 5), 1)
        ligne(s, (250, 230, 120), (cx - 1, yt + 3), (cx + 1, yt + 3), 1)
    elif rang == 4:                                # pourpoint brodé d'or
        rect(s, (250, 244, 232), (cx - 3, yt, 6, yh - yt + 1), border_radius=1)
        rect(s, coul, (cx - 3, yt, 2, yh - yt + 1))
        rect(s, coul, (cx + 1, yt, 2, yh - yt + 1))
        ligne(s, (236, 192, 70), (cx - 3, yh - 1), (cx + 2, yh - 1), 1)
        ligne(s, (236, 192, 70), (cx, yt), (cx, yh - 1), 1)
    else:                                          # tunique
        rect(s, coul, (cx - 3, yt, 6, yh - yt + 1), border_radius=1)
        rect(s, sombre, (cx, yt, 3, yh - yt + 1), border_top_right_radius=1)
        ligne(s, (90, 60, 36), (cx - 3, yh - 2), (cx + 2, yh - 2), 1)
    # ---- tête
    ty = yt - 3
    tx = cx + (1 if rang == 0 else 0)
    cercle(s, peau, (tx, ty), 3)
    s.set_at((tx + 1, ty), (60, 40, 30))
    if rang == 0:                                  # tignasse et barbe de plusieurs jours
        pygame.draw.arc(s, (70, 60, 52), (tx - 3, ty - 4, 7, 6), 0.0, 3.3, 2)
        ligne(s, (120, 100, 84), (tx - 1, ty + 2), (tx + 2, ty + 2), 1)
    elif rang == 1:                                # chapeau de paille
        pygame.draw.ellipse(s, (226, 196, 110), (tx - 5, ty - 3, 10, 3))
        rect(s, (206, 172, 90), (tx - 2, ty - 5, 5, 3), border_radius=1)
    elif rang == 2:                                # bonnet de cuir
        pygame.draw.arc(s, (120, 80, 46), (tx - 3, ty - 4, 7, 6), 0.0, 3.2, 3)
    elif rang == 3:                                # heaume
        rect(s, (178, 182, 192), (tx - 3, ty - 4, 7, 7), border_radius=2)
        ligne(s, (60, 60, 70), (tx - 1, ty), (tx + 3, ty), 1)
        ligne(s, coul, (tx, ty - 5), (tx, ty - 7), 2)          # plumet
    else:                                          # couronne
        pygame.draw.arc(s, (226, 190, 120), (tx - 3, ty - 4, 7, 6), 0.3, 2.8, 1)
        poly(s, (246, 204, 60), [(tx - 3, ty - 3), (tx - 3, ty - 6), (tx - 1, ty - 4), (tx, ty - 7),
                                 (tx + 1, ty - 4), (tx + 3, ty - 6), (tx + 3, ty - 3)])
        s.set_at((tx, ty - 4), (220, 40, 60))
    # ---- bras et objet porté
    epaule = (cx + 3, yt + 1)
    if attaque is None:
        main = (cx + 4 - pas, yt + 6)
    elif attaque == 0:
        main = (cx + 5, yt - 3)
    else:
        main = (cx + 7, yt + 3)
    if rang == 0:                                  # baluchon sur l'épaule
        ligne(s, (110, 80, 50), (cx - 5, yt - 3), (cx + 3, yt + 3), 1)
        cercle(s, (160, 140, 110), (cx - 5, yt - 3), 2)
        ligne(s, peau_s, epaule, (cx + 2, yt + 4), 1)
        if attaque is not None:                    # même un vagabond se défend… avec les poings
            ligne(s, peau_s, epaule, main, 1)
        return
    ligne(s, peau_s if rang < 3 else (168, 172, 182), epaule, main, 2 if rang >= 3 else 1)
    if rang == 1:                                  # fourche
        bout = (main[0] + (3 if attaque == 1 else 0), main[1] - (9 if attaque is None else 7))
        ligne(s, (130, 96, 56), (main[0], main[1] + 3), bout, 1)
        ligne(s, (150, 150, 150), (bout[0] - 1, bout[1]), (bout[0] + 1, bout[1]), 1)
        s.set_at((bout[0] - 1, bout[1] - 1), (150, 150, 150))
        s.set_at((bout[0] + 1, bout[1] - 1), (150, 150, 150))
    elif rang == 2:                                # lance
        bout = (main[0] + (6 if attaque == 1 else 1), main[1] - (11 if attaque != 1 else 3))
        ligne(s, (120, 86, 50), (main[0] - (2 if attaque == 1 else 0), main[1] + 4), bout, 1)
        cercle(s, (200, 204, 214), bout, 1)
    else:                                          # épée (et bouclier pour le chevalier)
        if attaque == 1:
            pointe = (main[0] + 6, main[1] + 1)
        elif attaque == 0:
            pointe = (main[0] + 1, main[1] - 8)
        else:
            pointe = (main[0] + 1, main[1] - 7)
        ligne(s, (226, 230, 240), main, pointe, 1)
        ligne(s, (236, 192, 70), (main[0] - 1, main[1]), (main[0] + 1, main[1]), 1)
        if rang == 3:
            pygame.draw.ellipse(s, coul, (cx - 7, yt + 1, 6, 8))
            pygame.draw.ellipse(s, (236, 236, 240), (cx - 7, yt + 1, 6, 8), 1)
            ligne(s, (236, 236, 240), (cx - 4, yt + 2), (cx - 4, yt + 7), 1)


def sprites_fidele(camp):
    """Pour chaque rang : 4 images de marche + 2 de combat (arme levée, frappe), ancre en (10, 28)."""
    tous = []
    for rang in range(5):
        images = []
        for k in range(6):
            s = pygame.Surface((20, 32), pygame.SRCALPHA)
            if k < 4:
                dessiner_perso(s, rang, camp, (0, 1, 0, -1)[k], 1 if k % 2 else 0, None)
            else:
                dessiner_perso(s, rang, camp, 1 - (k - 4) * 2, 0, k - 4)
            images.append(s)
        tous.append(images)
    return tous


def sprites_arbres():
    arbres = []
    for k in range(3):                                  # conifères
        s = pygame.Surface((24, 34), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 60), (8, 27, 14, 5))
        pygame.draw.rect(s, (96, 66, 40), (11, 25, 3, 5))
        vert = ((44, 104, 52), (38, 96, 58), (52, 112, 46))[k]
        for n, (w, y) in enumerate(((10, 26), (8, 20), (6, 14))):
            pts = [(12 - w, y), (12 + w, y), (12, y - 10 + n)]
            pygame.draw.polygon(s, vert, pts)
            pygame.draw.polygon(s, teinte(vert, .7), [(12, y), (12 + w, y), (12, y - 10 + n)])
            pygame.draw.line(s, teinte(vert, 1.35), (12 - w + 2, y - 1), (12, y - 9 + n), 1)
        arbres.append(s)
    for k in range(3):                                  # feuillus
        s = pygame.Surface((24, 30), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 60), (7, 23, 15, 5))
        pygame.draw.rect(s, (104, 72, 44), (11, 18, 3, 8))
        vert = ((86, 150, 60), (74, 138, 56), (98, 156, 58))[k]
        for (cx, cy, r, f) in ((9, 15, 6, .85), (15, 14, 6, .75), (12, 9, 7, 1.0), (10, 11, 4, 1.15)):
            pygame.draw.circle(s, teinte(vert, f), (cx, cy), r)
        pygame.draw.circle(s, teinte(vert, 1.3), (10, 7), 2)
        arbres.append(s)
    rochers = []
    for k in range(2):
        s = pygame.Surface((20, 14), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 60), (4, 9, 14, 4))
        gris = ((128, 124, 118), (112, 108, 104))[k]
        pts = [(3, 11), (5, 5), (10, 2), (15, 4), (17, 10), (12, 12)]
        pygame.draw.polygon(s, gris, pts)
        pygame.draw.polygon(s, teinte(gris, 1.3), [(5, 5), (10, 2), (11, 7), (6, 9)])
        pygame.draw.polygon(s, teinte(gris, .7), pts, 1)
        rochers.append(s)
    return arbres, rochers


def sprite_nuage(rng):
    w, h = 300, 150
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    for _ in range(9):
        cx, cy = rng.uniform(70, w - 70), rng.uniform(45, h - 45)
        r = rng.uniform(28, 50)
        for k in range(6, 0, -1):
            pygame.draw.ellipse(s, (0, 0, 0, 6), (cx - r * k / 4, cy - r * k / 8, r * k / 2, r * k / 4))
    return s


# ====================================================================== rendu du monde
class Particule:
    __slots__ = ("x", "y", "vx", "vy", "vie", "duree", "col", "r", "g")

    def __init__(self, x, y, vx, vy, duree, col, r, g=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.vie = self.duree = duree
        self.col, self.r, self.g = col, r, g


class Rendu:
    def __init__(self):
        self.terrain = None
        self.masque = None
        self.prof = None
        self.version = -1
        self.reflets = []
        self.arbres = {}                # case -> (sprite, x, y, profondeur)
        self.mini = None
        self.mini_sale = True
        self.t_mini = 0.0
        self.particules = []
        self.secousse = 0.0
        self.anneaux = []               # (x, y, rayon max, vie, durée, couleur)
        self.cache_hab = {}
        self.fideles_img = [[[convertir(i) for i in rang] for rang in sprites_fidele(c)] for c in (0, 1)]
        self.fideles_miroir = [[pygame.transform.flip(i, True, False) for i in rang[4:]] for rang in self.fideles_img[1]]
        arbres, rochers = sprites_arbres()
        self.img_arbres = [convertir(i) for i in arbres]
        self.img_rochers = [convertir(i) for i in rochers]
        rng = random.Random(7)
        self.nuages = [[rng.uniform(0, SURF_W), rng.uniform(0, SURF_H), convertir(sprite_nuage(rng)), rng.uniform(6, 12)]
                       for _ in range(4)]
        self.segments_territoire = []
        self.t_territoire = 0.0
        self.chiffres = {}
        self.grille = True

    # ------------------------------------------------------------ terrain
    def profondeurs(self, monde):
        """Distance (en cases) de chaque case d'eau à la terre la plus proche, jusqu'à 6."""
        prof = [[0] * N for _ in range(N)]
        file = []
        for i in range(N):
            for j in range(N):
                if monde.eau(i, j):
                    prof[i][j] = 99
                else:
                    file.append((i, j))
        k = 0
        while k < len(file):
            i, j = file[k]
            k += 1
            d = prof[i][j] + 1
            if d > 6:
                continue
            for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if 0 <= a < N and 0 <= b < N and prof[a][b] > d:
                    prof[a][b] = d
                    file.append((a, b))
        return prof

    def couleur_case(self, monde, i, j, prof):
        c = monde.coins(i, j)
        bruit = hachage(i, j)
        if max(c) == 0:
            d = min(prof[i][j], 6)
            base = melange(MER_HAUTE, MER_PROFONDE, (d - 1) / 5) if d < 99 else MER_PROFONDE
            return teinte(base, 1 + (bruit - .5) * .04), True
        moy = sum(c) / 4
        if (i, j) in monde.marais:
            base = melange((70, 84, 46), (52, 70, 58), bruit)
            return teinte(base, eclairage(c) * (1 + (bruit - .5) * .1)), False
        if min(c) == 0:
            base = melange((222, 208, 152), (190, 196, 120), clamp(moy - .5, 0, 1) * .5)
        else:
            base = couleur_altitude(moy)
            if 1 <= moy < 5:            # nuances dans l'herbe
                base = melange(base, (150, 170, 74), hachage(i // 3, j // 3, 5) * .22)
        return teinte(base, eclairage(c) * (1 + (bruit - .5) * .07)), False

    def bbox_case(self, i, j):
        x0, _ = iso(i, j + 1, 0)
        x1, _ = iso(i + 1, j, 0)
        _, y0 = iso(i, j, MAXH)
        _, y1 = iso(i + 1, j + 1, 0)
        return pygame.Rect(int(x0) - 1, int(y0) - 1, int(x1 - x0) + 3, int(y1 - y0) + 3)

    def cases_dans(self, zone):
        """Cases dont le dessin peut toucher le rectangle écran `zone`, dans l'ordre de dessin."""
        d0 = int((zone.left - ORIGINE_X) / (TW / 2)) - 2
        d1 = int((zone.right - ORIGINE_X) / (TW / 2)) + 2
        s0 = max(0, int((zone.top - ORIGINE_Y) / (TH / 2)) - 3)
        s1 = min(2 * N - 2, int((zone.bottom - ORIGINE_Y + MAXH * HS) / (TH / 2)) + 3)
        for s in range(s0, s1 + 1):
            for i in range(max(0, s - N + 1), min(N, s + 1)):
                if d0 <= 2 * i - s <= d1:
                    yield i, s - i

    def dessiner_cases(self, monde, zone=None, cote=True):
        if cote or self.prof is None:           # la profondeur de la mer ne change que si la côte bouge
            self.prof = self.profondeurs(monde)
        prof = self.prof
        surf, masque = self.terrain, self.masque
        if zone is None:
            surf.fill(MER_PROFONDE)
            masque.fill((255, 255, 255))
        else:
            surf.set_clip(zone)
            masque.set_clip(zone)
            surf.fill(MER_PROFONDE, zone)
            masque.fill((255, 255, 255), zone)
        if zone is None:
            ordre = ((i, s - i) for s in range(2 * N - 1) for i in range(max(0, s - N + 1), min(N, s + 1)))
        else:
            ordre = self.cases_dans(zone)
        for i, j in ordre:
            if True:
                c = monde.coins(i, j)
                pts = [iso(i, j, c[0]), iso(i + 1, j, c[1]), iso(i + 1, j + 1, c[2]), iso(i, j + 1, c[3])]
                col, eau = self.couleur_case(monde, i, j, prof)
                pygame.draw.polygon(surf, col, pts)
                if not eau:
                    if (i, j) in monde.marais:
                        self.dessiner_marais(surf, i, j, c[0])
                    if self.grille:
                        pygame.draw.polygon(surf, teinte(col, .93), pts, 1)
                    pygame.draw.polygon(masque, (0, 0, 0), pts)
                else:
                    pygame.draw.polygon(masque, (255, 255, 255), pts)
        surf.set_clip(None)
        masque.set_clip(None)
        return prof

    def dessiner_marais(self, surf, i, j, h):
        """Flaques d'eau croupie et roseaux sur une case de marécage."""
        for k in range(3):
            u, v = .2 + hachage(i, j, 40 + k) * .6, .2 + hachage(i, j, 50 + k) * .6
            x, y = iso(i + u, j + v, h)
            w = 6 + int(hachage(i, j, 60 + k) * 6)
            pygame.draw.ellipse(surf, (58, 88, 84), (x - w / 2, y - 2, w, 4))
            pygame.draw.ellipse(surf, (90, 124, 112), (x - w / 2 + 1, y - 2, w - 3, 2))
        for k in range(4):
            u, v = .15 + hachage(i, j, 70 + k) * .7, .15 + hachage(i, j, 80 + k) * .7
            x, y = iso(i + u, j + v, h)
            haut = 4 + int(hachage(i, j, 90 + k) * 4)
            pygame.draw.line(surf, (96, 112, 52), (x, y), (x - 1, y - haut), 1)
            pygame.draw.line(surf, (110, 126, 60), (x + 2, y), (x + 3, y - haut + 1), 1)
            pygame.draw.rect(surf, (96, 66, 40), (x - 2, y - haut - 2, 2, 3))

    def placer_reflets(self, prof, zone=None, rng=None):
        rng = rng or random.Random(11)
        nouveaux = []
        cases = ((i, j) for i in range(N) for j in range(N)) if zone is None else self.cases_dans(zone)
        for i, j in cases:
            if True:
                d = prof[i][j]
                if d == 0:
                    continue
                densite = 1.4 if d == 1 else (.5 if d < 4 else .3)
                n = int(densite) + (1 if rng.random() < densite % 1 else 0)
                for _ in range(n):
                    u, v = rng.uniform(.15, .85), rng.uniform(.15, .85)
                    x, y = iso(i + u, j + v, 0)
                    if zone is not None and not zone.collidepoint(x, y):
                        continue
                    if 0 <= x < SURF_W and 0 <= y < SURF_H and self.masque.get_at((int(x), int(y)))[0] > 128:
                        base = self.terrain.get_at((int(x), int(y)))
                        cote = d == 1
                        col = melange(base, (255, 255, 255), .75 if cote else .45)
                        nouveaux.append((x, y, rng.uniform(0, 6.28), rng.uniform(1.2, 2.6),
                                         rng.randint(2, 4) if not cote else rng.randint(3, 6), col, cote))
        return nouveaux

    def placer_arbres(self, monde, cases):
        for (i, j) in cases:
            self.arbres.pop((i, j), None)
            if not (0 <= i < N and 0 <= j < N):
                continue
            c = monde.coins(i, j)
            if min(c) == 0 or (i, j) in monde.marais:
                continue
            moy = sum(c) / 4
            plat = c[0] == c[1] == c[2] == c[3]
            h1, h2 = hachage(i, j, 21), hachage(i, j, 33)
            if 1 <= moy < 5.3:
                if h1 < (.1 if plat else .24):
                    conif = moy > 3.4 or h2 < .25
                    img = self.img_arbres[(0 if conif else 3) + int(h2 * 2.99)]
                    u, v = .3 + hachage(i, j, 3) * .4, .3 + hachage(i, j, 4) * .4
                    self.arbres[(i, j)] = (img, i + u, j + v)
            elif 5.3 <= moy < 6.9 and h1 < .16:
                u, v = .3 + hachage(i, j, 3) * .4, .3 + hachage(i, j, 4) * .4
                self.arbres[(i, j)] = (self.img_rochers[int(h2 * 1.99)], i + u, j + v)

    def maj_terrain(self, monde):
        if self.version == monde.version and self.terrain is not None:
            return
        sales = monde.sales
        monde.sales = set()
        self.version = monde.version
        if self.terrain is None or sales is None or len(sales) > 600:
            self.terrain = convertir(pygame.Surface((SURF_W, SURF_H)), alpha=False)
            self.masque = pygame.Surface((SURF_W, SURF_H))
            prof = self.dessiner_cases(monde)
            self.reflets = self.placer_reflets(prof)
            self.arbres = {}
            self.placer_arbres(monde, [(i, j) for i in range(N) for j in range(N)])
        elif sales:
            cases = set()
            for (a, b) in sales:
                # près de l'eau, la couleur de la mer (profondeur) change aussi plus loin
                r = 6 if monde.h[a][b] <= 1 else 1
                for di in range(-r - 1, r + 1):
                    for dj in range(-r - 1, r + 1):
                        cases.add((a + di, b + dj))
            zone = None
            for (i, j) in cases:
                if 0 <= i < N and 0 <= j < N:
                    r = self.bbox_case(i, j)
                    zone = r if zone is None else zone.union(r)
            if zone is not None:
                cote = any(monde.h[a][b] <= 2 for (a, b) in sales)
                prof = self.dessiner_cases(monde, zone, cote)
                self.reflets = [r for r in self.reflets if not zone.collidepoint(r[0], r[1])]
                self.reflets += self.placer_reflets(prof, zone, random.Random(monde.version))
            proches = {(a + di, b + dj) for (a, b) in sales for di in (-1, 0) for dj in (-1, 0)}
            self.placer_arbres(monde, proches)
        self.mini_sale = True

    # ------------------------------------------------------------ mini-carte
    def mini_carte(self, largeur):
        if self.mini is None or (self.mini_sale and self.t_mini <= 0):
            k = largeur / SURF_W
            self.mini = pygame.transform.smoothscale(self.terrain, (largeur, int(SURF_H * k)))
            self.mini_sale = False
            self.t_mini = .4
        return self.mini

    # ------------------------------------------------------------ effets
    def ajouter_effets(self, monde, effets):
        rng = random.random
        for typ, x, y, camp in effets:
            sx, sy = iso(x, y, monde.altitude(x, y))
            if typ == "combat":
                for _ in range(10):
                    a = rng() * 6.28
                    v = 30 + rng() * 50
                    self.particules.append(Particule(sx, sy - 6, math.cos(a) * v, math.sin(a) * v * .6 - 20, .45,
                                                     (255, 236, 150) if rng() < .6 else (255, 255, 255), 1.6, 60))
            elif typ == "coup":            # un coup porté pendant un duel : étincelles + poussière
                for _ in range(4):
                    a = rng() * 6.28
                    v = 25 + rng() * 35
                    self.particules.append(Particule(sx, sy - 12, math.cos(a) * v, math.sin(a) * v * .5 - 25, .3,
                                                     (255, 244, 190) if rng() < .7 else (255, 255, 255), 1.3, 80))
                self.particules.append(Particule(sx + (rng() - .5) * 8, sy - 2, (rng() - .5) * 16, -8, .5,
                                                 (176, 160, 130), 2.6))
            elif typ == "englouti":            # un fidèle avalé par le marais : bulles de vase
                self.anneaux.append([sx, sy, 10, .9, .9, (120, 140, 90)])
                for _ in range(6):
                    self.particules.append(Particule(sx + (rng() - .5) * 6, sy, (rng() - .5) * 12, -18 - rng() * 14, .7,
                                                     (110, 130, 80), 2, 60))
            elif typ == "marais":
                for _ in range(40):
                    a, r = rng() * 6.28, rng() * RAYON_SEISME * .8
                    px, py = iso(x + math.cos(a) * r, y + math.sin(a) * r, monde.altitude(x, y))
                    self.particules.append(Particule(px, py, (rng() - .5) * 10, -10 - rng() * 20, 1.2 + rng() * .5,
                                                     (96, 120, 80) if rng() < .6 else (150, 170, 120), 2.5, 20))
            elif typ == "montagne":
                self.secousse = 1.0
                for _ in range(50):
                    a, r = rng() * 6.28, rng() * 4
                    h = monde.altitude(x + math.cos(a) * r, y + math.sin(a) * r)
                    px, py = iso(x + math.cos(a) * r, y + math.sin(a) * r, h)
                    self.particules.append(Particule(px, py, (rng() - .5) * 40, -40 - rng() * 50, 1.0 + rng() * .5,
                                                     (156, 140, 120), 3, 90))
            elif typ == "deluge":
                self.secousse = .6
                for _ in range(120):
                    px, py = rng() * SURF_W, rng() * SURF_H
                    self.particules.append(Particule(px, py, 0, 160, .6 + rng() * .5, (190, 220, 255), 1.4, 0))
            elif typ == "armageddon":
                self.secousse = 2.0
                for _ in range(160):
                    px, py = rng() * SURF_W, rng() * SURF_H
                    self.particules.append(Particule(px, py, (rng() - .5) * 20, 60 + rng() * 60, .8 + rng() * .8,
                                                     (255, 120 + int(rng() * 80), 40), 2, 0))
                self.anneaux.append([sx, sy, 160, 1.5, 1.5, (255, 140, 60)])
            elif typ == "rallie":              # un fidèle rejoint le chevalier : il s'évanouit en lumière
                for _ in range(5):
                    self.particules.append(Particule(sx, sy - 8, (rng() - .5) * 10, -30 - rng() * 20, .6,
                                                     (255, 230, 140), 1.6, 0))
            elif typ == "prise":
                col = CAMPS[camp][1]
                for _ in range(18):
                    a = rng() * 6.28
                    self.particules.append(Particule(sx + math.cos(a) * 6, sy - 10, math.cos(a) * 25,
                                                     -40 - rng() * 40, 1.0, col, 2.2, 40))
                self.anneaux.append([sx, sy, 26, .8, .8, col])
            elif typ == "construction":
                for _ in range(7):
                    self.particules.append(Particule(sx + (rng() - .5) * 14, sy - 2, (rng() - .5) * 20,
                                                     -10 - rng() * 12, .7, (226, 214, 184), 2.5))
            elif typ == "ruine":
                for _ in range(14):
                    self.particules.append(Particule(sx + (rng() - .5) * 16, sy - 6, (rng() - .5) * 50,
                                                     -30 - rng() * 30, .9, (140, 128, 116), 2.2, 90))
            elif typ == "epuise":              # mort d'épuisement : il s'effondre dans un peu de poussière
                for _ in range(8):
                    self.particules.append(Particule(sx + (rng() - .5) * 10, sy - 4, (rng() - .5) * 18, -12 - rng() * 10, .8,
                                                     (150, 140, 128), 2.2, 30))
            elif typ == "noyade":
                self.anneaux.append([sx, sy, 12, .9, .9, (220, 240, 255)])
                for _ in range(6):
                    self.particules.append(Particule(sx, sy, (rng() - .5) * 30, -40 - rng() * 20, .6,
                                                     (200, 230, 255), 1.5, 120))
            elif typ == "seisme":
                self.secousse = 1.3
                for _ in range(60):
                    a, r = rng() * 6.28, rng() * RAYON_SEISME
                    px, py = iso(x + math.cos(a) * r, y + math.sin(a) * r, 0)
                    h = monde.altitude(x + math.cos(a) * r, y + math.sin(a) * r)
                    self.particules.append(Particule(px, py - h * HS, (rng() - .5) * 30, -15 - rng() * 30,
                                                     1.2 + rng() * .6, (150, 124, 96), 3, 30))

    def maj(self, dt):
        self.t_mini -= dt
        self.t_territoire -= dt
        self.secousse = max(0.0, self.secousse - dt)
        vivantes = []
        for p in self.particules:
            p.vie -= dt
            if p.vie > 0:
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.vy += p.g * dt
                vivantes.append(p)
        self.particules = vivantes
        for a in self.anneaux:
            a[3] -= dt
        self.anneaux = [a for a in self.anneaux if a[3] > 0]
        for n in self.nuages:
            n[0] += n[3] * dt
            n[1] += n[3] * .35 * dt
            if n[0] > SURF_W + 50:
                n[0] = -n[2].get_width() - 50
            if n[1] > SURF_H + 50:
                n[1] = -n[2].get_height()

    def decalage_secousse(self, t):
        if self.secousse <= 0:
            return 0, 0
        k = self.secousse * 4
        return math.sin(t * 61) * k, math.cos(t * 47) * k * .6

    # ------------------------------------------------------------ territoire
    def territoire(self, monde, camp):
        """Segments (pointillés) de la frontière du territoire du camp, recalculés toutes les 0,5 s."""
        if self.t_territoire > 0:
            return self.segments_territoire
        self.t_territoire = .5
        segs = []
        g = monde.influence[camp]
        h = monde.h
        dedans = lambda a, b: 0 <= a <= N and 0 <= b <= N and g[a * NV + b]
        for a in range(NV):
            for b in range(NV):
                if not g[a * NV + b]:
                    continue
                for (da, db) in ((1, 0), (0, 1)):
                    a2, b2 = a + da, b + db
                    if a2 > N or b2 > N or not g[a2 * NV + b2]:
                        continue
                    # côté de bord : la cellule d'un côté est dedans, de l'autre dehors
                    oa, ob = (0, 1) if da else (1, 0)
                    if dedans(a + oa, b + ob) and dedans(a2 + oa, b2 + ob) and \
                            dedans(a - oa, b - ob) and dedans(a2 - oa, b2 - ob):
                        continue
                    if (a + b) % 2:
                        continue                # pointillés
                    segs.append((iso(a, b, h[a][b]), iso(a2, b2, h[a2][b2])))
        self.segments_territoire = segs
        return segs

    # ------------------------------------------------------------ dessin
    def chiffre(self, n):
        if n not in self.chiffres:
            p = police(10, gras=True)
            t = p.render(str(n), True, (255, 255, 255))
            o = p.render(str(n), True, (0, 0, 0))
            s = pygame.Surface((t.get_width() + 2, t.get_height() + 2), pygame.SRCALPHA)
            s.blit(o, (1, 1))
            s.blit(t, (0, 0))
            self.chiffres[n] = s
        return self.chiffres[n]

    def habitation(self, niveau, camp):
        """Sprite recadré + décalage par rapport au centre de la case."""
        cle = (niveau, camp)
        if cle not in self.cache_hab:
            img = sprite_habitation(niveau, camp)
            r = img.get_bounding_rect()
            k = ECHELLE_SPRITE[niveau][0]
            self.cache_hab[cle] = (convertir(img.subsurface(r).copy()), r.x - int(52 * k), r.y - int(82 * k) + 2)
        return self.cache_hab[cle]

    def jauge(self, s, x, y, pop, camp):
        """Jauge de force au-dessus d'un fidèle (pleine pour un château plein ; échelle racine carrée)."""
        w = 26
        r = pygame.Rect(int(x - w / 2), int(y), w, 5)
        pygame.draw.rect(s, (12, 14, 24), r.inflate(2, 2))
        pygame.draw.rect(s, (60, 60, 70), r)
        pygame.draw.rect(s, melange(CAMPS[camp][1], (255, 255, 255), .2), (r.x, r.y, max(1, int(w * min(1, math.sqrt(pop / FORCE_MAX)))), 5))
        ch = self.chiffre(pop)
        s.blit(ch, (x - ch.get_width() // 2, y - ch.get_height() - 1))

    def dessiner(self, monde, t, cible, origine, positions=None, curseur=None, camp_local=0, territoire=True,
                 nuages=True, zoom=1.0, selection=None):
        """Dessine à l'échelle 1, sur `cible`, la partie du monde dont le coin haut-gauche est `origine`."""
        self.maj_terrain(monde)
        s = cible
        ox, oy = origine
        w, h = s.get_size()
        vue = pygame.Rect(ox, oy, w, h)
        s.fill(MER_PROFONDE)
        utile = vue.clip(self.terrain.get_rect())
        if utile.w and utile.h:
            s.blit(self.terrain, (utile.x - ox, utile.y - oy), utile)
        marge = vue.inflate(120, 160)
        dedans = marge.collidepoint
        ligne = pygame.draw.line
        # reflets sur l'eau
        for (x, y, ph, vit, lg, col, cote) in self.reflets:
            if dedans(x, y):
                a = math.sin(t * vit + ph)
                if a > .45:
                    dx = math.sin(t * .7 + ph) * 1.5 - ox if cote else -ox
                    ligne(s, col, (x - lg / 2 + dx, y - oy), (x + lg / 2 + dx, y - oy), 1)
        if territoire and monde.limite_influence:
            col = melange(CAMPS[camp_local][1], (255, 255, 255), .35)
            for (x1, y1), (x2, y2) in self.territoire(monde, camp_local):
                if dedans(x1, y1):
                    ligne(s, col, (x1 - ox, y1 - oy), (x2 - ox, y2 - oy), 2)
        # objets triés par profondeur
        hb = monde.habitations
        objets = []
        occ = monde.occupation()
        for (i, j), (img, x, y) in self.arbres.items():
            if any((a, b) in occ for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1)):
                continue
            objets.append((x + y, 0, img, x, y))
        for (i, j), hab in hb.items():
            cx, cy = hab.centre()
            objets.append((cx + cy + .55 + .5 * COTE_EMPRISE[hab.niveau], 1, hab, cx, cy))
        for f in monde.fideles:
            x, y = positions.get(f.id, (f.x, f.y)) if positions else (f.x, f.y)
            objets.append((x + y, 2, f, x, y))
        for c in range(2):
            r = monde.ralliement[c]
            if r is not None:
                objets.append((r[0] + r[1], 3, c, r[0], r[1]))
            r = monde.rassemblement[c]
            if r is not None:
                objets.append((r[0] + r[1] - .01, 4, c, r[0], r[1]))
        objets.sort(key=lambda o: o[0])
        alt = monde.altitude
        blit = s.blit
        for _, typ, o, x, y in objets:
            sx, sy = iso(x, y, alt(x, y))
            if not dedans(sx, sy):
                continue
            sx -= ox
            sy -= oy
            if typ == 0:
                blit(o, (sx - o.get_width() // 2, sy - o.get_height() + 4))
            elif typ == 1:
                img, dx, dy = self.habitation(o.niveau, o.camp)
                blit(img, (sx + dx, sy + dy))
            elif typ == 2:
                rang = rang_force(o.pop)
                if o.mode in ("chevalier", "garde"):
                    rang = max(rang, 3)
                    a = .5 + .5 * math.sin(t * 5 + o.phase)
                    pygame.draw.ellipse(s, melange((255, 214, 90), (255, 255, 255), a), (sx - 12, sy - 4, 24, 9), 2)
                    for k in range(3):
                        ang = t * 3 + k * 2.094
                        pygame.draw.circle(s, (255, 230, 120), (int(sx + math.cos(ang) * 11), int(sy - 14 + math.sin(ang) * 5)), 1)
                imgs = self.fideles_img[o.camp][rang]
                if o.duel is not None:          # combat : on lève l'arme, on frappe
                    k = 4 + int(t * 6 + o.phase) % 2
                    img = imgs[k] if o.camp == 0 else self.fideles_miroir[rang][k - 4]
                    blit(img, (sx - 10 + (2 if o.camp else -2), sy - 28))
                else:
                    k = int(t * 8 + o.phase) % 4 if o.pause <= 0 or positions else 0
                    blit(imgs[k], (sx - 10, sy - 28))
                if o.vie < .97:                 # jauge de vie : verte, puis orange, puis rouge
                    w = 16
                    yv = int(sy - 32 - rang)
                    pygame.draw.rect(s, (12, 14, 24), (int(sx - w / 2) - 1, yv - 1, w + 2, 4))
                    col = (90, 210, 90) if o.vie > .6 else (240, 180, 60) if o.vie > SEUIL_VIE_ROUGE else (235, 70, 60)
                    pygame.draw.rect(s, col, (int(sx - w / 2), yv, max(1, int(w * o.vie)), 2))
                if o.id == selection:
                    self.jauge(s, sx, sy - 40 - rang, o.pop, o.camp)
                elif o.mode == "garde" or (zoom >= 1.5 and o.pop >= 7):
                    ch = self.chiffre(o.pop)
                    blit(ch, (sx - ch.get_width() // 2, sy - 40 - rang))
            elif typ == 4:                  # point de rassemblement du chevalier : épée plantée, cercle qui pulse
                coul = CAMPS[o][1]
                a = .5 + .5 * math.sin(t * 4)
                rr = 14 + 4 * a
                pygame.draw.ellipse(s, melange(coul, (255, 230, 140), a), (sx - rr, sy - rr * .5, 2 * rr, rr), 2)
                ligne(s, (236, 236, 250), (sx + 9, sy - 2), (sx + 9, sy - 24), 2)
                ligne(s, (236, 192, 70), (sx + 4, sy - 17), (sx + 14, sy - 17), 2)
            else:                           # drapeau de ralliement
                coul, sombre = CAMPS[o][1], CAMPS[o][2]
                ligne(s, (70, 50, 34), (sx, sy), (sx, sy - 34), 2)
                pts = []
                for k in range(7):
                    u = k / 6
                    pts.append((sx + 1 + u * 18, sy - 34 + math.sin(t * 6 - u * 4) * 2 * u))
                for k in range(6, -1, -1):
                    u = k / 6
                    pts.append((sx + 1 + u * 18, sy - 24 + math.sin(t * 6 - u * 4) * 2 * u))
                pygame.draw.polygon(s, coul, pts)
                pygame.draw.polygon(s, sombre, pts, 1)
                pygame.draw.circle(s, (230, 200, 90), (int(sx), int(sy - 35)), 2)
        # effets
        for a in self.anneaux:
            u = 1 - a[3] / a[4]
            r = max(1, int(a[2] * u))
            pygame.draw.ellipse(s, a[5], (a[0] - r - ox, a[1] - r * .5 - oy, 2 * r, r), 1)
        for p in self.particules:
            r = max(1, int(p.r * (p.vie / p.duree) + .5))
            pygame.draw.circle(s, p.col, (int(p.x - ox), int(p.y - oy)), r)
        if nuages:
            for x, y, img, _ in self.nuages:
                if vue.colliderect((x, y, img.get_width(), img.get_height())):
                    blit(img, (x - ox, y - oy))
        if curseur:
            self.dessiner_curseur(s, monde, *curseur, t=t, origine=origine)
        return s

    def dessiner_curseur(self, s, monde, i, j, outil, permis, camp, t=0.0, origine=(0, 0)):
        ox, oy = origine
        isoo = lambda a, b, hh: (iso(a, b, hh)[0] - ox, iso(a, b, hh)[1] - oy)
        h = monde.h
        col = (255, 236, 120) if permis else (240, 84, 70)
        zones = {1: (RAYON_SEISME, (255, 150, 60)), 3: (2, (130, 190, 90)), 4: (3, (200, 170, 130))}
        if outil == 7:                                       # armageddon : l'arène au centre
            outil, i, j = 4, N // 2, N // 2
            zones[4] = (6, (255, 120, 60))
        if outil in zones:                                   # sort de zone : cercle du rayon touché
            rayon, coul = zones[outil]
            pts = []
            for k in range(28):
                a = k / 28 * 6.283
                x = clamp(i + math.cos(a) * (rayon + .4), 0, N)
                y = clamp(j + math.sin(a) * (rayon + .4), 0, N)
                pts.append(isoo(x, y, monde.altitude(min(x, N - .01), min(y, N - .01))))
            pygame.draw.polygon(s, coul if permis else col, pts, 2)
        elif outil == 5:                                     # chevalier : épée fantôme
            x, y = isoo(i, j, h[i][j])
            pygame.draw.line(s, (236, 236, 250), (x, y - 4), (x, y - 26), 2)
            pygame.draw.line(s, (236, 192, 70), (x - 5, y - 10), (x + 5, y - 10), 2)
        elif outil == 6:                                     # déluge : vagues
            x, y = isoo(i, j, h[i][j])
            for k in range(3):
                pts = [(x - 16 + u * 4, y - 8 - k * 6 + math.sin(t * 5 + u + k) * 2) for u in range(9)]
                pygame.draw.lines(s, (150, 200, 255), False, pts, 2)
        elif outil == 2:                                     # appel : drapeau fantôme
            x, y = isoo(i, j, h[i][j])
            pygame.draw.line(s, col, (x, y), (x, y - 26), 2)
            pygame.draw.polygon(s, CAMPS[camp][1] if permis else col, [(x + 1, y - 26), (x + 14, y - 22), (x + 1, y - 18)])
        pts = []
        for (a, b) in ((i - 1, j), (i, j - 1), (i + 1, j), (i, j + 1)):
            a2, b2 = int(clamp(a, 0, N)), int(clamp(b, 0, N))
            pts.append(isoo(a2, b2, h[a2][b2]))
        if outil == 0:
            pygame.draw.polygon(s, col, pts, 1)
        x, y = isoo(i, j, h[i][j])
        r = 4 + math.sin(t * 6) * 1
        pygame.draw.circle(s, col, (int(x), int(y)), int(r), 2)
