"""Réglages et constantes de Terra Divina."""

# ---------------------------------------------------------------- monde
N = 96                      # taille de la carte en cases
MAXH = 8                    # altitude maximale
TW, TH, HS = 32, 16, 8      # largeur / hauteur d'une case iso, hauteur d'un niveau (pixels)

# ---------------------------------------------------------------- écran
W, H = 1280, 720
FPS = 60
ZOOM_MIN, ZOOM_MAX = 0.6, 3.0

ORIGINE_X = N * TW // 2 + 4
ORIGINE_Y = MAXH * HS + 40
SURF_W = N * TW + 8
SURF_H = N * TH + MAXH * HS + 48

# ---------------------------------------------------------------- règles
COUT_CASE = 1.0             # foi dépensée par sommet déplacé
FOI_DEPART = 80.0
FOI_PAR_HABITANT = 0.015    # foi gagnée par habitant et par seconde
CROISSANCE = 3.0            # secondes pour gagner un habitant
VITESSE_FIDELE = 1.4        # cases par seconde
USURE_DEHORS = 1 / 80       # jauge de vie perdue par seconde hors d'une demeure (vide en 80 s)
USURE_EAU = 1 / 5           # ... et dans l'eau (vide en 5 s) : on nage vers la rive
SEUIL_REFUGE = .35          # sous ce seuil, un fidèle sans terrain où bâtir rentre dans une demeure de son camp
RAYON_REFUGE = 14           # distance (cases) jusqu'où il cherche une demeure qui l'accueille
MAX_FIDELES = 130           # fidèles en route au maximum, par camp

NIVEAUX = [  # (nom, surface plate minimale, capacité)
    ("Tente", 1, 3),
    ("Hutte", 5, 6),
    ("Maison", 10, 12),
    ("Manoir", 16, 24),
    ("Château", 22, 40),
]

# force d'un habitant selon sa demeure, et temps (s) pour qu'y naisse un habitant :
# les petites demeures se peuplent vite d'habitants faibles, les grandes lentement d'habitants forts
FORCE_NIVEAU = [1, 2, 3, 5, 8]
CROISSANCE_NIVEAU = [1.5, 2.5, 3.5, 5.0, 7.0]
FORCE_MAX = 40 * 8
# emprise au sol (côté du carré, en cases) : tente et hutte 1 case, maison et manoir 2×2, château 3×3
COTE_EMPRISE = [1, 1, 2, 2, 3]          # force d'un château plein (pour les jauges)

# pouvoirs divins : (nom, coût en foi, touche)
MODELER, SEISME, APPEL, MARAIS, MONTAGNE, CHEVALIER, DELUGE, ARMAGEDDON = range(8)
POUVOIRS = [
    ("Modeler la terre", 0, "1"),
    ("Séisme", 150, "2"),
    ("Appel aux armes", 40, "3"),
    ("Marécage", 90, "4"),
    ("Montagne", 200, "5"),
    ("Chevalier", 120, "6"),
    ("Déluge", 450, "7"),
    ("Armageddon", 800, "8"),
]
RAYON_MARAIS = 2            # rayon de la zone de marais (en cases)
RAYON_MONTAGNE = 3
HAUTEUR_MONTAGNE = 4        # niveaux ajoutés au sommet de la montagne
RAYON_SEISME = 3
DUREE_RASSEMBLEMENT = 45.0  # durée maximale du rassemblement du chevalier (on peut y mettre fin avant)
DUREE_ARMAGEDDON = 30.0     # au-delà, la bataille finale est tranchée : le camp le plus fort l'emporte
ACCEL_ARMAGEDDON = 3.0      # pendant la bataille finale, on court (et on frappe plus vite)
DUREE_APPEL = 30.0          # secondes pendant lesquelles le drapeau de ralliement reste planté

INFLUENCE_HAB = 4           # rayon d'action du dieu autour d'une habitation (+ son niveau)
INFLUENCE_FIDELE = 3        # ... et autour d'un fidèle en route

CAMPS = [  # (nom, couleur principale, couleur sombre, couleur de toit)
    ("Bleu", (66, 118, 236), (34, 60, 140), (70, 92, 150)),
    ("Rouge", (222, 64, 52), (120, 30, 26), (172, 62, 44)),
    ("Vert", (70, 178, 82), (30, 92, 40), (64, 128, 70)),
    ("Jaune", (236, 196, 56), (140, 104, 20), (184, 146, 52)),
]
MAX_CAMPS = len(CAMPS)
NOMS_PEUPLES = ["bleus", "rouges", "verts", "jaunes"]


def iles(ncamps):
    """Centres des îles (fraction de la carte) : 2 îles en duel, 4 îles de 3 à 4 peuples (à 3, une île reste libre)."""
    if ncamps <= 1:
        return [(.5, .5)]
    if ncamps == 2:
        return [(.28, .28), (.72, .72)]
    return [(.27, .27), (.73, .73), (.27, .73), (.73, .27)]


DEPARTS = iles(2)          # compatibilité : départs du duel


def equipes_de(ncamps, equipes):
    """N° d'équipe de chaque peuple. En équipes (à 4) : bleus + verts (îles de gauche) contre rouges + jaunes."""
    if equipes and ncamps == 4:
        return [0, 1, 0, 1]
    return list(range(MAX_CAMPS))

# ---------------------------------------------------------------- réseau local
PORT_TCP = 47810
PORT_UDP = 47811            # annonce des parties sur le réseau local
VERSION_PROTO = 8
CADENCE_RESEAU = 1 / 15     # l'hôte envoie l'état du monde 15 fois par seconde


def clamp(v, a, b):
    return a if v < a else b if v > b else v
