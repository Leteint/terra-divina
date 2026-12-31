# Terra Divina

Un « god game » original. On modèle une île, les fidèles bâtissent sur les terrains plats, et leur nombre nourrit la foi. La foi sert à agir : modeler la terre, provoquer un séisme ou lancer un appel aux armes. En face, un dieu rival : l'ordinateur, ou un second joueur sur le réseau local.

## Lancer le jeu

| Système | Comment |
|---|---|
| Linux (Mint…) | double-clic sur `lancer.sh`, ou `./lancer.sh` dans un terminal |
| Windows | installer Python 3 (python.org, cocher « Add to PATH »), puis double-clic sur `lancer.bat` |

Au premier lancement sur un PC, le lanceur installe `pygame-ce` dans un dossier `.venv` à côté du jeu. Il faut une connexion internet une seule fois, pour ce téléchargement. Ensuite, le jeu fonctionne hors ligne.

## Jouer à deux sur le réseau local

1. Copier le dossier du jeu sur les deux PC, sans le sous-dossier `.venv`.
2. PC 1 : **Partie en réseau local → Héberger une partie**. Ce joueur a les bleus.
3. PC 2 : **Partie en réseau local → Rejoindre une partie**. La partie de l'hôte apparaît d'elle-même dans la liste ; sinon, taper l'adresse IP affichée chez l'hôte. Ce joueur a les rouges.

Les deux PC doivent être sur le même réseau, la même box.

Ports utilisés :
- TCP 47810 pour la partie ;
- UDP 47811 pour que la partie apparaisse seule dans la liste.

Sous Windows, accepter la demande du pare-feu (« Autoriser l'accès », réseaux privés) la première fois. Si la partie n'apparaît pas seule dans la liste, taper l'adresse IP de l'hôte.

Avec Tailscale, on peut aussi jouer entre deux sites : il suffit de taper l'adresse 100.x de l'hôte. Dans ce cas, la partie n'apparaît pas seule dans la liste.

Si le second joueur se déconnecte, l'ordinateur prend sa place.

## Commandes

| Action | Touches |
|---|---|
| Jouer au clavier (sans souris) | flèches ou ZQSD : déplacer le curseur (Maj : plus vite) · E élever · A abaisser · R aplanir autour du curseur (maintenir pour répéter) · Tab : sauter d'une de vos habitations à l'autre · Entrée : lancer le pouvoir choisi |
| Jouer à la souris | clic gauche élever / clic droit abaisser (maintenir pour répéter) ; souris au bord de l'écran pour déplacer la vue ; clic sur la mini-carte |
| Pouvoirs | 1 modeler · 2 séisme (150 de foi) · 3 appel aux armes (40), ou clic sur les boutons en bas |
| Zoom | molette (centrée sur la souris), + / −, Origine = 100 % |
| Menu | ↑ ↓ puis Entrée, ou la souris |
| Divers | Espace pause · M musique · T territoire · G grille · F11 plein écran · F1 aide · N deux fois : nouvelle île · Échap menu |

La musique est composée par le jeu lui-même (nappes d'accords et harpe en ré mineur, mélodie improvisée à chaque partie) : aucun fichier audio.

## Règles en bref

- Les fidèles bâtissent sur une case plate. Plus la terrasse plate est grande, plus l'habitation grandit : tente, hutte, maison, manoir, puis château.
- Une habitation pleine envoie des colons fonder plus loin. Si un ennemi est proche, ils vont l'attaquer.
- Un groupe plus nombreux qu'une habitation ennemie la conquiert.
- L'apparence d'un fidèle dépend de sa force : vagabond, paysan, milicien, chevalier, prince. En le survolant (souris ou curseur clavier), on voit sa jauge de force.
- Deux fidèles ennemis qui se croisent se battent en duel, coup après coup : le plus fort a plus de chances de l'emporter.
- On ne peut modeler que sur son territoire : les pointillés autour de ses habitations et de ses fidèles.
- **Séisme** : la terre se déforme autour du point visé et les habitations touchées s'écroulent.
- **Appel aux armes** : on plante un drapeau. Les fidèles et la moitié des habitants s'y rassemblent. Si le drapeau est planté sur l'ennemi, ils l'attaquent.
- En duel, chaque peuple part de sa propre île, séparée de l'autre par un bras de mer : élever la terre dans la mer construit un pont. Les deux îles sont symétriques, donc équitables.
- La partie est gagnée quand le peuple adverse a disparu.

## Pour développer

- `terra/monde.py` : la simulation, sans affichage.
- `terra/ia.py` : le dieu adverse.
- `terra/musique.py` : la musique synthétisée.
- `terra/reseau.py` : le jeu en réseau local.
- `terra/rendu.py` : les graphismes, entièrement dessinés par le code.
- `terra/interface.py` : les éléments d'interface.
- `terra/jeu.py` : menus et parties.
- `terra/regles.py` : tous les réglages.

Test complet sans écran (captures, réseau en boucle locale, mesure de fluidité) :

```
./lancer.sh --test captures
```

Polices : DejaVu, libres de droits ; licence dans `terra/polices/`.
