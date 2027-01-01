"""Documentation du jeu, consultable depuis le menu : une page par sujet, dans la langue choisie.

Chaque page : (titre, texte, illustration). Dans le texte, une ligne vide sépare les paragraphes et
une ligne qui commence par « • » est une puce. Illustrations : "demeures", "pouvoirs_a" (pouvoirs 1 à 4),
"pouvoirs_b" (5 à 8), "touches" (les touches réglées par le joueur) ou None."""
import importlib

import pygame

from .langues import langue, tr
from .regles import W, H, POUVOIRS, NIVEAUX, FORCE_NIVEAU, COTE_EMPRISE
from .rendu import police, sprite_habitation
from .interface import panneau, texte, titre_dore, icone_pouvoir, OR, OR_SOMBRE, TEXTE, GRIS

PAGES_FR = [
    ("Documentation",
     "Terra Divina est un jeu de dieux. Vous ne commandez pas vos fidèles : vous façonnez la terre pour eux, "
     "et ils bâtissent, grandissent, partent conquérir. Votre puissance, la foi, vient de leur nombre.\n\n"
     "Choisissez un chapitre, ou parcourez les pages avec ← et → (ou les boutons en bas).",
     None),
    ("Le but du jeu",
     "Chaque peuple commence sur son île, avec une poignée de fidèles. Faites disparaître les peuples adverses : "
     "un peuple qui n'a plus ni demeure ni fidèle est éliminé, le dernier en vie l'emporte.\n\n"
     "• Aplanissez la terre : sur un grand terrain plat, vos fidèles bâtissent de plus grandes demeures.\n"
     "• Plus vous avez d'habitants, plus vous gagnez de foi, et plus vos pouvoirs sont nombreux.\n"
     "• Les îles sont séparées par la mer : élevez la terre dans l'eau pour jeter un pont vers l'ennemi.\n"
     "• Une demeure pleine fait sortir la moitié de ses habitants : ils vont bâtir plus loin, "
     "ou attaquer une demeure ennemie proche.\n\n"
     "La barre en haut de l'écran montre la force de chaque peuple : la somme, pour toutes ses demeures et tous "
     "ses fidèles en route, des habitants multipliés par la force de leur demeure.",
     None),
    ("Modeler la terre",
     "Le premier pouvoir, toujours disponible, coûte 1 point de foi par sommet déplacé.\n\n"
     "• Élever un sommet monte la terre (dans la mer : elle émerge).\n"
     "• Abaisser un sommet la descend (jusqu'à la noyer).\n\n"
     "Vous n'agissez que sur votre territoire : la zone autour de vos demeures et de vos fidèles, "
     "bordée de pointillés (touche T pour l'afficher ou le cacher). Les pentes restent douces : "
     "un sommet ne dépasse jamais ses voisins de plus d'un niveau, la terre suit.\n\n"
     "Attention : une demeure dont le sol n'est plus plat tombe en ruine, et ses habitants en sortent.",
     None),
    ("Les demeures et la force",
     "La taille d'une demeure dépend du terrain plat et libre autour d'elle. Plus elle est grande, "
     "plus ses habitants sont forts, mais plus ils naissent lentement.\n\n"
     "• La force d'une demeure = ses habitants × la force d'un habitant.\n"
     "• Un groupe de fidèles plus fort qu'une demeure ennemie la prend ; sinon il l'affaiblit.\n"
     "• Une demeure qui s'agrandit absorbe les petites demeures de son camp qui la gênent.\n"
     "• Maisons et manoirs occupent 2×2 cases, le château 3×3.",
     "demeures"),
    ("Les fidèles",
     "Les fidèles qui sortent d'une demeure forment des groupes : leur force est celle des habitants qui les "
     "composent. Selon leur force, on les voit vagabonds, paysans, miliciens, chevaliers ou princes.\n\n"
     "• Hors d'une demeure, un fidèle s'use : sa petite barre de vie se vide en 80 secondes.\n"
     "• Il ne se laisse pas mourir : presque épuisé, s'il ne peut pas bâtir, il rentre dans une demeure "
     "de son camp qui a de la place.\n"
     "• Tombé à l'eau, il nage vers la rive, mais sa vie fond en 5 secondes.\n"
     "• Deux groupes ennemis qui se croisent se battent en duel : chaque coup coûte aux deux, "
     "le plus fort garde à peu près la différence.\n"
     "• Un groupe très fort (plus de 120) ne bâtit plus : il part conquérir.",
     None),
    ("Les pouvoirs (1 à 4)",
     "Chaque pouvoir a un prix fixe en foi. La foi vient de vos habitants, un peu chaque seconde.\n\n"
     "• Modeler (1 par sommet) : élever, abaisser.\n"
     "• Séisme (150) : la terre tremble autour du point visé ; les demeures qui n'y sont plus à plat tombent en ruine.\n"
     "• Appel aux armes (40) : vous plantez un drapeau pour 30 secondes ; vos fidèles en route s'y rassemblent, "
     "fusionnent, puis attaquent les demeures ennemies proches.\n"
     "• Marécage (90) : sur un terrain plat, même chez l'ennemi. Il engloutit les demeures de la zone, "
     "puis chaque case de marais engloutit un groupe de fidèles et se referme.",
     "pouvoirs_a"),
    ("Les pouvoirs (5 à 8)",
     "• Montagne (200) : une montagne surgit autour du point visé, même hors de votre territoire ; "
     "tout ce qui y était plat est bouleversé.\n"
     "• Chevalier (120) : voir la page suivante.\n"
     "• Déluge (450) : les eaux montent, tout le relief descend d'un niveau, chez tout le monde. "
     "Les peuples qui vivent bas y perdent le plus.\n"
     "• Armageddon (800) : la bataille finale, voir plus loin.\n\n"
     "Au clavier, choisissez un pouvoir avec les chiffres 1 à 8, visez avec le curseur, lancez avec Entrée. "
     "À la souris ou au doigt, touchez son bouton en bas de l'écran puis le lieu visé.",
     "pouvoirs_b"),
    ("Le chevalier",
     "Lancez le sort sur votre territoire : il plante un point de rassemblement pour 45 secondes au plus.\n\n"
     "• Tant qu'il dure, vos fidèles en route y marchent et s'unissent en un seul chevalier, "
     "de plus en plus fort.\n"
     "• Relancez le sort (c'est gratuit) pour mettre fin au rassemblement : le chevalier part alors à "
     "l'attaque de l'ennemi. Le bouton du sort montre le temps qui reste.\n"
     "• Le chevalier ne prend pas les demeures : il les rase, l'une après l'autre, tant qu'il est plus fort "
     "qu'elles. Il cherche un chemin à pied : sans pont, il attend.\n"
     "• Il ne s'use pas. S'il tombe, vous en êtes averti.",
     None),
    ("L'Armageddon",
     "Le pouvoir le plus cher (800) met fin à la partie.\n\n"
     "• Il éclate aussitôt, au centre de la carte : une arène surgit de la mer, reliée à chaque île par une chaussée.\n"
     "• Toutes les demeures se vident : tous les habitants de tous les peuples marchent vers l'arène et s'y battent.\n"
     "• Plus personne ne peut lancer de pouvoir, pas même modeler la terre.\n"
     "• On y court et on y frappe trois fois plus vite. Un fidèle qu'aucun chemin ne mène à l'arène "
     "s'épuise en quelques secondes.\n"
     "• Au bout de 30 secondes au plus, le peuple (ou l'équipe) le plus fort l'emporte.\n\n"
     "C'est la force totale qui compte, pas la foi : lancez-le quand votre peuple est nettement plus fort.",
     None),
    ("Plusieurs peuples, équipes",
     "On joue de 2 à 4 peuples : bleus, rouges, verts et jaunes. À 2, deux îles face à face ; "
     "à 3 ou 4, quatre îles (à 3, l'une reste libre).\n\n"
     "• Chacun pour soi : un peuple éliminé regarde la suite, le dernier en vie gagne.\n"
     "• Deux contre deux (à 4) : les bleus et les verts, sur les deux îles d'un même côté, contre les rouges "
     "et les jaunes. Les alliés ne se combattent pas et ne se prennent pas leurs demeures ; leur chevalier "
     "et l'Armageddon ne visent que l'équipe adverse.\n"
     "• Les sorts de terrain (séisme, déluge, montagne) frappent tout le monde : ne noyez pas votre allié !\n"
     "• Une équipe gagne quand l'autre a disparu, même si l'un de ses peuples est tombé en route.\n\n"
     "Contre l'ordinateur, choisissez 1, 2 ou 3 rivaux, ou « Équipes » : les verts sont alors vos alliés.",
     None),
    ("Jouer en réseau local",
     "PC et téléphones Android jouent ensemble sur le même réseau (la même box ou le même Wi-Fi), "
     "sans Internet.\n\n"
     "• Héberger : vous jouez les bleus ; les autres appareils choisissent « Rejoindre une partie », "
     "la partie apparaît d'elle-même (sinon, saisissez l'adresse affichée par l'hôte).\n"
     "• Serveur : un PC fait tourner la partie sans y jouer, par exemple pour plusieurs téléphones.\n"
     "• Choisissez d'abord le nombre de peuples. La partie démarre quand toutes les places sont prises, "
     "ou plus tôt avec « Lancer la partie maintenant » : l'ordinateur prend les places libres.\n"
     "• Si un joueur s'en va, l'ordinateur prend sa place.\n"
     "• Tous les appareils doivent avoir la même version du jeu. Chacun garde sa propre langue.",
     None),
    ("Les commandes",
     "Souris : clic gauche pour élever, clic droit pour abaisser, molette pour le zoom, la vue défile quand "
     "la souris touche le bord de l'écran. Téléphone : un doigt applique l'outil choisi en bas (maintenir "
     "« Élever » retire de la terre), glisser déplace la vue, deux doigts zooment.\n\n"
     "Vos touches (à changer dans Paramètres → Touches du clavier) :",
     "touches"),
    ("Conseils",
     "• Au début, aplanissez autour de vos premières tentes : des huttes, puis des maisons, se peuplent plus vite.\n"
     "• Gardez de la foi de côté : un séisme bien placé sur les grandes demeures ennemies vaut mieux "
     "que dix petits remodelages.\n"
     "• Un pont étroit se défend bien : le chevalier et les drapeaux doivent y passer.\n"
     "• Le marécage est redoutable sur un terrain plat très peuplé, mais il ne dure pas.\n"
     "• Ne lancez pas l'Armageddon pour sortir d'une mauvaise passe : le plus fort gagne.\n"
     "• Le jeu va trop vite ? Paramètres → Rythme de la partie : des naissances plus lentes, ou tout le jeu plus lent.\n"
     "• Touche F1 en jeu : l'aide-mémoire des commandes. Échap : le menu.",
     None),
]

