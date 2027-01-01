"""Simulation du monde (indépendante de l'affichage, utilisée aussi par l'hôte réseau)."""
import math
import random

from .regles import (N, MAXH, COUT_CASE, FOI_DEPART, FOI_PAR_HABITANT, CROISSANCE,
                     VITESSE_FIDELE, USURE_DEHORS, USURE_EAU, SEUIL_REFUGE, RAYON_REFUGE, MAX_FIDELES, NIVEAUX, POUVOIRS, SEISME, APPEL,
                     MARAIS, MONTAGNE, CHEVALIER, DELUGE, ARMAGEDDON, FORCE_NIVEAU, CROISSANCE_NIVEAU, DUREE_ARMAGEDDON, ACCEL_ARMAGEDDON, COTE_EMPRISE, RAYON_MARAIS, RAYON_MONTAGNE, HAUTEUR_MONTAGNE,
                     RAYON_SEISME, DUREE_APPEL, DUREE_RASSEMBLEMENT, INFLUENCE_HAB, INFLUENCE_FIDELE,
                     DEPARTS, CAMPS, MAX_CAMPS, NOMS_PEUPLES, iles, equipes_de, clamp)

NV = N + 1          # nombre de sommets par côté
CODES_MODE = {"libre": "l", "appel": "a", "assaut": "s", "chevalier": "c", "armageddon": "g", "refuge": "r", "garde": "k", "rejoindre": "j"}


ARMEE = 120        # au-delà de cette force, un groupe ne bâtit plus : il part conquérir


