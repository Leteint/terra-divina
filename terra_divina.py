"""Terra Divina — prototype (étape 1).

Un « god game » original : on modèle une île, des fidèles s'y installent seuls
sur les terrains plats, et leur nombre nourrit la foi qui permet d'agir sur le monde.

Commandes : clic gauche = élever le terrain, clic droit = abaisser,
flèches / ZQSD ou bord de l'écran = défiler, Espace = pause,
N = nouvelle île, F1 = aide, Échap = quitter.

Mode test sans écran : python terra_divina.py --test [image.png]
"""
import math
import os
import random
import sys

import pygame

# ----------------------------------------------------------------- réglages
N = 48                      # taille de l'île en cases
ZOOM_MIN, ZOOM_MAX = 0.7, 3.0
TW, TH, HS = 32, 16, 8      # largeur / hauteur d'une case iso, hauteur d'un niveau
MAXH = 8                    # altitude maximale
W, H = 1280, 720            # fenêtre
FPS = 60
COUT_CASE = 1.0             # foi dépensée par sommet déplacé
FOI_DEPART = 80.0
FOI_PAR_HABITANT = 0.015    # foi gagnée par habitant et par seconde
CROISSANCE = 3.0            # secondes pour gagner un habitant
VITESSE_FIDELE = 1.4        # cases par seconde
MAX_FIDELES = 120           # fidèles en route au maximum

NIVEAUX = [  # (nom, surface plate minimale, capacité)
    ("Tente", 1, 3),
    ("Hutte", 5, 6),
    ("Maison", 10, 12),
    ("Manoir", 16, 24),
    ("Château", 22, 40),
]

ORIGINE_X = N * TW // 2 + 4
ORIGINE_Y = MAXH * HS + 4
SURF_W = N * TW + 8
SURF_H = N * TH + MAXH * HS + 8


def clamp(v, a, b):
    return a if v < a else b if v > b else v


# ----------------------------------------------------------------- monde
class Habitation:
    def __init__(self, i, j, pop):
        self.i, self.j = i, j
        self.pop = pop
        self.niveau = 0
        self.t = 0.0


class Fidele:
    def __init__(self, x, y, pop=1):
        self.x, self.y = x, y
        self.pop = pop
        self.cible = None
        self.pause = 0.0
        self.phase = random.random() * 6.28


