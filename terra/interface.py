"""Éléments d'interface : panneaux, icônes, boutons, champ de saisie."""
import math

import pygame

from .regles import CAMPS, POUVOIRS, clamp
from .rendu import police, teinte, melange
from .langues import tr

OR = (232, 196, 108)
OR_SOMBRE = (150, 116, 52)
ENCRE = (16, 20, 34)
TEXTE = (240, 236, 224)
GRIS = (150, 150, 160)


_cache_panneaux = {}
_cache_textes = {}


def panneau(ecran, rect, alpha=200, bord=OR_SOMBRE, rayon=10, fond=ENCRE):
    cle = (rect.size, alpha, bord, rayon, fond)
    s = _cache_panneaux.get(cle)
    if s is None:
        if len(_cache_panneaux) > 200:
            _cache_panneaux.clear()
        s = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(s, (*fond, alpha), s.get_rect(), border_radius=rayon)
        haut = pygame.Rect(0, 0, rect.w, rect.h // 2)
        pygame.draw.rect(s, (255, 255, 255, 14), haut, border_top_left_radius=rayon, border_top_right_radius=rayon)
        if bord:
            pygame.draw.rect(s, (*bord, 230), s.get_rect(), 1, border_radius=rayon)
        _cache_panneaux[cle] = s
    ecran.blit(s, rect.topleft)


def texte(ecran, txt, pos, taille=16, col=TEXTE, gras=False, serif=False, centre=False, ombre=True, droite=False):
    txt = tr(txt)                                   # texte français -> langue choisie
    cle = (txt, taille, col, gras, serif, ombre)
    img = _cache_textes.get(cle)
    if img is None:
        if len(_cache_textes) > 500:
            _cache_textes.clear()
        p = police(taille, gras, serif)
        face = p.render(txt, True, col)
        img = pygame.Surface((face.get_width() + 1, face.get_height() + 1), pygame.SRCALPHA)
        if ombre:
            img.blit(p.render(txt, True, (0, 0, 0)), (1, 1))
        img.blit(face, (0, 0))
        _cache_textes[cle] = img
    x, y = pos
    if centre:
        x -= img.get_width() // 2
    elif droite:
        x -= img.get_width()
    ecran.blit(img, (x, y))
    return img.get_rect(topleft=(x, y))


def texte_largeur(txt, taille=16, gras=False):
    return police(taille, gras).size(tr(txt))[0]


def titre_dore(txt, taille):
    """Texte en dégradé doré avec contour sombre (titres)."""
    txt = tr(txt)
    p = police(taille, serif=True)
    masque = p.render(txt, True, (255, 255, 255))
    w, h = masque.get_size()
    degrade = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        t = y / max(1, h - 1)
        col = melange((255, 238, 170), (196, 128, 40), t) if t < .6 else melange((196, 128, 40), (240, 190, 90), (t - .6) / .4)
        pygame.draw.line(degrade, col, (0, y), (w, y))
    degrade.blit(masque, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    out = pygame.Surface((w + 6, h + 6), pygame.SRCALPHA)
    contour = p.render(txt, True, (40, 24, 10))
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)):
        out.blit(contour, (3 + dx, 3 + dy))
    out.blit(p.render(txt, True, (0, 0, 0)), (6, 6))
    out.blit(contour, (3, 3))
    out.blit(degrade, (3, 3))
    return out


# ---------------------------------------------------------------- icônes (dessinées à la main)
def icone_flamme(s, x, y, k=1.0, t=0.0):
    f = 1 + math.sin(t * 9) * .06
    pts = [(x, y - 11 * k * f), (x + 6 * k, y - 2 * k), (x + 4 * k, y + 5 * k), (x - 4 * k, y + 5 * k), (x - 6 * k, y - 2 * k)]
    pygame.draw.polygon(s, (240, 120, 40), pts)
    pts2 = [(x, y - 5 * k * f), (x + 3 * k, y + 1 * k), (x + 2 * k, y + 5 * k), (x - 2 * k, y + 5 * k), (x - 3 * k, y + 1 * k)]
    pygame.draw.polygon(s, (255, 220, 110), pts2)


