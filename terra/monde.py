"""Simulation du monde (indépendante de l'affichage, utilisée aussi par l'hôte réseau)."""
import math
import random

from .regles import (N, MAXH, COUT_CASE, FOI_DEPART, FOI_PAR_HABITANT, CROISSANCE,
                     VITESSE_FIDELE, MAX_FIDELES, NIVEAUX, POUVOIRS, SEISME, APPEL,
                     RAYON_SEISME, DUREE_APPEL, INFLUENCE_HAB, INFLUENCE_FIDELE,
                     DEPARTS, CAMPS, clamp)

NV = N + 1          # nombre de sommets par côté


class Habitation:
    __slots__ = ("i", "j", "pop", "niveau", "t", "camp")

    def __init__(self, i, j, pop, camp):
        self.i, self.j = i, j
        self.pop = pop
        self.niveau = 0
        self.t = 0.0
        self.camp = camp


class Fidele:
    __slots__ = ("id", "x", "y", "pop", "camp", "cible", "pause", "phase", "mode", "assaut", "duel", "t_coup")

    def __init__(self, ident, x, y, pop, camp, mode="libre"):
        self.id = ident
        self.x, self.y = x, y
        self.pop = pop
        self.camp = camp
        self.cible = None
        self.pause = 0.0
        self.phase = (ident * 2.399) % 6.283
        self.mode = mode          # "libre", "appel" (rejoint le drapeau) ou "assaut"
        self.assaut = None        # habitation visée (i, j)
        self.duel = None          # id de l'adversaire pendant un combat
        self.t_coup = 0.0