_pages = {}


def pages_documentation():
    code = langue()
    if code not in _pages:
        if code == "fr":
            _pages[code] = PAGES_FR
        else:
            try:
                _pages[code] = importlib.import_module(f".doc_{code}", __package__).PAGES
            except (ImportError, AttributeError):
                _pages[code] = PAGES_FR
    return _pages[code]


def couper(txt, taille, largeur, gras=False):
    """Coupe un paragraphe en lignes qui tiennent dans la largeur donnée (en pixels)."""
    p = police(taille, gras)
    lignes, ligne = [], ""
    for mot in txt.split(" "):
        essai = f"{ligne} {mot}" if ligne else mot
        if p.size(essai)[0] <= largeur or not ligne:
            ligne = essai
        else:
            lignes.append(ligne)
            ligne = mot
    if ligne:
        lignes.append(ligne)
    return lignes


def dessiner_corps(ecran, corps, x, y, largeur, taille=17, interligne=24):
    for para in corps.split("\n"):
        if not para.strip():
            y += interligne // 2
            continue
        puce = para.startswith("• ")
        retrait = 24 if puce else 0
        lignes = couper(para[2:] if puce else para, taille, largeur - retrait)
        for k, l in enumerate(lignes):
            if puce and k == 0:
                texte(ecran, "•", (x + 6, y), taille, OR, gras=True, ombre=False)
            texte(ecran, l, (x + retrait, y), taille, TEXTE, ombre=False)
            y += interligne
    return y


