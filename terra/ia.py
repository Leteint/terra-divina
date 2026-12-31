"""Dieu adverse contrôlé par l'ordinateur."""
import math
import random

from .regles import N, POUVOIRS, SEISME, APPEL, NIVEAUX

NIVEAUX_IA = {  # délai entre deux décisions (s), réserve de foi, agressivité, paix initiale (s), supériorité exigée
    "facile": (2.6, 60, .3, 480, 3.2),
    "normal": (.8, 25, 1.0, 180, 1.6),
    "difficile": (.4, 15, 1.6, 120, 1.15),
}


class IA:
    def __init__(self, monde, camp, niveau="normal", graine=None):
        self.monde = monde
        self.camp = camp
        self.niveau = niveau
        self.delai, self.reserve, self.agressivite, paix, self.superiorite = NIVEAUX_IA[niveau]
        self.rng = random.Random(graine)
        self.t = 1.5
        self.t_attaque = paix + self.rng.uniform(0, 30)
        self.t_seisme = paix + self.rng.uniform(60, 120) / self.agressivite
        self.relie = False            # un chemin à pied mène-t-il à l'ennemi ?
        self.t_relie = 0.0

    def maj(self, dt):
        m = self.monde
        self.t -= dt
        self.t_attaque -= dt
        self.t_seisme -= dt
        self.t_relie -= dt
        if self.t > 0 or m.gagnant is not None:
            return
        self.t = self.delai * self.rng.uniform(.7, 1.3)
        c = self.camp
        mes_hab = [h for h in m.habitations.values() if h.camp == c]
        if self.t_relie <= 0:
            self.t_relie = 4.0
            self.relie = m.relies()
            riche = m.foi[c] - self.reserve
            if self.niveau != "facile" and riche > 250:     # trop de foi qui dort : on presse l'offensive
                self.t_attaque = min(self.t_attaque, 8)
                self.t_seisme = min(self.t_seisme, 12)
        # deux îles : jeter un pont vers l'ennemi quand la paix touche à sa fin
        if not self.relie and m.ncamps > 1 and self.t_attaque < 90 and self.rng.random() < .3 + .2 * self.agressivite:
            if self.pont():
                return
        if self.t_attaque <= 0 and self.relie and self.attaquer(mes_hab):
            return
        if self.t_seisme <= 0 and self.niveau != "facile" and self.seisme():
            return
        self.aplanir(mes_hab)

    # ------------------------------------------------------------ attaque
    def attaquer(self, mes_hab):
        m, c = self.monde, self.camp
        cout = POUVOIRS[APPEL][1]
        if m.foi[c] < cout + self.reserve or not mes_hab:
            return False
        force = sum(h.pop // 2 for h in mes_hab if h.pop >= 4) + \
            sum(f.pop for f in m.fideles if f.camp == c)
        cibles = []
        ecrasant = sum(h.pop for h in mes_hab) > 6 * max(1, sum(g.pop for g in m.habitations.values() if g.camp != c))
        for h in m.habitations.values():
            if h.camp == c:
                continue
            dist = min(math.hypot(h.i - a.i, h.j - a.j) for a in mes_hab)
            if dist <= (16 if m.ncamps < 2 else 30) or ecrasant:
                cibles.append((h.pop + dist * .5, h))
        if not cibles:
            self.t_attaque = 20
            return False
        _, cible = min(cibles, key=lambda t: t[0])
        if force < cible.pop * self.superiorite + 4:
            self.t_attaque = 15
            return False
        m.appel(c, cible.i, cible.j)
        self.t_attaque = self.rng.uniform(40, 70) / self.agressivite
        return True

    def seisme(self):
        m, c = self.monde, self.camp
        cout = POUVOIRS[SEISME][1]
        if m.foi[c] < cout + 60:
            return False
        seuil = 3 if m.foi[c] < 400 else 1
        grandes = [h for h in m.habitations.values() if h.camp != c and h.niveau >= seuil]
        if not grandes:
            self.t_seisme = 30
            return False
        # viser le cœur de la plus forte concentration ennemie
        best = max(grandes, key=lambda h: sum(g.pop for g in m.habitations.values()
                                              if g.camp != c and abs(g.i - h.i) <= 3 and abs(g.j - h.j) <= 3))
        mes_proches = sum(1 for g in m.habitations.values()
                          if g.camp == c and abs(g.i - best.i) <= 4 and abs(g.j - best.j) <= 4)
        if mes_proches:
            self.t_seisme = 20
            return False
        m.seisme(c, best.i, best.j)
        self.t_seisme = self.rng.uniform(100, 160) / self.agressivite
        return True

    def pont(self):
        """Élève, dans son territoire, le sommet marin le plus proche de l'ennemi."""
        m, c = self.monde, self.camp
        if m.foi[c] < self.reserve + 4:
            return False
        ennemis = [h for h in m.habitations.values() if h.camp != c]
        if ennemis:
            ex = sum(h.i for h in ennemis) / len(ennemis)
            ey = sum(h.j for h in ennemis) / len(ennemis)
        else:
            from .regles import DEPARTS
            ex, ey = DEPARTS[1 - c][0] * N, DEPARTS[1 - c][1] * N
        meilleurs = []
        inf = m.influence[c]
        for a in range(1, N):
            for b in range(1, N):
                if m.h[a][b] == 0 and inf[a * (N + 1) + b]:
                    meilleurs.append((math.hypot(a - ex, b - ey) + self.rng.random() * .8, a, b))
        meilleurs.sort()
        for _, a, b in meilleurs[:4]:
            if m.agir(c, a, b, 1) is None:
                return True
        return False

    # ------------------------------------------------------------ terrassement
    def aplanir(self, mes_hab):
        m, c = self.monde, self.camp
        reserve = self.reserve
        if self.t_attaque < 25:                 # mettre de côté de quoi lancer l'attaque
            reserve += POUVOIRS[APPEL][1]
        if self.t_seisme < 25 and self.niveau != "facile":
            reserve += POUVOIRS[SEISME][1]
        budget = m.foi[c] - reserve
        if budget < 2:
            return
        if mes_hab:
            # surtout les habitations qui peuvent encore grandir
            poids = [(len(NIVEAUX) - h.niveau) ** 2 for h in mes_hab]
            hab = self.rng.choices(mes_hab, poids)[0]
            ci, cj, cible = hab.i, hab.j, m.plate(hab.i, hab.j)
        else:
            fid = [f for f in m.fideles if f.camp == c]
            if not fid:
                return
            f = self.rng.choice(fid)
            ci, cj = int(f.x), int(f.y)
            cible = max(1, round(m.altitude(f.x, f.y)))
        if cible is None:
            return
        protege = {(h.i, h.j) for h in mes_hab if (h.i, h.j) != (ci, cj)}
        candidats = []
        for a in range(ci - 2, ci + 4):
            for b in range(cj - 2, cj + 4):
                if 0 < a < N and 0 < b < N and m.h[a][b] != cible and m.peut_agir(c, a, b):
                    candidats.append((abs(a - ci - .5) + abs(b - cj - .5), a, b))
        candidats.sort()
        for _, a, b in candidats[:6]:
            d = 1 if m.h[a][b] < cible else -1
            plan = m.planifier(a, b, d)
            if not plan or len(plan) > min(10, budget):
                continue
            # ne pas abîmer une autre de ses habitations
            if any((x - di, y - dj) in protege for (x, y) in plan for di in (0, 1) for dj in (0, 1)):
                continue
            m.agir(c, a, b, d)
            return