class Monde:
    def __init__(self, graine=None, camps=2, generer=True, influence=True):
        self.rng = random.Random(graine)
        self.ncamps = camps
        self.limite_influence = influence
        self.h = [[0] * NV for _ in range(NV)]
        self.habitations = {}
        self.fideles = []
        self.foi = [FOI_DEPART, FOI_DEPART]
        self.noyes = [0, 0]
        self.gagnant = None
        self.ralliement = [None, None]          # [x, y, temps restant]
        self.version = 0                        # change à chaque modification du relief
        self.sales = set()                      # sommets modifiés depuis le dernier dessin
        self.effets = []                        # (type, x, y, camp) pour l'affichage
        self.evenements = []                    # (camp destinataire ou -1, texte)
        self.influence = [bytearray(NV * NV), bytearray(NV * NV)]
        self.t_influence = 0.0
        self.temps = 0.0
        self._id = 1
        if generer:
            self.generer()
            for c in range(camps):
                self.semer_fideles(c, 6)
            self.calculer_influence()

    def nouvel_id(self):
        self._id += 1
        return self._id

    # ------------------------------------------------------------ relief
    def generer(self):
        r = self.rng
        bosses = [(r.uniform(N * .15, N * .85), r.uniform(N * .15, N * .85),
                   r.uniform(2.5, 7), r.uniform(1.5, 5.5)) for _ in range(28 if self.ncamps < 2 else 46)]
        bosses += [(r.uniform(N * .3, N * .7), r.uniform(N * .3, N * .7),
                    r.uniform(9, 15), r.uniform(1, 2)) for _ in range(4)]
        for c in range(self.ncamps):            # une terre accueillante à chaque point de départ
            fx, fy = DEPARTS[c]
            bosses.append((fx * N, fy * N, 6.5, 3.2 if self.ncamps < 2 else 2.0))
        brut = [[0.0] * NV for _ in range(NV)]
        for i in range(NV):
            for j in range(NV):
                v = 0.0
                for (cx, cy, rad, amp) in bosses:
                    d2 = (i - cx) ** 2 + (j - cy) ** 2
                    v += amp * math.exp(-d2 / (2 * rad * rad))
                if self.ncamps > 1:             # duel : deux îles séparées par un bras de mer
                    dc = min(self.distance_ile(i, j, c) for c in range(2))
                else:
                    dc = max(abs(i - N / 2), abs(j - N / 2)) / (N * .5) * .55 + \
                        math.hypot(i - N / 2, j - N / 2) / (N * .5) * .45
                v *= max(0.0, 1 - dc ** 2.4)
                brut[i][j] = v + r.uniform(-.25, .25)
        if self.ncamps > 1:                     # duel : île symétrique (demi-tour), équitable pour les deux camps
            brut = [[(brut[i][j] + brut[N - i][N - j]) / 2 for j in range(NV)] for i in range(NV)]
        vmax = max(max(l) for l in brut) or 1.0
        for i in range(NV):
            for j in range(NV):
                x = max(0.0, brut[i][j]) / vmax
                self.h[i][j] = int(clamp(round(x ** 1.1 * (MAXH - .5) - .9), 0, MAXH - 1))
        for i in range(NV):  # bord = mer
            self.h[i][0] = self.h[i][N] = self.h[0][i] = self.h[N][i] = 0
        self.lisser()
        self.version += 1
        self.sales = None                       # None = tout redessiner

    @staticmethod
    def distance_ile(i, j, camp):
        """0 au centre de l'île du camp, 1 sur son rivage (ellipse allongée en travers de la diagonale)."""
        cx, cy = DEPARTS[camp][0] * N, DEPARTS[camp][1] * N
        u = ((i - cx) + (j - cy)) / 1.4142          # vers l'autre île
        v = ((i - cx) - (j - cy)) / 1.4142          # en travers
        return math.hypot(u / (N * .265), v / (N * .36))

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
            for i in range(NV):
                for j in range(NV):
                    m = min(self.h[a][b] for a, b in self.voisins(i, j))
                    if self.h[i][j] > m + 1:
                        self.h[i][j] = m + 1
                        change = True

    def planifier(self, i, j, d):
        """Sommets modifiés si on élève (d=+1) ou abaisse (d=-1) le sommet (i, j)."""
        if not (0 < i < N and 0 < j < N):
            return {}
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
                    if na in (0, N) or nb in (0, N):
                        return {}               # le bord de l'île reste à la mer
                    nouv[(na, nb)] = ha - 1
                    pile.append((na, nb))
                elif d < 0 and hn > ha + 1:
                    nouv[(na, nb)] = ha + 1
                    pile.append((na, nb))
        return nouv

    def appliquer(self, plan):
        for (a, b), v in plan.items():
            self.h[a][b] = v
            if self.sales is not None:
                self.sales.add((a, b))
        self.version += 1

    # ------------------------------------------------------------ pouvoirs
    def peut_agir(self, camp, i, j):
        if not self.limite_influence:
            return True
        return 0 <= i <= N and 0 <= j <= N and self.influence[camp][i * NV + j] > 0

    def agir(self, camp, i, j, d):
        """Modeler la terre. Renvoie un message d'erreur ou None."""
        if self.gagnant is not None:
            return "La partie est finie"
        if not self.peut_agir(camp, i, j):
            return "Hors de votre territoire"
        plan = self.planifier(i, j, d)
        if not plan:
            return "Impossible ici"
        cout = len(plan) * COUT_CASE
        if self.foi[camp] < cout:
            return f"Pas assez de foi ({cout:.0f} nécessaires)"
        self.foi[camp] -= cout
        self.appliquer(plan)
        self.verifier_habitations()
        return None

    def aplanir(self, camp, i, j):
        """Rapproche d'un cran les 8 sommets voisins de l'altitude du sommet visé (prix normal par sommet)."""
        if self.gagnant is not None:
            return "La partie est finie"
        if not (0 < i < N and 0 < j < N):
            return "Impossible ici"
        if not self.peut_agir(camp, i, j):
            return "Hors de votre territoire"
        cible = self.h[i][j]
        fait, erreur = 0, None
        for a in range(i - 1, i + 2):
            for b in range(j - 1, j + 2):
                if (a, b) == (i, j) or not (0 < a < N and 0 < b < N) or self.h[a][b] == cible:
                    continue
                if not self.peut_agir(camp, a, b):
                    continue
                err = self.agir(camp, a, b, 1 if self.h[a][b] < cible else -1)
                if err:
                    erreur = erreur or err
                else:
                    fait += 1
        if fait:
            return None
        return erreur or "Déjà plat ici"

    def seisme(self, camp, i, j):
        cout = POUVOIRS[SEISME][1]
        if self.gagnant is not None:
            return "La partie est finie"
        if self.foi[camp] < cout:
            return f"Pas assez de foi ({cout} nécessaires)"
        if not (0 < i < N and 0 < j < N):
            return "Impossible ici"
        self.foi[camp] -= cout
        r = RAYON_SEISME
        for _ in range(2):
            pts = [(a, b) for a in range(i - r, i + r + 1) for b in range(j - r, j + r + 1)
                   if 0 < a < N and 0 < b < N and math.hypot(a - i, b - j) <= r + .3]
            self.rng.shuffle(pts)
            for (a, b) in pts:
                if self.rng.random() < .6:
                    d = self.rng.choice((-1, 1)) if self.h[a][b] > 0 else 1
                    plan = self.planifier(a, b, d)
                    if plan and len(plan) < 12:
                        self.appliquer(plan)
        self.effets.append(("seisme", i, j, camp))
        self.evenements.append((camp, "Séisme !"))
        self.evenements.append((1 - camp, "Un séisme frappe la terre !"))
        self.verifier_habitations()
        return None

    def appel(self, camp, i, j):
        cout = POUVOIRS[APPEL][1]
        if self.gagnant is not None:
            return "La partie est finie"
        i, j = int(clamp(i, 0, N - 1)), int(clamp(j, 0, N - 1))
        if self.eau(i, j):
            return "Plantez le drapeau sur la terre ferme"
        if self.foi[camp] < cout:
            return f"Pas assez de foi ({cout} nécessaires)"
        self.foi[camp] -= cout
        self.ralliement[camp] = [i + .5, j + .5, DUREE_APPEL]
        for f in self.fideles:
            if f.camp == camp:
                f.mode, f.cible, f.assaut = "appel", None, None
        for hab in list(self.habitations.values()):
            if hab.camp == camp and hab.pop >= 4:
                partants = hab.pop // 2
                hab.pop -= partants
                self.fideles.append(Fidele(self.nouvel_id(), hab.i + .5, hab.j + .9, partants, camp, "appel"))
        self.evenements.append((camp, "Aux armes ! Vos fidèles rejoignent le drapeau"))
        return None

    # ------------------------------------------------------------ cases
    def coins(self, i, j):
        h = self.h
        return h[i][j], h[i + 1][j], h[i + 1][j + 1], h[i][j + 1]

    def eau(self, i, j):
        if not (0 <= i < N and 0 <= j < N):
            return True
        h = self.h
        return h[i][j] == 0 and h[i + 1][j] == 0 and h[i + 1][j + 1] == 0 and h[i][j + 1] == 0

    def plate(self, i, j):
        """Altitude si la case est plate et émergée, sinon None."""
        if not (0 <= i < N and 0 <= j < N):
            return None
        h = self.h
        a = h[i][j]
        if a > 0 and a == h[i + 1][j] == h[i + 1][j + 1] == h[i][j + 1]:
            return a
        return None

    def surface_plate(self, i, j):
        ha = self.plate(i, j)
        if ha is None:
            return 0
        autres = [(a, b) for a in range(i - 3, i + 4) for b in range(j - 3, j + 4)
                  if (a, b) != (i, j) and (a, b) in self.habitations]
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
        hb = self.habitations
        for a in range(i - 2, i + 3):
            for b in range(j - 2, j + 3):
                if (a, b) in hb:
                    return False
        return True

    def altitude(self, x, y):
        """Altitude interpolée en un point (coordonnées en cases)."""
        i, j = int(clamp(x, 0, N - 1e-6)), int(clamp(y, 0, N - 1e-6))
        fx, fy = x - i, y - j
        a, b, c, d = self.coins(i, j)
        return (a * (1 - fx) * (1 - fy) + b * fx * (1 - fy)
                + c * fx * fy + d * (1 - fx) * fy)

    def relies(self):
        """True si un chemin à pied (sans eau) relie une habitation bleue à une habitation rouge."""
        hb = self.habitations
        depart = [(h.i, h.j) for h in hb.values() if h.camp == 0]
        but = {(h.i, h.j) for h in hb.values() if h.camp == 1}
        if not depart or not but:
            return False
        vus = set(depart)
        pile = list(depart)
        while pile:
            i, j = pile.pop()
            if (i, j) in but:
                return True
            for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1), (i + 1, j + 1), (i - 1, j - 1),
                         (i + 1, j - 1), (i - 1, j + 1)):
                if (a, b) not in vus and 0 <= a < N and 0 <= b < N and not self.eau(a, b):
                    vus.add((a, b))
                    pile.append((a, b))
        return False

    # ------------------------------------------------------------ territoire
    def calculer_influence(self):
        for c in range(2):
            g = self.influence[c]
            g[:] = bytes(NV * NV)
        tampons = [(h.camp, h.i, h.j, INFLUENCE_HAB + h.niveau) for h in self.habitations.values()]
        tampons += [(f.camp, int(f.x), int(f.y), INFLUENCE_FIDELE) for f in self.fideles]
        for camp, ci, cj, r in tampons:
            g = self.influence[camp]
            a0, a1 = max(0, ci - r), min(N, ci + r + 1)
            b0, b1 = max(0, cj - r), min(N, cj + r + 1)
            ligne = b"\x01" * (b1 - b0 + 1)
            for a in range(a0, a1 + 1):
                g[a * NV + b0: a * NV + b1 + 1] = ligne

    # ------------------------------------------------------------ population
    def semer_fideles(self, camp, n):
        fx, fy = DEPARTS[camp] if self.ncamps > 1 else (.5, .5)
        essais = 0
        while n and essais < 8000:
            essais += 1
            rayon = 5 if essais < 4000 else N
            i = int(clamp(fx * N + self.rng.randint(-rayon, rayon), 1, N - 2))
            j = int(clamp(fy * N + self.rng.randint(-rayon, rayon), 1, N - 2))
            if not self.eau(i, j):
                self.fideles.append(Fidele(self.nouvel_id(), i + .5, j + .5, 1, camp))
                n -= 1

    def liberer(self, i, j, pop, camp):
        """Fait sortir des fidèles d'une habitation (détruite ou pleine)."""
        k = clamp(pop // 4, 1, 3)
        part = max(1, pop // k)
        for _ in range(k):
            ang = self.rng.random() * 6.283
            x = clamp(i + .5 + .6 * math.cos(ang), 0.1, N - .1)
            y = clamp(j + .5 + .6 * math.sin(ang), 0.1, N - .1)
            self.fideles.append(Fidele(self.nouvel_id(), x, y, part, camp))

    def verifier_habitations(self):
        for (i, j), hab in list(self.habitations.items()):
            if self.plate(i, j) is None:
                del self.habitations[(i, j)]
                self.liberer(i, j, hab.pop, hab.camp)
                self.effets.append(("ruine", i + .5, j + .5, hab.camp))
            else:
                hab.niveau = self.niveau_pour(i, j)
                cap = NIVEAUX[hab.niveau][2]
                if hab.pop > cap:
                    self.liberer(i, j, hab.pop - cap, hab.camp)
                    hab.pop = cap

    def place_libre(self, i, j, r=6):
        for a in range(i - r, i + r + 1):
            for b in range(j - r, j + r + 1):
                if self.constructible(a, b):
                    return True
        return False

    def ennemi_proche(self, camp, x, y, r):
        """Habitation ennemie la plus proche dans un rayon r (en cases)."""
        if self.ncamps < 2:
            return None
        best, bd = None, r + .01
        ci, cj = int(x), int(y)
        hb = self.habitations
        for a in range(ci - r, ci + r + 1):
            for b in range(cj - r, cj + r + 1):
                hab = hb.get((a, b))
                if hab is not None and hab.camp != camp:
                    d = math.hypot(a + .5 - x, b + .5 - y)
                    if d < bd:
                        best, bd = hab, d
        return best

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

    def avancer(self, f, dt):
        """Fait marcher un fidèle vers sa cible en contournant l'eau. Renvoie True s'il est arrivé."""
        tx, ty = f.cible
        dx, dy = tx - f.x, ty - f.y
        d = math.hypot(dx, dy)
        pas = VITESSE_FIDELE * dt
        if d <= pas:
            f.x, f.y = tx, ty
            return True
        ang = math.atan2(dy, dx)
        for dev in (0, .5, -.5, 1.0, -1.0, 1.5, -1.5):
            nx, ny = f.x + math.cos(ang + dev) * pas, f.y + math.sin(ang + dev) * pas
            if not self.eau(int(nx), int(ny)):
                f.x, f.y = nx, ny
                return False
        f.cible = None                          # bloqué par l'eau
        f.pause = .3
        return False

    def assaillir(self, f, hab):
        """Un fidèle entre dans une habitation ennemie."""
        if f.pop > hab.pop:
            ancien = hab.camp
            hab.camp = f.camp
            hab.pop = max(1, f.pop - hab.pop)
            hab.t = 0.0
            self.effets.append(("prise", hab.i + .5, hab.j + .5, f.camp))
            if hab.niveau >= 2:                 # on n'annonce que les prises importantes
                nom = NIVEAUX[hab.niveau][0].lower()
                fem = nom == "maison"
                self.evenements.append((f.camp, f"Vous avez pris {'une' if fem else 'un'} {nom} ennemi{'e' if fem else ''} !"))
                self.evenements.append((ancien, f"Vous avez perdu {'une' if fem else 'un'} {nom} !"))
            cap = NIVEAUX[hab.niveau][2]
            if hab.pop > cap:
                self.liberer(hab.i, hab.j, hab.pop - cap, hab.camp)
                hab.pop = cap
        else:
            hab.pop = max(1, hab.pop - f.pop)
            self.effets.append(("combat", hab.i + .5, hab.j + .5, f.camp))

    def maj_fidele(self, f, dt):
        ci, cj = int(f.x), int(f.y)
        if self.eau(ci, cj):
            self.noyes[f.camp] += f.pop
            self.effets.append(("noyade", f.x, f.y, f.camp))
            return False
        if f.duel is not None:                  # en plein combat : on ne bouge pas
            return True
        if f.pause > 0:
            f.pause -= dt
            return True
        # comportement selon le mode
        if f.mode == "appel":
            r = self.ralliement[f.camp]
            if r is None:
                f.mode, f.cible = "libre", None
            else:
                f.cible = (r[0], r[1])
        elif f.mode == "assaut":
            hab = self.habitations.get(f.assaut)
            if hab is None or hab.camp == f.camp:
                f.mode, f.cible, f.assaut = "libre", None, None
            else:
                f.cible = (hab.i + .5, hab.j + .5)
        if f.cible is None:
            cible = self.ennemi_proche(f.camp, f.x, f.y, 4)
            if cible is not None and (f.pop >= cible.pop or f.pop >= 6 or not self.place_libre(ci, cj, 3)):
                f.mode, f.assaut = "assaut", (cible.i, cible.j)
                f.cible = (cible.i + .5, cible.j + .5)
        if f.cible is None:
            if self.constructible(ci, cj):
                hab = Habitation(ci, cj, f.pop, f.camp)
                hab.niveau = self.niveau_pour(ci, cj)
                self.habitations[(ci, cj)] = hab
                self.effets.append(("construction", ci + .5, cj + .5, f.camp))
                self.verifier_habitations()
                return False
            case = self.meilleure_case(f)
            if case is None and self.ncamps > 1:   # plus de place pour bâtir : on part conquérir plus loin
                cible = self.ennemi_proche(f.camp, f.x, f.y, 14)
                if cible is not None:
                    f.mode, f.assaut = "assaut", (cible.i, cible.j)
                    f.cible = (cible.i + .5, cible.j + .5)
                    return True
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
        arrive = self.avancer(f, dt)
        if f.mode == "assaut":
            hab = self.habitations.get(f.assaut)
            if hab is not None and hab.camp != f.camp and math.hypot(hab.i + .5 - f.x, hab.j + .5 - f.y) < .55:
                self.assaillir(f, hab)
                return False
        elif f.mode == "appel":
            if arrive:
                f.pause = .4
                proche = self.ennemi_proche(f.camp, f.x, f.y, 2)
                if proche is not None:      # drapeau planté sur l'ennemi : à l'assaut !
                    f.mode, f.assaut = "assaut", (proche.i, proche.j)
                    f.cible = None
        elif arrive:
            f.cible = None
            f.pause = self.rng.uniform(.1, .6)
        return True

    def melees(self, dt):
        """Combats entre fidèles ennemis (duels qui durent quelques secondes, coup après coup)
        et regroupement des fidèles réunis au drapeau."""
        par_id = {f.id: f for f in self.fideles}
        # 1. les duels en cours
        for f in self.fideles:
            if f.duel is None or f.pop <= 0:
                continue
            g = par_id.get(f.duel)
            if g is None or g.pop <= 0 or g.duel != f.id:
                f.duel = None
                continue
            if f.id > g.id:                     # chaque duel n'est traité qu'une fois
                continue
            f.t_coup -= dt
            if f.t_coup > 0:
                continue
            f.t_coup = self.rng.uniform(.28, .42)
            degats = max(1, (f.pop + g.pop) // 12)
            # le plus fort a plus de chances de toucher, sans que ce soit joué d'avance
            touche = g if self.rng.random() < f.pop / (f.pop + g.pop) else f
            touche.pop = max(0, touche.pop - degats)
            self.effets.append(("coup", (f.x + g.x) / 2, (f.y + g.y) / 2, -1))
            if touche.pop <= 0:
                gagnant = g if touche is f else f
                gagnant.duel = None
                gagnant.pause = .4
                gagnant.cible = None
                self.effets.append(("combat", touche.x, touche.y, -1))
        # 2. nouvelles rencontres et regroupements
        grille = {}
        for f in self.fideles:
            if f.pop > 0:
                grille.setdefault((int(f.x), int(f.y)), []).append(f)
        for f in self.fideles:
            if f.pop <= 0:
                continue
            ci, cj = int(f.x), int(f.y)
            for a in (ci - 1, ci, ci + 1):
                for b in (cj - 1, cj, cj + 1):
                    for g in grille.get((a, b), ()):
                        if g is f or g.pop <= 0 or f.pop <= 0:
                            continue
                        d = abs(g.x - f.x) + abs(g.y - f.y)
                        if g.camp != f.camp and d < .7 and f.duel is None and g.duel is None:
                            f.duel, g.duel = g.id, f.id
                            f.t_coup = g.t_coup = .35
                            f.cible = g.cible = None
                        elif (g.camp == f.camp and d < .35 and f.mode == g.mode == "appel"
                              and f.duel is None and g.duel is None and f.pause > 0 and g.pause > 0):
                            f.pop += g.pop
                            g.pop = 0
        if any(f.pop <= 0 for f in self.fideles):
            self.fideles = [f for f in self.fideles if f.pop > 0]

    def maj(self, dt):
        self.temps += dt
        self.rng.shuffle(self.fideles)          # aucun camp n'agit toujours en premier (équité)
        self.fideles = [f for f in self.fideles if self.maj_fidele(f, dt)]
        if self.ncamps > 1:
            self.melees(dt)
        nb = [0, 0]
        for f in self.fideles:
            nb[f.camp] += 1
        for (i, j), hab in list(self.habitations.items()):
            cap = NIVEAUX[hab.niveau][2]
            hab.t += dt
            if hab.t >= CROISSANCE:
                hab.t -= CROISSANCE
                if hab.pop < cap:
                    hab.pop += 1
                # pleine : la moitié part fonder ailleurs (ou combattre un voisin ennemi)
                if hab.pop >= cap and nb[hab.camp] < MAX_FIDELES and (
                        self.place_libre(i, j) or self.ennemi_proche(hab.camp, i + .5, j + .5, 8)):
                    partants = max(1, cap // 2)
                    hab.pop -= partants
                    nb[hab.camp] += 1
                    self.liberer(i, j, partants, hab.camp)
            self.foi[hab.camp] += hab.pop * FOI_PAR_HABITANT * dt
        for c in range(2):
            r = self.ralliement[c]
            if r is not None:
                r[2] -= dt
                if r[2] <= 0:
                    self.ralliement[c] = None
        self.t_influence -= dt
        if self.t_influence <= 0:
            self.t_influence = .25
            self.calculer_influence()
        if self.ncamps > 1 and self.gagnant is None and self.temps > 2:
            pops = [self.stats(c)[0] for c in range(2)]
            for c in range(2):
                if pops[c] == 0:
                    self.gagnant = 1 - c
                    self.evenements.append((-1, f"Le peuple {CAMPS[c][0].lower()} a disparu"))

    def stats(self, camp):
        pop = sum(h.pop for h in self.habitations.values() if h.camp == camp)
        nh = sum(1 for h in self.habitations.values() if h.camp == camp)
        fid = [f for f in self.fideles if f.camp == camp]
        return pop + sum(f.pop for f in fid), nh, len(fid)

    def vider(self):
        """Renvoie et efface les effets et événements produits depuis le dernier appel."""
        eff, evt = self.effets, self.evenements
        self.effets, self.evenements = [], []
        return eff, evt

    # ------------------------------------------------------------ réseau
    def etat(self, avec_relief):
        d = {
            "foi": [round(v, 1) for v in self.foi],
            "noy": self.noyes,
            "gag": self.gagnant,
            "ral": [None if r is None else [round(r[0], 2), round(r[1], 2), round(r[2], 1)] for r in self.ralliement],
            "hab": [[h.i, h.j, h.pop, h.niveau, h.camp] for h in self.habitations.values()],
            "fid": [[f.id, round(f.x, 3), round(f.y, 3), f.pop, f.camp, f.mode == "appel", f.duel is not None]
                    for f in self.fideles],
            "nc": self.ncamps,
            "tps": round(self.temps, 1),
            "inf": self.limite_influence,
        }
        if avec_relief:
            d["h"] = "".join(chr(48 + v) for ligne in self.h for v in ligne)
            d["v"] = self.version
        return d

    def charger_etat(self, d):
        """Côté client : remplace l'état local par celui reçu de l'hôte."""
        self.foi = [float(v) for v in d["foi"]]
        self.noyes = [int(v) for v in d["noy"]]
        self.gagnant = d["gag"]
        self.ncamps = int(d["nc"])
        self.temps = float(d.get("tps", self.temps))
        self.limite_influence = bool(d["inf"])
        self.ralliement = [None if r is None else list(r) for r in d["ral"]]
        if "h" in d and len(d["h"]) == NV * NV:
            s = d["h"]
            for i in range(NV):
                for j in range(NV):
                    v = clamp(ord(s[i * NV + j]) - 48, 0, MAXH)
                    if self.h[i][j] != v:
                        self.h[i][j] = v
                        if self.sales is not None:
                            self.sales.add((i, j))
            self.version += 1
        self.habitations = {}
        for i, j, pop, niv, camp in d["hab"]:
            hab = Habitation(int(i), int(j), int(pop), int(camp) & 1)
            hab.niveau = int(clamp(niv, 0, len(NIVEAUX) - 1))
            self.habitations[(hab.i, hab.j)] = hab
        self.fideles = []
        for k, x, y, p, c, a, duel in d["fid"]:
            f = Fidele(int(k), float(x), float(y), int(p), int(c) & 1, "appel" if a else "libre")
            f.duel = -1 if duel else None
            self.fideles.append(f)
        self.calculer_influence()