def dessiner_page(ecran, numero, param):
    pages = pages_documentation()
    numero = max(0, min(numero, len(pages) - 1))
    titre, corps, illus = pages[numero]
    r = pygame.Rect(W // 2 - 560, 24, 1120, H - 24 - 92)
    pygame.draw.rect(ecran, (16, 20, 34), r, border_radius=14)     # opaque : le texte se lit bien
    panneau(ecran, r, 255, OR_SOMBRE, 14)
    img = titre_dore(titre, 40)
    ecran.blit(img, (W // 2 - img.get_width() // 2, r.y + 10))
    if numero:
        texte(ecran, f"{numero} / {len(pages) - 1}", (r.right - 20, r.y + 18), 14, GRIS, droite=True, ombre=False)
    x, largeur = r.x + 40, r.w - 80
    y = r.y + 76
    if illus in ("pouvoirs_a", "pouvoirs_b"):
        debut = 0 if illus == "pouvoirs_a" else 4
        for k in range(4):
            cx = r.x + 160 + k * 265
            icone_pouvoir(ecran, debut + k, (cx, y + 26))
            nom, cout, _ = POUVOIRS[debut + k]
            texte(ecran, nom, (cx, y + 56), 15, OR, gras=True, centre=True, ombre=False)
            texte(ecran, tr("1 par sommet") if cout == 0 else str(cout), (cx, y + 76), 13, GRIS, centre=True, ombre=False)
        y += 108
    y = dessiner_corps(ecran, corps, x, y, largeur)
    if illus == "demeures":
        y += 14
        for k in range(len(NIVEAUX)):
            cx = r.x + 130 + k * 215
            spr = sprite_habitation(k, 0)
            boite = spr.get_bounding_rect()
            s = spr.subsurface(boite)
            if s.get_height() > 96:
                s = pygame.transform.smoothscale(s, (int(s.get_width() * 96 / s.get_height()), 96))
            ecran.blit(s, (cx - s.get_width() // 2, y + 100 - s.get_height()))
            nom, _, cap = NIVEAUX[k]
            texte(ecran, nom, (cx, y + 108), 16, OR, gras=True, centre=True, ombre=False)
            texte(ecran, tr("{n} habitants au plus", n=cap), (cx, y + 130), 13, TEXTE, centre=True, ombre=False)
            texte(ecran, tr("force {f} chacun", f=FORCE_NIVEAU[k]), (cx, y + 148), 13, TEXTE, centre=True, ombre=False)
            c = COTE_EMPRISE[k]
            texte(ecran, tr("{c}×{c} case", c=c) if c == 1 else tr("{c}×{c} cases", c=c), (cx, y + 166), 13, GRIS,
                  centre=True, ombre=False)
    elif illus == "touches":
        from .parametres import ACTIONS
        y += 8
        par_col = (len(ACTIONS) + 2) // 3
        for n, (act, lib, _) in enumerate(ACTIONS):
            col, lig = divmod(n, par_col)
            xx, yy = x + col * 350, y + lig * 22
            texte(ecran, lib, (xx, yy), 13, TEXTE, ombre=False)
            texte(ecran, param.nom(act), (xx + 330, yy), 13, OR, gras=True, droite=True, ombre=False)