def emprise(i, j, niveau):
    """Cases occupées par une demeure ancrée en (i, j) : 1 case, 2×2 ou 3×3 selon son type."""
    c = COTE_EMPRISE[niveau]
    o = -((c - 1) // 2)
    return [(a, b) for a in range(i + o, i + o + c) for b in range(j + o, j + o + c)]


def centre_emprise(i, j, niveau):
    c = COTE_EMPRISE[niveau]
    o = -((c - 1) // 2)
    return i + o + c / 2, j + o + c / 2


def gens(force, niveau):
    """Nombre d'habitants qu'une force donne dans une demeure de ce niveau (au moins 1)."""
    return max(1, round(force / FORCE_NIVEAU[niveau]))


class Habitation:
    __slots__ = ("i", "j", "pop", "niveau", "t", "camp")

    def __init__(self, i, j, pop, camp):
        self.i, self.j = i, j
        self.pop = pop
        self.niveau = 0
        self.t = 0.0
        self.camp = camp

    def force(self):
        return self.pop * FORCE_NIVEAU[self.niveau]

    def centre(self):
        return centre_emprise(self.i, self.j, self.niveau)


class Fidele:
    """Un groupe en route. Son attribut `pop` est sa FORCE : la somme des forces de ceux qui le composent."""
    __slots__ = ("id", "x", "y", "pop", "camp", "cible", "pause", "phase", "mode", "assaut", "duel", "t_coup", "chemin", "vie")

    def __init__(self, ident, x, y, pop, camp, mode="libre"):
        self.id = ident
        self.x, self.y = x, y
        self.pop = pop
        self.camp = camp
        self.cible = None
        self.pause = 0.0
        self.phase = (ident * 2.399) % 6.283
        # "libre", "appel" (rejoint le drapeau), "assaut", "refuge" (rentre se reposer), "garde" (chevalier
        # qui attend au point de rassemblement), "rejoindre" (marche vers lui) ou "chevalier" (à l'attaque)
        self.mode = mode
        self.assaut = None        # habitation visée (i, j)
        self.duel = None          # id de l'adversaire pendant un combat
        self.t_coup = 0.0
        self.chemin = None        # itinéraire du chevalier : cases à traverser
        self.vie = 1.0            # jauge de vie : s'use hors des demeures, vite dans l'eau


class Monde:
    def __init__(self, graine=None, camps=2, generer=True, influence=True, equipes=False):
        self.rng = random.Random(graine)
        self.ncamps = camps
        self.iles = iles(camps)                 # toutes les îles de la carte
        self.departs = self.iles[:max(1, camps)]   # l'île de chaque peuple
        self.elimines = set()                   # peuples disparus (à 3 ou 4, la partie continue sans eux)
        self.equipe = equipes_de(camps, equipes)   # n° d'équipe de chaque peuple (chacun la sienne sans équipes)
        self.max_fideles = MAX_FIDELES if camps <= 2 else int(MAX_FIDELES * 2 / camps) + 10
        self.limite_influence = influence
        self.h = [[0] * NV for _ in range(NV)]
        self.habitations = {}
        self.marais = set()                     # cases de marécage
        self._occ = None
        self.t_rencontre = 0.0
        self.armageddon = False                 # bataille finale en cours
        self.t_armageddon = 0.0                 # depuis combien de temps
        self.champ = None                       # distance (en cases) de chaque case au centre de l'arène
        self.t_champ = 0.0
        self.fideles = []
        self.foi = [FOI_DEPART] * MAX_CAMPS
        self.noyes = [0] * MAX_CAMPS
        self.gagnant = None
        # rétrospective de fin de partie : [temps, force bleus, force rouges, demeures bleues, demeures rouges]
        # toutes les 5 s, et journal des coups portés : [temps, camp, quoi] (quoi = n° de pouvoir, "prise", "rase")
        self.historique = []
        self.journal = []
        self.t_hist = 0.0
        self.ralliement = [None] * MAX_CAMPS    # [x, y, temps restant]
        self._chev = [(None, None)] * MAX_CAMPS
        self.rassemblement = [None] * MAX_CAMPS  # chevalier en formation : [x, y, temps restant, id du chevalier ou -1]
        self.version = 0                        # change à chaque modification du relief
        self.sales = set()                      # sommets modifiés depuis le dernier dessin
        self.effets = []                        # (type, x, y, camp) pour l'affichage
        self.evenements = []                    # (camp destinataire ou -1, texte)
        self.influence = [bytearray(NV * NV) for _ in range(MAX_CAMPS)]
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
        e = N / 72                              # les reliefs ont été réglés pour une carte de 72 cases
        bosses = [(r.uniform(N * .15, N * .85), r.uniform(N * .15, N * .85),
                   r.uniform(2.5, 7), r.uniform(1.5, 5.5)) for _ in range(int((28 if self.ncamps < 2 else 46) * e * e))]
        bosses += [(r.uniform(N * .3, N * .7), r.uniform(N * .3, N * .7),
                    r.uniform(9, 15) * e, r.uniform(1, 2)) for _ in range(4)]
        for fx, fy in self.iles:                # une terre accueillante à chaque point de départ
            bosses.append((fx * N, fy * N, (6.5 if len(self.iles) <= 2 else 5.5) * e, 3.2 if self.ncamps < 2 else 2.0))
        brut = [[0.0] * NV for _ in range(NV)]
        for i in range(NV):
            for j in range(NV):
                v = 0.0
                for (cx, cy, rad, amp) in bosses:
                    d2 = (i - cx) ** 2 + (j - cy) ** 2
                    v += amp * math.exp(-d2 / (2 * rad * rad))
                if self.ncamps > 1:             # une île par peuple, séparées par des bras de mer
                    dc = min(self.distance_ile(i, j, k) for k in range(len(self.iles)))
                else:
                    dc = max(abs(i - N / 2), abs(j - N / 2)) / (N * .5) * .55 + \
                        math.hypot(i - N / 2, j - N / 2) / (N * .5) * .45
                v *= max(0.0, 1 - dc ** 2.4)
                brut[i][j] = v + r.uniform(-.25, .25)
        if len(self.iles) == 2:                 # duel : île symétrique (demi-tour), équitable pour les deux camps
            brut = [[(brut[i][j] + brut[N - i][N - j]) / 2 for j in range(NV)] for i in range(NV)]
        elif len(self.iles) == 4:               # 3 ou 4 peuples : carte symétrique par quart de tour
            brut = [[(brut[i][j] + brut[N - j][i] + brut[N - i][N - j] + brut[j][N - i]) / 4 for j in range(NV)]
                    for i in range(NV)]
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

    def distance_ile(self, i, j, k):
        """0 au centre de l'île k, 1 sur son rivage (ellipse allongée en travers de la direction du centre)."""
        fx, fy = self.iles[k]
        cx, cy = fx * N, fy * N
        dx, dy = .5 - fx, .5 - fy                   # vers le centre de la carte
        n = math.hypot(dx, dy) or 1
        dx, dy = dx / n, dy / n
        u = (i - cx) * dx + (j - cy) * dy
        v = -(i - cx) * dy + (j - cy) * dx
        ru, rv = (.265, .36) if len(self.iles) <= 2 else (.215, .2)
        return math.hypot(u / (N * ru), v / (N * rv))

    @property
    def en_equipes(self):
        return len(set(self.equipe[:self.ncamps])) < self.ncamps

    def hostile(self, a, b):
        """Deux peuples ennemis (ni le même, ni alliés)."""
        return self.equipe[a] != self.equipe[b]

    def allies(self, camp):
        """Les alliés encore en jeu (sans le peuple lui-même)."""
        return [c for c in range(self.ncamps) if c != camp and c not in self.elimines and not self.hostile(c, camp)]

    def autres(self, camp):
        """Les peuples ennemis encore en jeu."""
        return [c for c in range(self.ncamps) if self.hostile(c, camp) and c not in self.elimines]

    def annoncer_autres(self, camp, txt):
        for c in self.autres(camp):
            self.evenements.append((c, txt))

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
            if self.marais:                     # remodeler la terre assèche le marais
                for c in ((a, b), (a - 1, b), (a, b - 1), (a - 1, b - 1)):
                    self.marais.discard(c)
        self.version += 1
        self.champ = None

    # ------------------------------------------------------------ pouvoirs
    def peut_agir(self, camp, i, j):
        if not self.limite_influence:
            return True
        return 0 <= i <= N and 0 <= j <= N and self.influence[camp][i * NV + j] > 0

    def agir(self, camp, i, j, d):
        """Modeler la terre. Renvoie un message d'erreur ou None."""
        if self.gagnant is not None:
            return "La partie est finie"
        if self.armageddon:
            return "L'Armageddon a commencé : plus aucun pouvoir"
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
        self.verifier_habitations(self.zone_plan(plan))
        return None

    def aplanir(self, camp, i, j):
        """Rapproche d'un cran les 8 sommets voisins de l'altitude du sommet visé (prix normal par sommet)."""
        if self.gagnant is not None:
            return "La partie est finie"
        if self.armageddon:
            return "L'Armageddon a commencé : plus aucun pouvoir"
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

    def payer(self, camp, pouvoir):
        """Renvoie un message d'erreur, ou None après avoir prélevé le coût du pouvoir."""
        cout = POUVOIRS[pouvoir][1]
        if self.gagnant is not None:
            return "La partie est finie"
        if self.armageddon:
            return "L'Armageddon a commencé : plus aucun pouvoir"
        if self.foi[camp] < cout:
            return f"Pas assez de foi ({cout} nécessaires)"
        self.foi[camp] -= cout
        self.noter(camp, pouvoir)
        return None

    def noter(self, camp, quoi):
        """Inscrit un coup porté au journal de la partie (pour la rétrospective)."""
        if len(self.journal) < 4000:
            self.journal.append([round(self.temps, 1), camp, quoi])

    def noter_historique(self):
        """[temps, force de chaque peuple..., demeures de chaque peuple...]"""
        st = [self.stats(c) for c in range(self.ncamps)]
        self.historique.append([round(self.temps, 1)] + [s[0] for s in st] + [s[1] for s in st])

    def retrospective(self):
        return {"hist": self.historique[-800:], "jr": self.journal[-4000:]}

    def marquer_case(self, i, j):
        if self.sales is not None:
            for c in ((i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)):
                self.sales.add(c)

    def marecage(self, camp, i, j):
        """Marécage sur la zone visée (même hors de son territoire) : on ne peut plus y bâtir,
        et les fidèles qui s'y aventurent sont engloutis. Remodeler la terre l'assèche."""
        cases = [(a, b) for a in range(i - RAYON_MARAIS - 1, i + RAYON_MARAIS + 1)
                 for b in range(j - RAYON_MARAIS - 1, j + RAYON_MARAIS + 1)
                 if math.hypot(a + .5 - i, b + .5 - j) <= RAYON_MARAIS + .3 and self.plate(a, b) is not None]
        if not cases:
            return "Il faut un terrain plat pour un marécage"
        err = self.payer(camp, MARAIS)
        if err:
            return err
        for (a, b) in cases:
            self.marais.add((a, b))
            self.marquer_case(a, b)
            hab = self.occupant(a, b)
            if hab is not None:
                del self.habitations[(hab.i, hab.j)]
                self.noyes[hab.camp] += hab.pop
                self.effets.append(("ruine", a + .5, b + .5, hab.camp))
                if hab.camp != camp:
                    self.evenements.append((hab.camp, "Un marécage a englouti une de vos habitations !"))
        self._occ = None
        self.effets.append(("marais", i, j, camp))
        self.version += 1
        return None

    def montagne(self, camp, i, j):
        """Fait surgir une montagne sur la zone visée (même hors de son territoire)."""
        if not (1 < i < N - 1 and 1 < j < N - 1):
            return "Impossible ici"
        err = self.payer(camp, MONTAGNE)
        if err:
            return err
        for k in range(HAUTEUR_MONTAGNE):
            for (a, b) in ((i, j),) if k < 2 else ((i, j), (i + 1, j), (i, j + 1), (i - 1, j), (i, j - 1)):
                plan = self.planifier(a, b, 1)
                plan = {c: v for c, v in plan.items() if math.hypot(c[0] - i, c[1] - j) <= RAYON_MONTAGNE + 1.5}
                if plan:
                    self.appliquer(plan)
        self.verifier_habitations()
        self.effets.append(("montagne", i, j, camp))
        self.evenements.append((-1, "Une montagne surgit de terre !"))
        return None

    def chevalier(self, camp, i, j):
        """Chevalier, en deux temps. 1) On choisit un point de rassemblement : tant que le sort est actif,
        tous les fidèles du camp qui sont dehors y marchent et s'unissent en un chevalier, de plus en plus fort.
        2) Relancer le sort (gratuit) ou attendre la fin du temps : le rassemblement cesse, le chevalier attaque."""
        if self.gagnant is not None:
            return "La partie est finie"
        if self.armageddon:
            return "L'Armageddon a commencé : plus aucun pouvoir"
        if self.rassemblement[camp] is not None:
            self.fin_rassemblement(camp)
            return None
        i, j = int(clamp(i, 0, N - 1)), int(clamp(j, 0, N - 1))
        if self.eau(i, j) or (i, j) in self.marais:
            return "Choisissez la terre ferme pour le chevalier"
        if not self.peut_agir(camp, i, j):
            return "Le chevalier se lève sur votre territoire"
        err = self.payer(camp, CHEVALIER)
        if err:
            return err
        self.rassemblement[camp] = [i + .5, j + .5, DUREE_RASSEMBLEMENT, -1]
        for f in self.fideles:
            if f.camp == camp and f.mode not in ("chevalier", "garde", "armageddon"):
                f.mode, f.cible, f.assaut, f.chemin = "rejoindre", None, None, None
        self.effets.append(("prise", i + .5, j + .5, camp))
        self.evenements.append((camp, "Rassemblement : vos fidèles rejoignent le chevalier (relancez le sort pour l'envoyer au combat)"))
        return None

    def chevalier_de(self, camp):
        r = self.rassemblement[camp]
        if r is None or r[3] < 0:
            return None
        cle = (r[3], self.temps)                 # cherché une fois par pas de simulation, pas par fidèle
        if self._chev[camp][0] != cle:
            self._chev[camp] = (cle, next((f for f in self.fideles if f.id == r[3] and f.pop > 0), None))
        ch = self._chev[camp][1]
        return ch if ch is not None and ch.pop > 0 else None

    def fin_rassemblement(self, camp):
        """Le rassemblement cesse : les fidèles reprennent leur vie, le chevalier part au combat."""
        ch = self.chevalier_de(camp)
        self.rassemblement[camp] = None
        for f in self.fideles:
            if f.camp == camp and f.mode == "rejoindre":
                f.mode, f.cible, f.assaut = "libre", None, None
        if ch is None:
            self.evenements.append((camp, "Le rassemblement s'achève sans chevalier"))
            return
        ch.mode, ch.cible, ch.assaut, ch.chemin, ch.pause = "chevalier", None, None, None, .5
        self.noter(camp, "charge")
        self.effets.append(("prise", ch.x, ch.y, camp))
        self.evenements.append((camp, f"Le chevalier de force {ch.pop} part au combat !"))
        self.annoncer_autres(camp, "Un chevalier ennemi est en marche !")

    def deluge(self, camp, i=0, j=0):
        """Les eaux montent : tout le relief descend d'un niveau."""
        err = self.payer(camp, DELUGE)
        if err:
            return err
        for a in range(NV):
            for b in range(NV):
                if self.h[a][b] > 0:
                    self.h[a][b] -= 1
        self.marais = {c for c in self.marais if self.plate(*c) is not None}
        self.sales = None
        self.champ = None
        self.version += 1
        self.verifier_habitations()
        self.effets.append(("deluge", N / 2, N / 2, camp))
        self.evenements.append((-1, "Déluge ! Les eaux montent sur toute la terre"))
        return None

    def armageddon_(self, camp, i=0, j=0):
        """Armageddon : tous les habitants des deux camps quittent leurs demeures et marchent
        vers une arène surgie au centre de la carte, où ils se battent jusqu'au dernier."""
        err = self.payer(camp, ARMAGEDDON)
        if err:
            return err
        c = N // 2
        # l'arène au centre, et une chaussée qui la relie à chaque île
        for a in range(NV):
            for b in range(NV):
                if not (0 < a < N and 0 < b < N):
                    continue
                dans_arene = math.hypot(a - c, b - c) <= 6
                chaussee = any(self.pres_du_segment(a, b, fx * N, fy * N, c, c, 1.6) for fx, fy in self.iles)
                if (dans_arene or chaussee) and self.h[a][b] == 0:
                    self.h[a][b] = 1
        self.marais = {m for m in self.marais if math.hypot(m[0] - c, m[1] - c) > 7}
        self.sales = None
        self.version += 1
        for hab in list(self.habitations.values()):
            self.fideles.append(Fidele(self.nouvel_id(), hab.i + .5, hab.j + .5, hab.force(), hab.camp, "armageddon"))
            self.effets.append(("ruine", hab.i + .5, hab.j + .5, hab.camp))
        self.habitations = {}
        self._occ = None
        for f in self.fideles:
            f.mode, f.cible, f.assaut, f.chemin = "armageddon", None, None, None
        self.ralliement = [None] * MAX_CAMPS
        self.rassemblement = [None] * MAX_CAMPS
        self.armageddon = True
        self.t_armageddon = 0.0
        self.champ = None
        self.effets.append(("armageddon", c, c, camp))
        self.evenements.append((-1, "ARMAGEDDON ! Tous les peuples marchent vers la bataille finale"))
        return None

    @staticmethod
    def pres_du_segment(a, b, x0, y0, x1, y1, r):
        dx, dy = x1 - x0, y1 - y0
        L = dx * dx + dy * dy or 1
        t = clamp(((a - x0) * dx + (b - y0) * dy) / L, 0, 1)
        return math.hypot(a - x0 - t * dx, b - y0 - t * dy) <= r

    def calculer_champ(self):
        """Distance à pied de chaque case au centre de l'arène (on suit la pente vers 0)."""
        from collections import deque
        c = (N // 2, N // 2)
        champ = {c: 0}
        file = deque([c])
        while file:
            i, j = file.popleft()
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                n = (i + di, j + dj)
                if n in champ or not (0 <= n[0] < N and 0 <= n[1] < N) or self.eau(*n) or n in self.marais:
                    continue
                if di and dj and (self.eau(i + di, j) or self.eau(i, j + dj)):
                    continue
                champ[n] = champ[(i, j)] + 1
                file.append(n)
        self.champ = champ

    def vers_arene(self, f):
        """Cible du prochain pas d'un fidèle pendant l'Armageddon."""
        if self.champ is None:
            self.calculer_champ()
        ici = (int(f.x), int(f.y))
        d = self.champ.get(ici)
        if d is None:
            f.pause = 1.0                   # coupé du reste du monde : il attend
            return None
        if d <= 4:                          # dans l'arène : sus à l'ennemi le plus proche
            ennemi = min((g for g in self.fideles if self.hostile(g.camp, f.camp)),
                         key=lambda g: (g.x - f.x) ** 2 + (g.y - f.y) ** 2, default=None)
            if ennemi is not None:
                return (ennemi.x, ennemi.y)
            return (N / 2, N / 2)
        i, j = ici
        for di, dj in ((1, 1), (-1, -1), (1, -1), (-1, 1), (1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (i + di, j + dj)
            if self.champ.get(n, 1e9) < d:
                return (n[0] + .5, n[1] + .5)
        return (N / 2, N / 2)

    def seisme(self, camp, i, j):
        cout = POUVOIRS[SEISME][1]
        if self.gagnant is not None:
            return "La partie est finie"
        if self.armageddon:
            return "L'Armageddon a commencé : plus aucun pouvoir"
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
        self.noter(camp, SEISME)
        self.evenements.append((camp, "Séisme !"))
        self.annoncer_autres(camp, "Un séisme frappe la terre !")
        self.verifier_habitations()
        return None

    def appel(self, camp, i, j):
        cout = POUVOIRS[APPEL][1]
        if self.gagnant is not None:
            return "La partie est finie"
        if self.armageddon:
            return "L'Armageddon a commencé : plus aucun pouvoir"
        i, j = int(clamp(i, 0, N - 1)), int(clamp(j, 0, N - 1))
        if self.eau(i, j):
            return "Plantez le drapeau sur la terre ferme"
        if self.foi[camp] < cout:
            return f"Pas assez de foi ({cout} nécessaires)"
        self.foi[camp] -= cout
        self.noter(camp, APPEL)
        self.ralliement[camp] = [i + .5, j + .5, DUREE_APPEL]
        for f in self.fideles:
            if f.camp == camp and f.mode not in ("chevalier", "garde", "armageddon") and \
                    not (f.mode == "rejoindre" and self.rassemblement[camp] is not None):
                f.mode, f.cible, f.assaut = "appel", None, None
        for hab in list(self.habitations.values()):
            if hab.camp == camp and hab.pop >= 4:
                partants = hab.pop // 2
                hab.pop -= partants
                self.fideles.append(Fidele(self.nouvel_id(), hab.i + .5, hab.j + .9,
                                           partants * FORCE_NIVEAU[hab.niveau], camp, "appel"))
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

    # ------------------------------------------------------------ emprise au sol
    def occupation(self):
        """Case -> demeure qui l'occupe (recalculé à la demande)."""
        if self._occ is None:
            occ = {}
            for hab in self.habitations.values():
                for c in emprise(hab.i, hab.j, hab.niveau):
                    occ[c] = hab
            self._occ = occ
        return self._occ

    def occupant(self, i, j):
        """Demeure dont l'emprise couvre la case (i, j), ou None."""
        hab = self.occupation().get((i, j))
        if hab is not None and self.habitations.get((hab.i, hab.j)) is not hab:
            return None
        return hab

    def libre_autour(self, a, b, moi=None, evince=None):
        """Ni la case ni ses voisines ne sont occupées par une autre demeure (une allée sépare les demeures).
        Si `evince` est un ensemble, les petites demeures du même camp que `moi` n'en empêchent pas :
        elles y sont ajoutées (elles laisseront la place en devenant des personnages)."""
        occ = self.occupation()
        for x in (a - 1, a, a + 1):
            for y in (b - 1, b, b + 1):
                h = occ.get((x, y))
                if h is not None and h is not moi and self.habitations.get((h.i, h.j)) is h:
                    if evince is not None and h.camp == moi.camp and h.niveau <= moi.niveau:
                        evince.add(h)
                        continue
                    return False
        return True

    def surface_plate(self, i, j, moi=None, evincer=False):
        """Cases plates à la même altitude, non occupées par une autre demeure, dans le carré 5×5 autour."""
        ha = self.plate(i, j)
        if ha is None:
            return 0
        occ = self.occupation()
        n = 0
        for a in range(i - 2, i + 3):
            for b in range(j - 2, j + 3):
                if self.plate(a, b) == ha:
                    h = occ.get((a, b))
                    if h is None or h is moi or (evincer and h.camp == moi.camp and h.niveau <= moi.niveau):
                        n += 1
        return n

    def niveau_pour(self, i, j, moi=None, evince=None):
        """Le plus grand type de demeure dont l'emprise tient sur le terrain plat libre.
        Avec `evince` (un ensemble), une demeure existante peut s'étendre sur ses petites voisines
        du même camp : celles qui la gênent sont placées dans l'ensemble (elles deviendront des personnages)."""
        ha = self.plate(i, j)
        evincer = evince is not None and moi is not None
        s = self.surface_plate(i, j, moi, evincer)
        s_libre = self.surface_plate(i, j, moi) if evincer else s
        for k in range(len(NIVEAUX) - 1, 0, -1):
            if s < NIVEAUX[k][1]:
                continue
            genees = set() if evincer else None
            if all(self.plate(a, b) == ha and (a, b) not in self.marais and self.libre_autour(a, b, moi, genees)
                   for (a, b) in emprise(i, j, k)):
                if genees:
                    if k <= moi.niveau:          # on n'evince que pour grandir
                        continue
                    evince |= genees
                elif s_libre < NIVEAUX[k][1]:   # la surface comptait des voisines qu'on n'evince pas
                    continue
                return k
        return 0

    def constructible(self, i, j):
        if self.plate(i, j) is None or (i, j) in self.marais:
            return False
        return self.libre_autour(i, j)

    def altitude(self, x, y):
        """Altitude interpolée en un point (coordonnées en cases)."""
        i, j = int(clamp(x, 0, N - 1e-6)), int(clamp(y, 0, N - 1e-6))
        fx, fy = x - i, y - j
        a, b, c, d = self.coins(i, j)
        return (a * (1 - fx) * (1 - fy) + b * fx * (1 - fy)
                + c * fx * fy + d * (1 - fx) * fy)

    def relies(self, camp=0, autre=None):
        """True si un chemin à pied (sans eau) relie une habitation du camp à une habitation de `autre`
        (par défaut : de n'importe quel autre peuple)."""
        return bool(self.peuples_atteignables(camp) & ({autre} if autre is not None else set(range(MAX_CAMPS))))

    def peuples_atteignables(self, camp):
        """Peuples dont une habitation est reliée à pied à une habitation du camp."""
        hb = self.habitations
        depart = [(h.i, h.j) for h in hb.values() if h.camp == camp]
        buts = {(h.i, h.j): h.camp for h in hb.values() if self.hostile(h.camp, camp)}
        trouves = set()
        if not depart or not buts:
            return trouves
        vus = set(depart)
        pile = list(depart)
        while pile:
            i, j = pile.pop()
            if (i, j) in buts:
                trouves.add(buts[(i, j)])
            for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1), (i + 1, j + 1), (i - 1, j - 1),
                         (i + 1, j - 1), (i - 1, j + 1)):
                if (a, b) not in vus and 0 <= a < N and 0 <= b < N and not self.eau(a, b):
                    vus.add((a, b))
                    pile.append((a, b))
        return trouves

    # ------------------------------------------------------------ territoire
    def calculer_influence(self):
        for c in range(MAX_CAMPS):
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
        fx, fy = self.departs[camp] if self.ncamps > 1 else (.5, .5)
        essais = 0
        while n and essais < 8000:
            essais += 1
            rayon = 5 if essais < 4000 else N
            i = int(clamp(fx * N + self.rng.randint(-rayon, rayon), 1, N - 2))
            j = int(clamp(fy * N + self.rng.randint(-rayon, rayon), 1, N - 2))
            if not self.eau(i, j):
                self.fideles.append(Fidele(self.nouvel_id(), i + .5, j + .5, 1, camp))
                n -= 1

    def liberer(self, i, j, force, camp):
        """Fait sortir d'une habitation (détruite ou pleine) des fidèles de cette force totale."""
        k = clamp(force // 6, 1, 3)
        part = max(1, force // k)
        for _ in range(k):
            ang = self.rng.random() * 6.283
            x = clamp(i + .5 + .6 * math.cos(ang), 0.1, N - .1)
            y = clamp(j + .5 + .6 * math.sin(ang), 0.1, N - .1)
            self.fideles.append(Fidele(self.nouvel_id(), x, y, part, camp))

    @staticmethod
    def zone_plan(plan):
        """Demeures qu'un remodelage peut toucher : boîte des sommets modifiés, élargie de 5 cases."""
        xs = [c[0] for c in plan]
        ys = [c[1] for c in plan]
        return (min(xs) - 5, min(ys) - 5, max(xs) + 5, max(ys) + 5)

    def verifier_habitations(self, zone=None):
        """Revoit le type de chaque demeure (ou seulement de celles dont l'ancre est dans
        zone = (i0, j0, i1, j1)) : ruine, agrandissement, rétrécissement."""
        for (i, j), hab in list(self.habitations.items()):
            if zone is not None and not (zone[0] <= i <= zone[2] and zone[1] <= j <= zone[3]):
                continue
            if self.habitations.get((i, j)) is not hab:     # déjà absorbée par une voisine
                continue
            if self.plate(i, j) is None:
                del self.habitations[(i, j)]
                self._occ = None
                self.liberer(i, j, hab.force(), hab.camp)
                self.effets.append(("ruine", i + .5, j + .5, hab.camp))
            else:
                evincees = set()
                niv = self.niveau_pour(i, j, hab, evincees)
                if niv != hab.niveau:
                    hab.niveau = niv
                    self._occ = None
                if evincees:
                    # la demeure s'agrandit : les petites demeures de son camp prises dans sa zone
                    # disparaissent, leurs habitants en sortent en personnages qui gardent leur force
                    for g in evincees:
                        if self.habitations.get((g.i, g.j)) is g:
                            del self.habitations[(g.i, g.j)]
                            self.liberer(g.i, g.j, g.force(), g.camp)
                    self.effets.append(("construction", *hab.centre(), hab.camp))
                    self._occ = None
                cap = NIVEAUX[hab.niveau][2]
                if hab.pop > cap:
                    self.liberer(i, j, (hab.pop - cap) * FORCE_NIVEAU[hab.niveau], hab.camp)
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
                if hab is not None and self.hostile(hab.camp, camp):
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
        pas = VITESSE_FIDELE * (ACCEL_ARMAGEDDON if f.mode == "armageddon" else 1) * dt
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

    def chemin(self, depart, but, limite=6000):
        """Itinéraire à pied (sans eau ni marais) entre deux cases, ou None. Pas de coin coupé au ras de l'eau."""
        from collections import deque
        if depart == but:
            return []
        libre = lambda a, b: 0 <= a < N and 0 <= b < N and not self.eau(a, b) and (a, b) not in self.marais
        prec = {depart: None}
        file = deque([depart])
        while file and len(prec) < limite:
            c = file.popleft()
            if c == but:
                break
            i, j = c
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                n = (i + di, j + dj)
                if n in prec or not (libre(*n) or n == but):
                    continue
                if di and dj and not (libre(i + di, j) and libre(i, j + dj)):
                    continue
                prec[n] = c
                file.append(n)
        if but not in prec:
            return None
        out = []
        c = but
        while c != depart:
            out.append(c)
            c = prec[c]
        return out[::-1]

    def ennemi_le_plus_proche(self, camp, x, y):
        best, bd = None, 1e9
        for hab in self.habitations.values():
            if self.hostile(hab.camp, camp):
                d = (hab.i + .5 - x) ** 2 + (hab.j + .5 - y) ** 2
                if d < bd:
                    best, bd = hab, d
        return best

    def charge(self, f, hab):
        """Le chevalier ne prend pas les habitations : il les rase."""
        defense = hab.force()
        if f.pop > defense:
            f.pop -= max(1, defense // 2)
            del self.habitations[(hab.i, hab.j)]
            self._occ = None
            self.effets.append(("ruine", hab.i + .5, hab.j + .5, hab.camp))
            self.effets.append(("combat", hab.i + .5, hab.j + .5, -1))
            self.noter(f.camp, "rase")
            if hab.niveau >= 2:
                self.evenements.append((hab.camp, "Le chevalier ennemi a rasé une de vos habitations !"))
            f.assaut, f.cible, f.chemin, f.pause = None, None, None, .5
            return True
        hab.pop = max(1, hab.pop - math.ceil(f.pop / FORCE_NIVEAU[hab.niveau]))
        self.effets.append(("combat", hab.i + .5, hab.j + .5, -1))
        self.evenements.append((f.camp, "Votre chevalier est tombé"))
        return False

    def assaillir(self, f, hab):
        """Un fidèle entre dans une habitation ennemie."""
        defense = hab.force()
        if f.pop > defense:
            ancien = hab.camp
            hab.camp = f.camp
            hab.pop = gens(f.pop - defense, hab.niveau)
            hab.t = 0.0
            self.effets.append(("prise", hab.i + .5, hab.j + .5, f.camp))
            self.noter(f.camp, "prise")
            if hab.niveau >= 2:                 # on n'annonce que les prises importantes
                nom = NIVEAUX[hab.niveau][0].lower()
                fem = nom == "maison"
                self.evenements.append((f.camp, f"Vous avez pris {'une' if fem else 'un'} {nom} ennemi{'e' if fem else ''} !"))
                self.evenements.append((ancien, f"Vous avez perdu {'une' if fem else 'un'} {nom} !"))
            cap = NIVEAUX[hab.niveau][2]
            if hab.pop > cap:
                self.liberer(hab.i, hab.j, (hab.pop - cap) * FORCE_NIVEAU[hab.niveau], hab.camp)
                hab.pop = cap
        else:
            hab.pop = max(1, hab.pop - math.ceil(f.pop / FORCE_NIVEAU[hab.niveau]))
            self.effets.append(("combat", hab.i + .5, hab.j + .5, f.camp))

    def rive(self, x, y, rayon=4):
        """Centre de la case de terre ferme la plus proche (pour un fidèle tombé à l'eau), ou None."""
        ci, cj = int(x), int(y)
        best, bd = None, 1e9
        for a in range(ci - rayon, ci + rayon + 1):
            for b in range(cj - rayon, cj + rayon + 1):
                if 0 <= a < N and 0 <= b < N and not self.eau(a, b) and (a, b) not in self.marais:
                    d = (a + .5 - x) ** 2 + (b + .5 - y) ** 2
                    if d < bd:
                        best, bd = (a + .5, b + .5), d
        return best

    def abri(self, f):
        """Demeure de son camp, la plus proche, qui a encore de la place pour ce fidèle."""
        best, bd = None, RAYON_REFUGE ** 2
        for hab in self.habitations.values():
            if hab.camp != f.camp or hab.pop >= NIVEAUX[hab.niveau][2]:
                continue
            cx, cy = hab.centre()
            d = (cx - f.x) ** 2 + (cy - f.y) ** 2
            if d < bd:
                best, bd = hab, d
        return best

    def entrer(self, f, hab):
        """Un fidèle épuisé rentre dans une demeure de son camp : sa force s'y ajoute (le surplus ressort, reposé)."""
        cap = NIVEAUX[hab.niveau][2]
        g = gens(f.pop, hab.niveau)
        place = cap - hab.pop
        hab.pop += min(g, place)
        self.effets.append(("rallie", f.x, f.y, f.camp))
        if g > place:
            reste = f.pop - place * FORCE_NIVEAU[hab.niveau]
            if reste > 0:
                f.pop, f.vie, f.mode, f.assaut, f.cible, f.pause = reste, 1.0, "libre", None, None, .5
                return True
        return False

    def maj_fidele(self, f, dt):
        ci, cj = int(f.x), int(f.y)
        if (ci, cj) in self.marais:             # le marécage engloutit... puis cette case se referme
            self.noyes[f.camp] += f.pop
            self.effets.append(("englouti", f.x, f.y, f.camp))
            self.marais.discard((ci, cj))
            self.marquer_case(ci, cj)
            self.champ = None
            self.version += 1
            return False
        if self.eau(ci, cj):                    # tombé à l'eau : il nage vers la rive, sa vie fond vite
            f.vie -= USURE_EAU * dt
            if f.vie <= 0:
                self.noyes[f.camp] += f.pop
                self.effets.append(("noyade", f.x, f.y, f.camp))
                return False
            f.duel, f.pause, f.chemin = None, 0.0, None
            r = self.rive(f.x, f.y)
            if r is not None:
                dx, dy = r[0] - f.x, r[1] - f.y
                d = math.hypot(dx, dy) or 1
                pas = min(d, VITESSE_FIDELE * .6 * dt)
                f.x, f.y = f.x + dx / d * pas, f.y + dy / d * pas
            f.cible = None
            return True
        usure = 0.0 if f.mode in ("chevalier", "garde") else USURE_DEHORS     # hors d'une demeure, on s'use
        if f.mode == "armageddon":
            # pendant la bataille finale, seul s'use celui qu'aucun chemin ne mène à l'arène
            # (sinon la partie ne pourrait jamais finir) : il s'épuise aussi vite qu'à la nage
            usure = USURE_EAU if self.champ is not None and (ci, cj) not in self.champ else 0.0
        if usure:
            f.vie -= usure * dt
            if f.vie <= 0:
                self.noyes[f.camp] += f.pop
                self.effets.append(("epuise", f.x, f.y, f.camp))
                return False
        if f.duel is not None:                  # en plein combat : on ne bouge pas
            return True
        if f.pause > 0:
            f.pause -= dt
            return True
        if f.vie < SEUIL_REFUGE and f.mode not in ("chevalier", "garde", "armageddon", "refuge", "rejoindre"):
            if f.mode != "libre":               # épuisé : il renonce au drapeau ou à l'assaut
                f.mode, f.assaut, f.cible = "libre", None, None
            if not self.constructible(ci, cj):  # pas le choix : il rentre dans une demeure de son camp
                hab = self.abri(f)
                if hab is not None:
                    f.mode, f.assaut, f.chemin = "refuge", (hab.i, hab.j), None
        # comportement selon le mode
        r = self.rassemblement[f.camp]
        if r is not None and f.mode in ("libre", "appel", "assaut", "refuge"):
            f.mode, f.cible, f.assaut = "rejoindre", None, None     # tant que le sort dure, tous y vont
        if f.mode == "garde":
            if r is None or r[3] != f.id:
                f.mode, f.cible = "chevalier", None
            else:
                f.pause = .3                # il attend, l'épée plantée au point de rassemblement
                return True
        if f.mode == "rejoindre":
            if r is None:
                f.mode, f.cible = "libre", None
            else:
                ch = self.chevalier_de(f.camp)
                bx, by = (ch.x, ch.y) if ch else (r[0], r[1])
                if math.hypot(bx - f.x, by - f.y) < .6:
                    if ch is None:          # le premier arrivé devient le chevalier
                        f.mode, f.cible, f.vie = "garde", None, 1.0
                        r[3] = f.id
                        self.effets.append(("prise", f.x, f.y, f.camp))
                        return True
                    ch.pop += f.pop
                    self.effets.append(("rallie", f.x, f.y, f.camp))
                    return False
                f.cible = (bx, by)
                self.avancer(f, dt)
                if f.cible is None:         # bloqué par l'eau : il patiente
                    f.pause = .8
                return True
        if f.mode == "appel":
            r = self.ralliement[f.camp]
            if r is None:
                f.mode, f.cible = "libre", None
            else:
                f.cible = (r[0], r[1])
        elif f.mode == "assaut":
            hab = self.habitations.get(f.assaut)
            if hab is None or not self.hostile(hab.camp, f.camp):
                f.mode, f.cible, f.assaut = "libre", None, None
            else:
                f.cible = (hab.i + .5, hab.j + .5)
        elif f.mode == "refuge":
            hab = self.habitations.get(f.assaut)
            if hab is None or hab.camp != f.camp or hab.pop >= NIVEAUX[hab.niveau][2]:
                f.mode, f.cible, f.assaut = "libre", None, None
            else:
                f.cible = hab.centre()
        elif f.mode == "armageddon":
            if f.cible is None or self.rng.random() < .06:     # on réajuste sa route de temps en temps
                f.cible = self.vers_arene(f)
            if f.cible is not None and self.avancer(f, dt):
                f.cible = None
            return True
        elif f.mode == "chevalier":
            hab = self.habitations.get(f.assaut) if f.assaut else None
            if hab is None or not self.hostile(hab.camp, f.camp) or f.chemin is None:
                f.chemin = None
                ici = (int(f.x), int(f.y))
                # la plus proche des habitations ennemies qu'on peut atteindre à pied
                for cand in sorted((h for h in self.habitations.values() if self.hostile(h.camp, f.camp)),
                                   key=lambda h: (h.i - f.x) ** 2 + (h.j - f.y) ** 2)[:6]:
                    ch = self.chemin(ici, (cand.i, cand.j))
                    if ch is not None:
                        hab, f.chemin, f.assaut = cand, ch, (cand.i, cand.j)
                        break
                if f.chemin is None:
                    f.assaut, f.cible = None, None
                    f.pause = 2.0           # pas de passage : il attend un pont
                    return True
            if f.chemin:
                a, b = f.chemin[0]
                f.cible = (a + .5, b + .5)
            else:
                f.cible = (hab.i + .5, hab.j + .5)
        if f.cible is None and f.pop > ARMEE and self.ncamps > 1:
            # une armée (groupe très fort) ne s'installe pas : elle part conquérir
            cible = self.ennemi_proche(f.camp, f.x, f.y, 20)
            if cible is not None:
                f.mode, f.assaut = "assaut", (cible.i, cible.j)
                f.cible = (cible.i + .5, cible.j + .5)
        if f.cible is None:
            cible = self.ennemi_proche(f.camp, f.x, f.y, 4)
            if cible is not None and (f.pop >= cible.force() or f.pop >= 6 or not self.place_libre(ci, cj, 3)):
                f.mode, f.assaut = "assaut", (cible.i, cible.j)
                f.cible = (cible.i + .5, cible.j + .5)
        if f.cible is None:
            if self.constructible(ci, cj):
                hab = Habitation(ci, cj, 1, f.camp)
                hab.niveau = self.niveau_pour(ci, cj)
                hab.pop = gens(f.pop, hab.niveau)    # la force se conserve : force = habitants × force de la demeure
                self.habitations[(ci, cj)] = hab
                self._occ = None
                self.effets.append(("construction", ci + .5, cj + .5, f.camp))
                self.verifier_habitations((ci - 5, cj - 5, ci + 5, cj + 5))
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
        if f.mode == "chevalier":
            hab = self.habitations.get(f.assaut) if f.assaut else None
            if hab is not None and self.hostile(hab.camp, f.camp) and math.hypot(hab.i + .5 - f.x, hab.j + .5 - f.y) < .55:
                return self.charge(f, hab)
            if arrive and f.chemin:
                f.chemin.pop(0)
                f.cible = None
            elif f.cible is None:           # bloqué (le terrain a changé) : nouvel itinéraire
                f.chemin = None
        elif f.mode == "assaut":
            hab = self.habitations.get(f.assaut)
            if hab is not None and self.hostile(hab.camp, f.camp) and math.hypot(hab.i + .5 - f.x, hab.j + .5 - f.y) < .55:
                self.assaillir(f, hab)
                return False
        elif f.mode == "refuge":
            hab = self.habitations.get(f.assaut)
            if hab is not None and hab.camp == f.camp:
                cx, cy = hab.centre()
                if math.hypot(cx - f.x, cy - f.y) < .55 + .5 * (COTE_EMPRISE[hab.niveau] - 1):
                    return self.entrer(f, hab)
            if f.cible is None:             # bloqué : il cherchera une autre demeure
                f.mode, f.assaut = "libre", None
        elif f.mode == "appel":
            if arrive:
                f.pause = .4
                proche = self.ennemi_proche(f.camp, f.x, f.y, 8)
                if proche is None and f.pop > ARMEE:
                    proche = self.ennemi_proche(f.camp, f.x, f.y, 20)
                if proche is not None:      # drapeau planté près de l'ennemi : à l'assaut !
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
            f.t_coup = self.rng.uniform(.28, .42) / (ACCEL_ARMAGEDDON if self.armageddon else 1)
            # corps à corps : chaque coup coûte des forces AUX DEUX combattants ; le vainqueur garde
            # à peu près la différence (40 contre 10 : il en reste ~30). Un peu de hasard en plus.
            degats = max(1, min(f.pop, g.pop) // 3)
            f.pop = max(0, f.pop - degats)
            g.pop = max(0, g.pop - degats)
            if self.rng.random() < .5 and f.pop and g.pop:
                chanceux = f if self.rng.random() < .5 else g
                autre = g if chanceux is f else f
                autre.pop = max(0, autre.pop - 1)
            self.effets.append(("coup", (f.x + g.x) / 2, (f.y + g.y) / 2, -1))
            if f.pop <= 0 and g.pop <= 0:
                self.effets.append(("combat", f.x, f.y, -1))
                continue
            touche = f if f.pop <= 0 else g if g.pop <= 0 else None
            if touche is not None:
                gagnant = g if touche is f else f
                gagnant.duel = None
                gagnant.pause = .4
                gagnant.cible = None
                self.effets.append(("combat", touche.x, touche.y, -1))
        # 2. nouvelles rencontres et regroupements (dix fois par seconde suffisent)
        self.t_rencontre -= dt
        if self.t_rencontre <= 0:
            self.t_rencontre = .1
            self.rencontres()
        if any(f.pop <= 0 for f in self.fideles):
            self.fideles = [f for f in self.fideles if f.pop > 0]

    def rencontres(self):
        grille = {}
        for f in self.fideles:
            if f.pop > 0:
                grille.setdefault((int(f.x), int(f.y)), []).append(f)
        for f in self.fideles:
            if f.pop <= 0 or f.duel is not None:      # déjà en duel : ni rencontre ni regroupement
                continue
            ci, cj = int(f.x), int(f.y)
            for a in (ci - 1, ci, ci + 1):
                for b in (cj - 1, cj, cj + 1):
                    for g in grille.get((a, b), ()):
                        if g is f or g.pop <= 0 or f.pop <= 0:
                            continue
                        d = abs(g.x - f.x) + abs(g.y - f.y)
                        if self.hostile(g.camp, f.camp) and d < .7 and f.duel is None and g.duel is None:
                            f.duel, g.duel = g.id, f.id
                            f.t_coup = g.t_coup = .35
                            f.cible = g.cible = None
                        elif (g.camp == f.camp and d < .35 and f.mode == g.mode == "appel"
                              and f.duel is None and g.duel is None and f.pause > 0 and g.pause > 0):
                            f.vie = (f.vie * f.pop + g.vie * g.pop) / (f.pop + g.pop)
                            f.pop += g.pop
                            g.pop = 0

    def maj(self, dt):
        self.temps += dt
        self._occ = None
        self.rng.shuffle(self.fideles)          # aucun camp n'agit toujours en premier (équité)
        self.fideles = [f for f in self.fideles if self.maj_fidele(f, dt)]
        if self.ncamps > 1:
            self.melees(dt)
        nb = [0] * MAX_CAMPS
        for f in self.fideles:
            nb[f.camp] += 1
        for (i, j), hab in list(self.habitations.items()):
            cap = NIVEAUX[hab.niveau][2]
            hab.t += dt
            delai = CROISSANCE_NIVEAU[hab.niveau]
            if hab.t >= delai:
                hab.t -= delai
                if hab.pop < cap:
                    hab.pop += 1
                # pleine : la moitié part fonder ailleurs (ou combattre un voisin ennemi)
                if hab.pop >= cap and nb[hab.camp] < self.max_fideles and (
                        self.place_libre(i, j) or self.ennemi_proche(hab.camp, i + .5, j + .5, 8)):
                    partants = max(1, cap // 2)
                    hab.pop -= partants
                    nb[hab.camp] += 1
                    self.liberer(i, j, partants * FORCE_NIVEAU[hab.niveau], hab.camp)
            self.foi[hab.camp] += hab.pop * FOI_PAR_HABITANT * dt
        for c in range(MAX_CAMPS):
            r = self.ralliement[c]
            if r is not None:
                r[2] -= dt
                if r[2] <= 0:
                    self.ralliement[c] = None
            r = self.rassemblement[c]
            if r is not None:
                r[2] -= dt
                if r[2] <= 0:
                    self.fin_rassemblement(c)
        self.t_influence -= dt
        if self.t_influence <= 0:
            self.t_influence = .25
            self.calculer_influence()
        if self.ncamps > 1 and self.gagnant is None:
            self.t_hist -= dt
            if self.t_hist <= 0:
                self.t_hist = 5.0
                self.noter_historique()
        if self.armageddon and self.gagnant is None and self.ncamps > 1:
            self.t_armageddon += dt
            if self.t_armageddon >= DUREE_ARMAGEDDON:
                self.fin_armageddon()
        if self.ncamps > 1 and self.gagnant is None and self.temps > 2:
            for c in range(self.ncamps):
                if c not in self.elimines and self.stats(c)[0] == 0:
                    self.elimines.add(c)
                    self.noter(c, "elimine")
                    self.evenements.append((-1, f"Le peuple {CAMPS[c][0].lower()} a disparu"))
                    self.ralliement[c] = self.rassemblement[c] = None
            vivants = [c for c in range(self.ncamps) if c not in self.elimines]
            if len({self.equipe[c] for c in vivants}) <= 1:      # un seul peuple, ou une seule équipe
                self.gagnant = vivants[0] if vivants else 0
                self.noter_historique()

    def fin_armageddon(self):
        """La bataille finale a assez duré : le camp (ou l'équipe) le plus fort l'emporte, la terre engloutit les autres."""
        forces = {}
        for c in range(self.ncamps):
            if c not in self.elimines:
                forces[self.equipe[c]] = forces.get(self.equipe[c], 0) + self.stats(c)[0]
        if not forces:
            return
        meilleur = max(forces.values())
        vainqueur = self.rng.choice([e for e, v in forces.items() if v == meilleur])
        for f in self.fideles:
            if self.equipe[f.camp] != vainqueur:
                self.noyes[f.camp] += f.pop
                self.effets.append(("englouti", f.x, f.y, f.camp))
        self.fideles = [f for f in self.fideles if self.equipe[f.camp] == vainqueur]
        self.evenements.append((-1, "La terre engloutit les plus faibles : la bataille finale est jouée"))

    def stats(self, camp):
        """(force totale du peuple, nombre d'habitations, groupes en route)."""
        force = sum(h.force() for h in self.habitations.values() if h.camp == camp)
        nh = sum(1 for h in self.habitations.values() if h.camp == camp)
        fid = [f for f in self.fideles if f.camp == camp]
        return force + sum(f.pop for f in fid), nh, len(fid)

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
            "ras": [None if r is None else [round(r[0], 2), round(r[1], 2), round(r[2], 1), r[3]] for r in self.rassemblement],
            "hab": [[h.i, h.j, h.pop, h.niveau, h.camp] for h in self.habitations.values()],
            "fid": [[f.id, round(f.x, 3), round(f.y, 3), f.pop, f.camp, CODES_MODE[f.mode], f.duel is not None, round(f.vie, 2)]
                    for f in self.fideles],
            "mar": [a * N + b for (a, b) in self.marais],
            "nc": self.ncamps,
            "elim": sorted(self.elimines),
            "eq": self.equipe[:self.ncamps],
            "tps": round(self.temps, 1),
            "inf": self.limite_influence,
            "arm": self.armageddon,
            "tarm": round(self.t_armageddon, 1),
        }
        if avec_relief:
            d["h"] = "".join(chr(48 + v) for ligne in self.h for v in ligne)
            d["v"] = self.version
        return d

    def charger_etat(self, d):
        """Côté client : remplace l'état local par celui reçu de l'hôte."""
        self.foi = ([float(v) for v in d["foi"]] + [0.0] * MAX_CAMPS)[:MAX_CAMPS]
        self.noyes = ([int(v) for v in d["noy"]] + [0] * MAX_CAMPS)[:MAX_CAMPS]
        self.gagnant = d["gag"]
        nc = int(clamp(int(d["nc"]), 1, MAX_CAMPS))
        if nc != self.ncamps:
            self.ncamps, self.iles = nc, iles(nc)
            self.departs = self.iles[:nc]
        self.elimines = {int(c) for c in d.get("elim", []) if 0 <= int(c) < MAX_CAMPS}
        eq = [int(v) for v in d.get("eq", [])][:MAX_CAMPS]
        self.equipe = eq + list(range(len(eq), MAX_CAMPS)) if len(eq) == nc else list(range(MAX_CAMPS))
        self.temps = float(d.get("tps", self.temps))
        self.limite_influence = bool(d["inf"])
        self.armageddon = bool(d.get("arm"))
        self.t_armageddon = float(d.get("tarm", 0.0))
        self.ralliement = ([None if r is None else list(r) for r in d["ral"]] + [None] * MAX_CAMPS)[:MAX_CAMPS]
        self.rassemblement = ([None if r is None else list(r) for r in d.get("ras", [])] + [None] * MAX_CAMPS)[:MAX_CAMPS]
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
        self._occ = None
        for i, j, pop, niv, camp in d["hab"]:
            hab = Habitation(int(i), int(j), int(pop), int(clamp(int(camp), 0, MAX_CAMPS - 1)))
            hab.niveau = int(clamp(niv, 0, len(NIVEAUX) - 1))
            self.habitations[(hab.i, hab.j)] = hab
        self.fideles = []
        marais = {(int(v) // N, int(v) % N) for v in d.get("mar", [])}
        if marais != self.marais:
            for c in marais ^ self.marais:
                self.marquer_case(*c)
            self.marais = marais
            self.version += 1
        modes = {v: k for k, v in CODES_MODE.items()}
        for k, x, y, p, c, a, duel, *reste in d["fid"]:
            f = Fidele(int(k), float(x), float(y), int(p), int(clamp(int(c), 0, MAX_CAMPS - 1)), modes.get(str(a)[:1], "libre"))
            f.duel = -1 if duel else None
            f.vie = clamp(float(reste[0]), 0, 1) if reste else 1.0
            self.fideles.append(f)
        self.calculer_influence()