def icone_peuple(s, x, y, col):
    for dx, f in ((-5, .8), (5, .8), (0, 1.0)):
        pygame.draw.circle(s, teinte((240, 206, 170), f), (x + dx, y - 6), 3)
        pygame.draw.rect(s, teinte(col, f), (x + dx - 3, y - 3, 6, 8), border_radius=2)


def icone_maison(s, x, y, col):
    pygame.draw.rect(s, (230, 220, 200), (x - 6, y - 3, 12, 9))
    pygame.draw.polygon(s, col, [(x - 8, y - 3), (x + 8, y - 3), (x, y - 10)])
    pygame.draw.rect(s, (90, 60, 40), (x - 2, y + 1, 4, 5))


def icone_pouvoir(s, k, centre, actif=True):
    x, y = centre
    g = (lambda c: c) if actif else (lambda c: teinte((sum(c) // 3,) * 3, .7))
    if k == 0:                                  # modeler : montagne + flèches
        pygame.draw.polygon(s, g((96, 150, 70)), [(x - 16, y + 10), (x - 3, y - 8), (x + 4, y + 1), (x + 9, y - 4), (x + 18, y + 10)])
        pygame.draw.polygon(s, g((240, 240, 246)), [(x - 6, y - 4), (x - 3, y - 8), (x, y - 4)])
        pygame.draw.polygon(s, g((255, 230, 120)), [(x + 12, y - 16), (x + 17, y - 10), (x + 7, y - 10)])
        pygame.draw.polygon(s, g((255, 230, 120)), [(x - 12, y + 16), (x - 17, y + 12), (x - 7, y + 12)])
    elif k == 1:                                # séisme : sol fendu
        pygame.draw.rect(s, g((150, 116, 80)), (x - 17, y - 2, 34, 13), border_radius=3)
        pygame.draw.lines(s, g((40, 26, 20)), False, [(x - 3, y - 2), (x + 3, y + 3), (x - 2, y + 6), (x + 2, y + 11)], 2)
        for dx in (-13, 13):
            pygame.draw.lines(s, g((255, 214, 120)), False, [(x + dx, y - 14), (x + dx * .6, y - 8), (x + dx, y - 6)], 2)
    elif k == 3:                                # marécage : vase, flaques et roseaux
        pygame.draw.ellipse(s, g((70, 86, 48)), (x - 18, y - 2, 36, 16))
        pygame.draw.ellipse(s, g((70, 110, 104)), (x - 10, y + 2, 14, 6))
        pygame.draw.ellipse(s, g((70, 110, 104)), (x + 4, y + 6, 9, 4))
        for dx, hh in ((-12, 16), (-7, 20), (9, 18), (14, 13)):
            pygame.draw.line(s, g((120, 140, 60)), (x + dx, y + 4), (x + dx - 1, y + 4 - hh), 2)
            pygame.draw.rect(s, g((110, 74, 44)), (x + dx - 2, y + 2 - hh, 3, 5))
    elif k == 4:                                # montagne : pic enneigé qui surgit
        pygame.draw.polygon(s, g((128, 118, 108)), [(x - 18, y + 12), (x - 2, y - 14), (x + 6, y - 2), (x + 10, y - 8), (x + 19, y + 12)])
        pygame.draw.polygon(s, g((96, 88, 82)), [(x - 2, y - 14), (x + 6, y - 2), (x + 2, y + 12), (x - 6, y + 12)])
        pygame.draw.polygon(s, g((244, 244, 250)), [(x - 7, y - 6), (x - 2, y - 14), (x + 3, y - 7)])
        pygame.draw.line(s, g((255, 230, 120)), (x - 16, y + 15), (x + 16, y + 15), 2)
    elif k == 5:                                # chevalier : heaume et épée
        pygame.draw.line(s, g((230, 232, 240)), (x + 10, y + 14), (x + 10, y - 16), 3)
        pygame.draw.line(s, g((236, 192, 70)), (x + 5, y + 8), (x + 15, y + 8), 3)
        pygame.draw.rect(s, g((180, 184, 196)), (x - 16, y - 12, 20, 22), border_radius=6)
        pygame.draw.line(s, g((40, 40, 50)), (x - 12, y - 3), (x, y - 3), 2)
        pygame.draw.line(s, g((236, 192, 70)), (x - 6, y - 12), (x - 6, y - 18), 3)
    elif k == 6:                                # déluge : nuée et vagues
        pygame.draw.circle(s, g((150, 160, 180)), (x - 6, y - 10), 8)
        pygame.draw.circle(s, g((170, 180, 200)), (x + 5, y - 11), 9)
        for dx in (-10, -2, 6, 14):
            pygame.draw.line(s, g((150, 200, 255)), (x + dx - 4, y - 2), (x + dx - 7, y + 4), 2)
        for k2 in range(2):
            pts = [(x - 18 + u * 4.5, y + 9 + k2 * 6 + math.sin(u * 1.4 + k2) * 2) for u in range(9)]
            pygame.draw.lines(s, g((90, 160, 230)), False, pts, 2)
    elif k == 7:                                # armageddon : épées croisées sur un ciel de feu
        pygame.draw.circle(s, g((150, 40, 30)), (x, y), 17)
        pygame.draw.circle(s, g((230, 110, 40)), (x, y), 17, 2)
        for sens in (-1, 1):
            pygame.draw.line(s, g((236, 236, 246)), (x - 12 * sens, y + 12), (x + 11 * sens, y - 12), 3)
            pygame.draw.line(s, g((236, 192, 70)), (x - 9 * sens - 4, y + 5), (x - 9 * sens + 4, y + 11), 3)
    else:                                       # appel : drapeau
        pygame.draw.line(s, g((120, 90, 60)), (x - 8, y + 14), (x - 8, y - 15), 3)
        pygame.draw.polygon(s, g((236, 196, 92)), [(x - 7, y - 15), (x + 14, y - 10), (x + 10, y - 4), (x - 7, y - 1)])
        pygame.draw.circle(s, g((255, 230, 140)), (x - 8, y - 16), 2)


# ---------------------------------------------------------------- widgets
class Bouton:
    def __init__(self, rect, libelle, action, taille=20, actif=True, sous_titre=None):
        self.rect = pygame.Rect(rect)
        self.libelle = libelle
        self.action = action
        self.taille = taille
        self.actif = actif
        self.sous_titre = sous_titre
        self.survol = 0.0

    def maj(self, dt, souris):
        cible = 1.0 if (self.actif and self.rect.collidepoint(souris)) else 0.0
        self.survol += (cible - self.survol) * min(1, dt * 12)

    def dessiner(self, ecran):
        r = self.rect.inflate(int(self.survol * 10), int(self.survol * 4))
        fond = melange(ENCRE, (60, 48, 30), self.survol)
        panneau(ecran, r, 235, melange(OR_SOMBRE, OR, self.survol), 12, fond)
        col = melange(TEXTE, (255, 236, 170), self.survol) if self.actif else GRIS
        dy = -9 if self.sous_titre else 0
        texte(ecran, self.libelle, (r.centerx, r.centery - self.taille * .62 + dy), self.taille, col, gras=True, centre=True)
        if self.sous_titre:
            texte(ecran, self.sous_titre, (r.centerx, r.centery + 6), 13, GRIS, centre=True)

    def clic(self, pos):
        return self.actif and self.rect.collidepoint(pos)


class Saisie:
    def __init__(self, rect, valeur="", autorises="0123456789.abcdefghijklmnopqrstuvwxyz-ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        self.rect = pygame.Rect(rect)
        self.valeur = valeur
        self.autorises = autorises
        self.t = 0.0

    def evenement(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_BACKSPACE:
                self.valeur = self.valeur[:-1]
                return True
        if e.type == pygame.TEXTINPUT:
            for ch in e.text:
                if ch in self.autorises and len(self.valeur) < 40:
                    self.valeur += ch
            return True
        return False

    def dessiner(self, ecran, dt):
        self.t += dt
        panneau(ecran, self.rect, 230, OR, 8, (8, 10, 18))
        r = texte(ecran, self.valeur, (self.rect.x + 12, self.rect.y + 9), 20, TEXTE)
        if int(self.t * 2) % 2 == 0:
            pygame.draw.line(ecran, OR, (r.right + 3, self.rect.y + 10), (r.right + 3, self.rect.bottom - 10), 2)
