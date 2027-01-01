"""Dieu adverse contrôlé par l'ordinateur."""
import math
import random

from .monde import emprise
from .regles import N, FORCE_NIVEAU, POUVOIRS, SEISME, APPEL, MARAIS, MONTAGNE, CHEVALIER, DELUGE, ARMAGEDDON, NIVEAUX

NIVEAUX_IA = {  # délai entre deux décisions (s), réserve de foi, agressivité, paix initiale (s), supériorité exigée
    "facile": (2.6, 60, .3, 480, 3.2),
    "normal": (.8, 25, 1.0, 180, 1.6),
    "difficile": (.4, 15, 1.6, 120, 1.35),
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
        self.t_sorts = paix + self.rng.uniform(30, 90) / self.agressivite    # marécage, montagne, chevalier, déluge
        self.relie = False            # un chemin à pied mène-t-il à l'ennemi ?
        self.t_relie = 0.0
        self.cible = None             # à 3 ou 4 peuples : le peuple qu'on vise en priorité

    def maj(self, dt):
        m = self.monde
        self.t -= dt
        self.t_attaque -= dt
        self.t_seisme -= dt
        self.t_relie -= dt
        self.t_sorts -= dt
        if self.t > 0 or m.gagnant is not None or m.armageddon:
            return
        self.t = self.delai * self.rng.uniform(.7, 1.3)
        c = self.camp
        mes_hab = [h for h in m.habitations.values() if h.camp == c]
        if m.rassemblement[c] is not None:      # chevalier assez fort (ou temps presque écoulé) : au combat !
            ch = m.chevalier_de(c)
            if ch is not None and (ch.pop >= 60 + 40 * self.agressivite or m.rassemblement[c][2] < 8):
                m.chevalier(c, 0, 0)
        if self.t_relie <= 0:
            self.t_relie = 4.0
            atteints = m.peuples_atteignables(c) - m.elimines
            self.relie = bool(atteints)
            self.choisir_cible(atteints)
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
        if self.t_sorts <= 0 and self.niveau != "facile" and self.sorts(mes_hab):
            self.t_sorts = self.rng.uniform(50, 100) / self.agressivite
            return
        self.aplanir(mes_hab)

    # ------------------------------------------------------------ cible
    def choisir_cible(self, atteints):
        """Le peuple visé : parmi ceux qu'on peut atteindre à pied, le plus faible et le plus proche ;
        sinon l'île voisine la plus proche (pour y jeter un pont)."""
        m, c = self.monde, self.camp
        autres = m.autres(c)
        if not autres:
            self.cible = None
            return
        moi = m.departs[c]
        def score(k):
            d = math.hypot(m.departs[k][0] - moi[0], m.departs[k][1] - moi[1])
            return m.stats(k)[0] * (1 + d) * (.6 if k in atteints else 1.0) + (0 if k in atteints else 1e6)
        self.cible = min(autres, key=score)

    def est_cible(self, camp):
        """Habitation visable : un ennemi ; à 3 ou 4 peuples, de préférence le peuple visé."""
        return self.monde.hostile(camp, self.camp) and (self.cible is None or self.monde.ncamps <= 2 or camp == self.cible)

    def force_des_autres(self):
        m = self.monde
        forces = [m.stats(k)[0] for k in m.autres(self.camp)]
        return max(forces, default=0), sum(forces)

    # ------------------------------------------------------------ attaque
    def attaquer(self, mes_hab):
        m, c = self.monde, self.camp
        cout = POUVOIRS[APPEL][1]
        if m.foi[c] < cout + self.reserve or not mes_hab:
            return False
        if m.ralliement[c] is not None:         # un drapeau est déjà planté : on laisse l'assaut se faire
            return False
        force = sum(h.pop // 2 * FORCE_NIVEAU[h.niveau] for h in mes_hab if h.pop >= 4) + \
            sum(f.pop for f in m.fideles if f.camp == c)
        cibles = []
        ecrasant = sum(h.force() for h in mes_hab) > 6 * max(1, sum(g.force() for g in m.habitations.values() if m.hostile(g.camp, c)))
        for h in m.habitations.values():
            if not m.hostile(h.camp, c):
                continue
            dist = min(math.hypot(h.i - a.i, h.j - a.j) for a in mes_hab)
            if dist <= (16 if m.ncamps < 2 else 30) or ecrasant:
                cibles.append((h.force() + dist * .5, h))
        if not cibles:
            self.t_attaque = 20
            return False
        _, cible = min(cibles, key=lambda t: t[0])
        if force < cible.force() * self.superiorite + 4:
            self.t_attaque = 15
            return False
        m.appel(c, cible.i, cible.j)
        self.t_attaque = self.rng.uniform(40, 70) / self.agressivite
        return True

    def foyer_ennemi(self, niveau_min=1):
        """L'habitation ennemie au cœur de la plus forte concentration ennemie."""
        m, c = self.monde, self.camp
        ennemies = [h for h in m.habitations.values() if self.est_cible(h.camp) and h.niveau >= niveau_min]
        if not ennemies:
            ennemies = [h for h in m.habitations.values() if m.hostile(h.camp, c) and h.niveau >= niveau_min]
        if not ennemies:
            return None
        return max(ennemies, key=lambda h: sum(g.pop for g in m.habitations.values()
                                               if g.camp == h.camp and abs(g.i - h.i) <= 3 and abs(g.j - h.j) <= 3))

    def sorts(self, mes_hab):
        m, c = self.monde, self.camp
        libre = m.foi[c] - self.reserve
        # le chevalier : rassemblement près de l'ennemi quand un passage y mène, puis on l'envoie au combat
        if m.rassemblement[c] is not None:
            return False
        en_route = sum(f.pop for f in m.fideles if f.camp == c and f.mode not in ("chevalier", "garde"))
        if self.relie and en_route >= 25 and libre >= POUVOIRS[CHEVALIER][1] and mes_hab:
            ennemi = self.foyer_ennemi(0)
            if ennemi:
                base = min(mes_hab, key=lambda h: (h.i - ennemi.i) ** 2 + (h.j - ennemi.j) ** 2)
                if m.chevalier(c, base.i, base.j) is None:
                    return True
        # l'Armageddon, quand on est nettement plus fort (normal et difficile) ; si la partie
        # s'éternise, l'avance exigée baisse (de 50 % à 12 min jusqu'à 5 % à 20 min) : la bataille finale tranche
        if libre >= POUVOIRS[ARMAGEDDON][1] + 50 and not m.armageddon:
            exige = max(1.05, 1.5 - max(0.0, m.temps - 720) / 480 * .45)
            fmax, fsomme = self.force_des_autres()
            moi = sum(m.stats(k)[0] for k in [c] + m.allies(c))      # en équipes : la force de toute l'équipe
            if moi > exige * max(1, fsomme if m.en_equipes else fmax) and moi > .8 * fsomme and m.armageddon_(c) is None:
                return True
        # le déluge (difficile), si l'ennemi vit plus bas que nous
        if self.niveau == "difficile" and libre >= POUVOIRS[DELUGE][1] + 100:
            bas = lambda camp: sum(1 for h in m.habitations.values() if h.camp == camp and m.plate(h.i, h.j) == 1)
            if self.cible is not None and bas(self.cible) >= bas(c) + 6 and m.deluge(c) is None:
                return True
        cible = self.foyer_ennemi(1)
        if cible is None:
            return False
        if any(not m.hostile(g.camp, c) and abs(g.i - cible.i) <= 4 and abs(g.j - cible.j) <= 4 for g in m.habitations.values()):
            return False                  # jamais sur ses propres habitations (ni sur celles d'un allié)
        # la montagne (difficile) sur les grandes demeures, sinon le marécage
        if self.niveau == "difficile" and cible.niveau >= 3 and libre >= POUVOIRS[MONTAGNE][1] + 60:
            if m.montagne(c, cible.i, cible.j) is None:
                return True
        if libre >= POUVOIRS[MARAIS][1] + 30 and m.marecage(c, cible.i, cible.j) is None:
            return True
        return False

    def seisme(self):
        m, c = self.monde, self.camp
        cout = POUVOIRS[SEISME][1]
        if m.foi[c] < cout + 60:
            return False
        seuil = 3 if m.foi[c] < 400 else 1
        grandes = [h for h in m.habitations.values() if self.est_cible(h.camp) and h.niveau >= seuil] or \
            [h for h in m.habitations.values() if m.hostile(h.camp, c) and h.niveau >= seuil]
        if not grandes:
            self.t_seisme = 30
            return False
        # viser le cœur de la plus forte concentration ennemie
        best = max(grandes, key=lambda h: sum(g.pop for g in m.habitations.values()
                                              if g.camp == h.camp and abs(g.i - h.i) <= 3 and abs(g.j - h.j) <= 3))
        mes_proches = sum(1 for g in m.habitations.values()
                          if not m.hostile(g.camp, c) and abs(g.i - best.i) <= 4 and abs(g.j - best.j) <= 4)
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
        ennemis = [h for h in m.habitations.values() if self.est_cible(h.camp)]
        if ennemis:
            ex = sum(h.i for h in ennemis) / len(ennemis)
            ey = sum(h.j for h in ennemis) / len(ennemis)
        else:
            k = self.cible if self.cible is not None else (m.autres(c) or [1 - c])[0]
            ex, ey = m.departs[k][0] * N, m.departs[k][1] * N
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
            cx, cy = hab.centre()              # centre réel de l'emprise (une demeure 2×2 déborde d'un côté)
        else:
            fid = [f for f in m.fideles if f.camp == c]
            if not fid:
                return
            f = self.rng.choice(fid)
            ci, cj = int(f.x), int(f.y)
            cx, cy = ci + .5, cj + .5
            cible = max(1, round(m.altitude(f.x, f.y)))
        if cible is None:
            return
        protege = {case for h in mes_hab if (h.i, h.j) != (ci, cj) for case in emprise(h.i, h.j, h.niveau)}
        candidats = []
        for a in range(math.ceil(cx - 2.6), math.floor(cx + 2.6) + 1):     # sommets autour du centre, à ±2,5
            for b in range(math.ceil(cy - 2.6), math.floor(cy + 2.6) + 1):
                if 0 < a < N and 0 < b < N and m.h[a][b] != cible and m.peut_agir(c, a, b):
                    # petit tirage au sort entre coins à égale distance : sans lui, l'ordinateur aplanit
                    # toujours vers les petites coordonnées, ce qui avantage certaines îles
                    candidats.append((abs(a - cx) + abs(b - cy) + self.rng.random() * .1, a, b))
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