class Monde:
    def __init__(self, graine=None):
        self.rng = random.Random(graine)
        self.h = [[0] * (N + 1) for _ in range(N + 1)]
        self.habitations = {}
        self.fideles = []
        self.foi = FOI_DEPART
        self.noyes = 0
        self.modifie = True
        self.generer()
        self.semer_fideles(6)

    # -- relief
    def generer(self):
        r = self.rng
        bosses = [(r.uniform(N * .2, N * .8), r.uniform(N * .2, N * .8),
                   r.uniform(2.5, 7), r.uniform(1.5, 5.5)) for _ in range(22)]
        bosses += [(r.uniform(N * .3, N * .7), r.uniform(N * .3, N * .7),
                    r.uniform(8, 13), r.uniform(1, 2)) for _ in range(3)]
        brut = [[0.0] * (N + 1) for _ in range(N + 1)]
        for i in range(N + 1):
            for j in range(N + 1):
                v = 0.0
                for (cx, cy, rad, amp) in bosses:
                    d2 = (i - cx) ** 2 + (j - cy) ** 2
                    v += amp * math.exp(-d2 / (2 * rad * rad))
                dc = math.hypot(i - N / 2, j - N / 2) / (N * .5)
                v *= max(0.0, 1 - dc ** 2.2)
                brut[i][j] = v + r.uniform(-.25, .25)
        vmax = max(max(l) for l in brut) or 1.0
        for i in range(N + 1):
            for j in range(N + 1):
                x = max(0.0, brut[i][j]) / vmax          # 0..1
                self.h[i][j] = int(clamp(round(x ** 1.15 * (MAXH - .5) - .9), 0, MAXH - 1))
        for i in range(N + 1):  # bord = mer
            self.h[i][0] = self.h[i][N] = self.h[0][i] = self.h[N][i] = 0
        self.lisser()

    def voisins(self, i, j):
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di or dj:
                    a, b = i + di, j + dj
                    if 0 <= a <= N and 0 <= b <= N:
                        yield a, b

    def lisser(self):
        """Écart d'altitude d'au plus 1 entre sommets voisins (pentes douces)."""
        change = True
        while change:
            change = False
            for i in range(N + 1):
                for j in range(N + 1):
                    m = min(self.h[a][b] for a, b in self.voisins(i, j))
                    if self.h[i][j] > m + 1:
                        self.h[i][j] = m + 1
                        change = True

    def planifier(self, i, j, d):
        """Sommets modifiés si on élève (d=+1) ou abaisse (d=-1) le sommet (i, j)."""
        nouv = {}

        def alt(a, b):
            return nouv.get((a, b), self.h[a][b])

        t = alt(i, j) + d
        if t < 0 or t > MAXH:
            return {}
        nouv[(i, j)] = t
        pile = [(i, j)]
        while pile:
            a, b = pile.pop()
            ha = nouv[(a, b)]
            for na, nb in self.voisins(a, b):
                hn = alt(na, nb)
                if d > 0 and hn < ha - 1:
                    nouv[(na, nb)] = ha - 1
                    pile.append((na, nb))
                elif d < 0 and hn > ha + 1:
                    nouv[(na, nb)] = ha + 1
                    pile.append((na, nb))
        return nouv

    def agir(self, i, j, d):
        plan = self.planifier(i, j, d)
        if not plan:
            return "Impossible ici"
        cout = len(plan) * COUT_CASE
        if self.foi < cout:
            return f"Pas assez de foi ({cout:.0f} nécessaires)"
        self.foi -= cout
        for (a, b), v in plan.items():
            self.h[a][b] = v
        self.modifie = True
        self.verifier_habitations()
        return None

    # -- cases
    def coins(self, i, j):
        h = self.h
        return h[i][j], h[i + 1][j], h[i + 1][j + 1], h[i][j + 1]

    def eau(self, i, j):
        if not (0 <= i < N and 0 <= j < N):
            return True
        return max(self.coins(i, j)) == 0

    def plate(self, i, j):
        """Altitude si la case est plate et émergée, sinon None."""
        if not (0 <= i < N and 0 <= j < N):
            return None
        c = self.coins(i, j)
        if c[0] == c[1] == c[2] == c[3] and c[0] > 0:
            return c[0]
        return None

    def surface_plate(self, i, j):
        ha = self.plate(i, j)
        if ha is None:
            return 0
        autres = [(a, b) for (a, b) in self.habitations
                  if (a, b) != (i, j) and abs(a - i) <= 3 and abs(b - j) <= 3]
        n = 0
        for a in range(i - 2, i + 3):
            for b in range(j - 2, j + 3):
                if self.plate(a, b) == ha and not any(
                        abs(a - x) <= 1 and abs(b - y) <= 1 for (x, y) in autres):
                    n += 1
        return n

    def niveau_pour(self, i, j):
        s = self.surface_plate(i, j)
        niv = 0
        for k, (_, mini, _) in enumerate(NIVEAUX):
            if s >= mini:
                niv = k
        return niv

    def constructible(self, i, j):
        if self.plate(i, j) is None:
            return False
        for a in range(i - 2, i + 3):
            for b in range(j - 2, j + 3):
                if (a, b) in self.habitations:
                    return False
        return True

    def altitude(self, x, y):
        """Altitude interpolée en un point (coordonnées en cases)."""
        i, j = int(clamp(x, 0, N - 1e-6)), int(clamp(y, 0, N - 1e-6))
        fx, fy = x - i, y - j
        a, b, c, d = self.coins(i, j)  # (i,j) (i+1,j) (i+1,j+1) (i,j+1)
        return (a * (1 - fx) * (1 - fy) + b * fx * (1 - fy)
                + c * fx * fy + d * (1 - fx) * fy)

    # -- population
    def semer_fideles(self, n):
        essais = 0
        while n and essais < 5000:
            essais += 1
            i, j = self.rng.randrange(N), self.rng.randrange(N)
            if not self.eau(i, j):
                self.fideles.append(Fidele(i + .5, j + .5))
                n -= 1

    def liberer(self, i, j, pop):
        """Fait sortir des fidèles d'une habitation (détruite ou pleine)."""
        k = clamp(pop // 4, 1, 3)
        part = max(1, pop // k)
        for _ in range(k):
            ang = self.rng.random() * 6.28
            x = clamp(i + .5 + .6 * math.cos(ang), 0.1, N - .1)
            y = clamp(j + .5 + .6 * math.sin(ang), 0.1, N - .1)
            self.fideles.append(Fidele(x, y, part))

    def verifier_habitations(self):
        for (i, j), hab in list(self.habitations.items()):
            if self.plate(i, j) is None:
                del self.habitations[(i, j)]
                self.liberer(i, j, hab.pop)
            else:
                hab.niveau = self.niveau_pour(i, j)
                cap = NIVEAUX[hab.niveau][2]
                if hab.pop > cap:
                    self.liberer(i, j, hab.pop - cap)
                    hab.pop = cap

    def place_libre(self, i, j, r=6):
        for a in range(i - r, i + r + 1):
            for b in range(j - r, j + r + 1):
                if self.constructible(a, b):
                    return True
        return False

    def meilleure_case(self, f):
        ci, cj = int(f.x), int(f.y)
        best, best_score = None, -1e9
        for a in range(ci - 6, ci + 7):
            for b in range(cj - 6, cj + 7):
                if self.constructible(a, b):
                    dist = math.hypot(a - ci, b - cj)
                    score = self.surface_plate(a, b) - .7 * dist + self.rng.random()
                    if score > best_score:
                        best, best_score = (a, b), score
        return best

    def maj_fidele(self, f, dt):
        ci, cj = int(f.x), int(f.y)
        if self.eau(ci, cj):
            self.noyes += f.pop
            return False
        if f.pause > 0:
            f.pause -= dt
            return True
        if f.cible is None:
            if self.constructible(ci, cj):
                hab = Habitation(ci, cj, f.pop)
                hab.niveau = self.niveau_pour(ci, cj)
                self.habitations[(ci, cj)] = hab
                return False
            case = self.meilleure_case(f)
            if case is None:  # errance
                for _ in range(8):
                    a, b = ci + self.rng.randint(-2, 2), cj + self.rng.randint(-2, 2)
                    if not self.eau(a, b):
                        case = (a, b)
                        break
            if case is None:
                f.pause = .5
                return True
            f.cible = (case[0] + .5, case[1] + .5)
        tx, ty = f.cible
        dx, dy = tx - f.x, ty - f.y
        d = math.hypot(dx, dy)
        pas = VITESSE_FIDELE * dt
        if d <= pas:
            f.x, f.y = tx, ty
            f.cible = None
            f.pause = self.rng.uniform(.1, .6)
        else:
            nx, ny = f.x + dx / d * pas, f.y + dy / d * pas
            if self.eau(int(nx), int(ny)):
                f.cible = None
                f.pause = .3
            else:
                f.x, f.y = nx, ny
        return True

    def maj(self, dt):
        self.fideles = [f for f in self.fideles if self.maj_fidele(f, dt)]
        for (i, j), hab in list(self.habitations.items()):
            cap = NIVEAUX[hab.niveau][2]
            hab.t += dt
            if hab.t >= CROISSANCE:
                hab.t -= CROISSANCE
                if hab.pop < cap:
                    hab.pop += 1
            if hab.pop >= cap and len(self.fideles) < MAX_FIDELES and self.place_libre(i, j):
                partants = max(1, cap // 2)      # pleine : la moitié part fonder ailleurs
                hab.pop -= partants
                self.liberer(i, j, partants)
            self.foi += hab.pop * FOI_PAR_HABITANT * dt

    def stats(self):
        pop = sum(h.pop for h in self.habitations.values()) + sum(f.pop for f in self.fideles)
        return pop, len(self.habitations), len(self.fideles)


# ----------------------------------------------------------------- dessin
def iso(i, j, h):
    return (ORIGINE_X + (i - j) * TW / 2, ORIGINE_Y + (i + j) * TH / 2 - h * HS)


def couleur_case(c):
    mx, mn = max(c), min(c)
    moy = sum(c) / 4
    if mx == 0:
        return (38, 92, 168)
    if mn == 0:
        base = (214, 196, 134)                   # sable / rivage
    elif moy < 3.5:
        base = (98, 168, 72)
    elif moy < 5.5:
        base = (66, 132, 56)
    elif moy < 6.8:
        base = (128, 120, 104)                   # roche
    else:
        base = (236, 238, 242)                   # neige
    # ombrage : pente face à la lumière (nord-ouest) plus claire
    pente = (c[0] + c[3]) - (c[1] + c[2]) + (c[0] + c[1]) - (c[2] + c[3])
    k = clamp(1 + pente * .07, .7, 1.25)
    return tuple(int(clamp(v * k, 0, 255)) for v in base)


def dessiner_terrain(monde):
    surf = pygame.Surface((SURF_W, SURF_H))
    surf.fill((20, 60, 120))
    ordre = sorted(((i, j) for i in range(N) for j in range(N)), key=lambda t: (t[0] + t[1], t[0]))
    for i, j in ordre:
        c = monde.coins(i, j)
        pts = [iso(i, j, c[0]), iso(i + 1, j, c[1]), iso(i + 1, j + 1, c[2]), iso(i, j + 1, c[3])]
        col = couleur_case(c)
        pygame.draw.polygon(surf, col, pts)
        if max(c) > 0:
            pygame.draw.polygon(surf, tuple(int(v * .85) for v in col), pts, 1)
    return surf


def dessiner_habitation(ecran, x, y, niv):
    x, y = int(x), int(y)
    if niv == 0:      # tente
        pygame.draw.polygon(ecran, (232, 214, 170), [(x - 7, y), (x + 7, y), (x, y - 10)])
        pygame.draw.polygon(ecran, (120, 90, 60), [(x - 7, y), (x + 7, y), (x, y - 10)], 1)
    elif niv == 1:    # hutte
        pygame.draw.rect(ecran, (150, 104, 62), (x - 7, y - 8, 14, 8))
        pygame.draw.polygon(ecran, (210, 180, 90), [(x - 9, y - 8), (x + 9, y - 8), (x, y - 17)])
    elif niv == 2:    # maison
        pygame.draw.rect(ecran, (236, 230, 214), (x - 9, y - 11, 18, 11))
        pygame.draw.polygon(ecran, (178, 58, 44), [(x - 11, y - 11), (x + 11, y - 11), (x, y - 21)])
        pygame.draw.rect(ecran, (90, 60, 40), (x - 2, y - 6, 4, 6))
    elif niv == 3:    # manoir
        for dx in (-9, 7):
            pygame.draw.rect(ecran, (236, 230, 214), (x + dx - 6, y - 12, 12, 12))
            pygame.draw.polygon(ecran, (178, 58, 44), [(x + dx - 8, y - 12), (x + dx + 8, y - 12), (x + dx, y - 21)])
    else:             # château
        pygame.draw.rect(ecran, (150, 150, 158), (x - 13, y - 16, 26, 16))
        for dx in (-13, -5, 3, 11):
            pygame.draw.rect(ecran, (150, 150, 158), (x + dx, y - 20, 4, 4))
        pygame.draw.rect(ecran, (120, 120, 130), (x - 4, y - 28, 8, 12))
        pygame.draw.line(ecran, (60, 50, 40), (x, y - 28), (x, y - 38), 1)
        pygame.draw.polygon(ecran, (60, 110, 220), [(x, y - 38), (x + 9, y - 35), (x, y - 32)])
        pygame.draw.rect(ecran, (60, 50, 50), (x - 3, y - 7, 6, 7))


def dessiner_fidele(ecran, x, y, t, phase):
    x, y = int(x), int(y)
    saut = int(abs(math.sin(t * 8 + phase)) * 2)
    pygame.draw.rect(ecran, (50, 90, 200), (x - 2, y - 8 - saut, 5, 7))
    pygame.draw.circle(ecran, (240, 205, 170), (x, y - 11 - saut), 3)


# ----------------------------------------------------------------- jeu
class Jeu:
    def __init__(self, ecran):
        self.ecran = ecran
        self.monde = Monde()
        self.terrain = None
        self.sommets = []
        self.zoom = 1.0
        self.cam = [SURF_W / 2 - W / 2, SURF_H / 2 - H / 2]   # coin haut-gauche de la vue, en pixels du monde
        self.surf_monde = pygame.Surface((SURF_W, SURF_H))
        self.pause = False
        self.aide = True
        self.message, self.t_message = "", 0.0
        self.t = 0.0
        self.repete = 0.0
        self.police = pygame.font.SysFont("dejavusans,freesans,arial", 16)
        self.grande = pygame.font.SysFont("dejavusans,freesans,arial", 28, bold=True)

    def rafraichir_terrain(self):
        self.terrain = dessiner_terrain(self.monde)
        self.sommets = [((i, j), iso(i, j, self.monde.h[i][j])) for i in range(N + 1) for j in range(N + 1)]
        self.monde.modifie = False

    def sommet_sous(self, mx, my):
        sx, sy = self.cam[0] + mx / self.zoom, self.cam[1] + my / self.zoom
        best, bd = None, (18 / min(self.zoom, 1.5)) ** 2
        for (ij, (x, y)) in self.sommets:
            d = (x - sx) ** 2 + (y - sy) ** 2
            if d < bd:
                best, bd = ij, d
        return best

    def zoomer(self, facteur, mx=None, my=None):
        """Change le zoom en gardant fixe le point du monde sous (mx, my)."""
        if mx is None:
            mx, my = W / 2, H / 2
        avant = self.zoom
        self.zoom = clamp(round(self.zoom * facteur, 3), ZOOM_MIN, ZOOM_MAX)
        if self.zoom != avant:
            self.cam[0] += mx / avant - mx / self.zoom
            self.cam[1] += my / avant - my / self.zoom
            self.borner_camera()

    def borner_camera(self):
        vw, vh = W / self.zoom, H / self.zoom
        for k, (taille, vue) in enumerate(((SURF_W, vw), (SURF_H, vh))):
            lo, hi = -200 / self.zoom, taille - vue + 200 / self.zoom
            self.cam[k] = (taille - vue) / 2 if lo > hi else clamp(self.cam[k], lo, hi)

    def dire(self, txt):
        self.message, self.t_message = txt, 2.5

    def agir(self, bouton):
        s = self.sommet_sous(*pygame.mouse.get_pos())
        if s:
            err = self.monde.agir(s[0], s[1], +1 if bouton == 1 else -1)
            if err:
                self.dire(err)

    def evenements(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return False
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    return False
                if e.key == pygame.K_SPACE:
                    self.pause = not self.pause
                if e.key == pygame.K_n:
                    self.monde = Monde()
                    self.dire("Nouvelle île")
                if e.key in (pygame.K_F1, pygame.K_h):
                    self.aide = not self.aide
                if e.key in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS, pygame.K_PAGEUP):
                    self.zoomer(1.25)
                if e.key in (pygame.K_MINUS, pygame.K_KP_MINUS, pygame.K_PAGEDOWN):
                    self.zoomer(1 / 1.25)
                if e.key in (pygame.K_0, pygame.K_KP0, pygame.K_HOME):
                    self.zoomer(1 / self.zoom)
            if e.type == pygame.MOUSEWHEEL and e.y:
                mx, my = pygame.mouse.get_pos()
                self.zoomer(1.15 ** e.y, mx, my)
            if e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
                self.agir(e.button)
                self.repete = .35
        return True

    def maj(self, dt):
        self.t += dt
        k = pygame.key.get_pressed()
        v = 700 * dt / self.zoom
        mx, my = pygame.mouse.get_pos()
        focus = pygame.mouse.get_focused()
        if k[pygame.K_LEFT] or k[pygame.K_q] or (focus and mx < 6):
            self.cam[0] -= v
        if k[pygame.K_RIGHT] or k[pygame.K_d] or (focus and mx > W - 7):
            self.cam[0] += v
        if k[pygame.K_UP] or k[pygame.K_z] or (focus and my < 6):
            self.cam[1] -= v
        if k[pygame.K_DOWN] or k[pygame.K_s] or (focus and my > H - 7):
            self.cam[1] += v
        self.borner_camera()
        b = pygame.mouse.get_pressed()
        if b[0] or b[2]:
            self.repete -= dt
            if self.repete <= 0:
                self.agir(1 if b[0] else 3)
                self.repete = .12
        if not self.pause:
            self.monde.maj(dt)
        if self.t_message > 0:
            self.t_message -= dt

    def texte(self, txt, x, y, police=None, col=(255, 255, 255)):
        police = police or self.police
        ombre = police.render(txt, True, (0, 0, 0))
        self.ecran.blit(ombre, (x + 1, y + 1))
        self.ecran.blit(police.render(txt, True, col), (x, y))

    def dessiner(self):
        m = self.monde
        if m.modifie or self.terrain is None:
            self.rafraichir_terrain()
        # 1) le monde est dessiné à l'échelle 1 sur sa propre surface
        monde_s = self.surf_monde
        monde_s.blit(self.terrain, (0, 0))
        cx = cy = 0
        objets = []
        for (i, j), hab in m.habitations.items():
            objets.append((i + j + 1, 'h', hab))
        for f in m.fideles:
            objets.append((f.x + f.y, 'f', f))
        objets.sort(key=lambda o: o[0])
        for _, typ, o in objets:
            if typ == 'h':
                x, y = iso(o.i + .5, o.j + .5, m.altitude(o.i + .5, o.j + .5))
                dessiner_habitation(monde_s, x - cx, y - cy + 2, o.niveau)
            else:
                x, y = iso(o.x, o.y, m.altitude(o.x, o.y))
                dessiner_fidele(monde_s, x - cx, y - cy, self.t, o.phase)
        s = self.sommet_sous(*pygame.mouse.get_pos()) if pygame.mouse.get_focused() else None
        if s:
            x, y = iso(s[0], s[1], m.h[s[0]][s[1]])
            pygame.draw.circle(monde_s, (255, 240, 120), (int(x - cx), int(y - cy)), 5, 2)
        # 2) on découpe la partie du monde visible et on la met à l'échelle de l'écran
        z = self.zoom
        vue = pygame.Rect(round(self.cam[0]), round(self.cam[1]), round(W / z), round(H / z))
        utile = vue.clip(monde_s.get_rect())
        self.ecran.fill((20, 60, 120))
        if utile.w and utile.h:
            morceau = monde_s.subsurface(utile)
            taille = (max(1, round(utile.w * z)), max(1, round(utile.h * z)))
            pos = (round((utile.x - self.cam[0]) * z), round((utile.y - self.cam[1]) * z))
            if z == 1:
                self.ecran.blit(morceau, pos)
            else:   # scale (et non smoothscale) : 2x plus rapide, rendu net façon pixel art
                self.ecran.blit(pygame.transform.scale(morceau, taille), pos)
        # bandeau
        bandeau = pygame.Surface((W, 34), pygame.SRCALPHA)
        bandeau.fill((0, 0, 0, 140))
        self.ecran.blit(bandeau, (0, 0))
        pop, nh, nf = m.stats()
        self.texte(f"Terra Divina    Foi : {m.foi:5.0f}    Population : {pop}    "
                   f"Habitations : {nh}    Fidèles en route : {nf}    Noyés : {m.noyes}    Zoom : {self.zoom * 100:.0f} %"
                   + ("    [PAUSE]" if self.pause else ""), 12, 8)
        if self.aide:
            lignes = ["Clic gauche : élever le terrain     Clic droit : abaisser (maintenir pour répéter)",
                      "Flèches / ZQSD / bord de l'écran : défiler     Espace : pause     N : nouvelle île",
                      "Molette ou + / - : zoom (centré sur la souris)     Origine ou 0 du pavé : zoom normal",
                      "F1 : masquer l'aide     Échap : quitter",
                      "Aplanissez de grandes terrasses : les fidèles y bâtissent des habitations plus grandes."]
            fond = pygame.Surface((W, 24 * len(lignes) + 10), pygame.SRCALPHA)
            fond.fill((0, 0, 0, 120))
            self.ecran.blit(fond, (0, H - fond.get_height()))
            for k, l in enumerate(lignes):
                self.texte(l, 12, H - fond.get_height() + 6 + 24 * k)
        if self.t_message > 0:
            r = self.grande.render(self.message, True, (255, 230, 140))
            self.texte(self.message, W // 2 - r.get_width() // 2, 50, self.grande, (255, 230, 140))
        pygame.display.flip()

    def boucle(self):
        horloge = pygame.time.Clock()
        while self.evenements():
            dt = min(horloge.tick(FPS) / 1000, .05)
            self.maj(dt)
            self.dessiner()


def test_sans_ecran(image):
    """Simule quelques minutes de jeu avec des actions au hasard et enregistre une image."""
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.init()
    ecran = pygame.display.set_mode((W, H))
    jeu = Jeu(ecran)
    m = jeu.monde
    jeu.dessiner()
    pygame.image.save(ecran, image.replace(".png", "_depart.png"))
    m.foi = 400
    rng = random.Random(1)
    for k in range(60 * 180):            # 3 minutes de jeu à 60 images/s
        if k % 90 == 0:                  # aplanir autour d'un fidèle
            if m.fideles:
                f = rng.choice(m.fideles)
                i, j = int(f.x), int(f.y)
                for a in range(i - 1, i + 2):
                    for b in range(j - 1, j + 2):
                        if 0 < a < N and 0 < b < N and m.h[a][b] < m.h[i][j]:
                            m.agir(a, b, +1)
        m.maj(1 / 60)
    jeu.aide = True
    jeu.dessiner()
    pygame.image.save(ecran, image)
    for z, suffixe in ((2.2, "_zoom"), (0.7, "_dezoom")):     # zoom autour du centre
        jeu.zoomer(z / jeu.zoom)
        jeu.dessiner()
        pygame.image.save(ecran, image.replace(".png", suffixe + ".png"))
    pop, nh, nf = m.stats()
    niveaux = [0] * len(NIVEAUX)
    for h in m.habitations.values():
        niveaux[h.niveau] += 1
    print(f"population={pop} habitations={nh} fideles={nf} noyes={m.noyes} foi={m.foi:.0f}")
    print("habitations par niveau :", dict(zip([n for n, _, _ in NIVEAUX], niveaux)))


def main():
    if "--test" in sys.argv:
        image = sys.argv[-1] if sys.argv[-1].endswith(".png") else "test.png"
        test_sans_ecran(image)
        return
    pygame.init()
    pygame.display.set_caption("Terra Divina — prototype")
    ecran = pygame.display.set_mode((W, H))
    Jeu(ecran).boucle()
    pygame.quit()


if __name__ == "__main__":
    main()
