"""Terra Divina — un « god game » original (prototype).

Modelez une île : vos fidèles bâtissent sur les terrains plats, leur nombre
nourrit votre foi, et la foi alimente vos pouvoirs. Face à vous, un dieu rival
(l'ordinateur, ou un second joueur sur le réseau local).

Lancement : python terra_divina.py
Tests sans écran : python terra_divina.py --test DOSSIER

Copyright (C) 2026 Leteint — écrit par Claude (Anthropic).
Logiciel libre : GNU GPL version 3 ou ultérieure (voir le fichier LICENSE).
"""
import os
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)


def test_sans_ecran(dossier):
    """Simule des parties sans fenêtre et enregistre des captures d'écran dans `dossier`."""
    import time
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    import pygame
    pygame.init()
    from terra.regles import W, H, N, DEPARTS
    from terra.jeu import Application, Partie, Menu
    from terra.ia import IA
    from terra.rendu import iso
    from terra import reseau
    os.makedirs(dossier, exist_ok=True)
    ecran = pygame.display.set_mode((W, H))
    app = Application(ecran)
    app.defilement_bord = False         # sans écran, la souris virtuelle reste dans un coin

    def capture(nom, scene, secondes=0.0):
        for _ in range(int(secondes * 60)):
            scene.maj(1 / 60)
        scene.dessiner(ecran)
        pygame.image.save(ecran, os.path.join(dossier, nom + ".png"))

    capture("1_menu", app.scene, 2)
    # partie solo : un deuxième ordinateur joue les bleus à notre place
    p = Partie(app, "solo", "normal")
    p.ias.append(IA(p.monde, 0, "normal"))
    capture("2_debut", p, 3)
    t0 = time.perf_counter()
    capture("3_milieu", p, 240)
    print(f"4 min simulées en {time.perf_counter() - t0:.1f} s")
    p.cam.zoomer(2.2)
    capture("4_zoom", p, .5)
    p.cam.zoomer(.3)
    capture("5_dezoom", p, .5)
    p.cam.zoomer(1 / p.cam.zoom)
    p.monde.gagnant = 0
    capture("6_victoire", p, 2)
    print("bleus", p.monde.stats(0), "rouges", p.monde.stats(1))
    # réseau en boucle locale : un hôte et un client dans le même programme
    hote = reseau.Hote("Test", port=47891, annoncer=False)
    conn_c, _ = reseau.rejoindre("127.0.0.1", 47891)
    time.sleep(.3)
    ph = Partie(app, "hote", connexion=hote.connexion, hote=hote)
    pc = Partie(app, "client", connexion=conn_c)
    cible = None
    for k in range(60 * 8):
        ph.maj(1 / 60)
        pc.maj(1 / 60)
        if k == 60 * 3:
            m = ph.monde
            cible = next((i, j) for i in range(1, N) for j in range(1, N) if m.peut_agir(1, i, j) and m.planifier(i, j, 1))
            avant = m.h[cible[0]][cible[1]]
            pc.executer("agir", cible[0], cible[1], 1)
        time.sleep(1 / 240)
    print(f"réseau : sommet {cible} {avant} -> hôte {ph.monde.h[cible[0]][cible[1]]}, client {pc.monde.h[cible[0]][cible[1]]} ;",
          "relief identique" if ph.monde.h == pc.monde.h else "RELIEF DIFFÉRENT",
          f"; fidèles hôte/client {len(ph.monde.fideles)}/{len(pc.monde.fideles)}")
    capture("7_client_reseau", pc)
    conn_c.fermer()
    for _ in range(30):
        ph.maj(1 / 60)
        time.sleep(1 / 120)
    print("après départ du client, l'hôte passe en mode :", ph.mode)
    hote.fermer()
    # jeu au clavier
    p = Partie(app, "solo", "facile")
    for _ in range(60 * 3):
        p.maj(1 / 60)
    touche = lambda k: p.evenement(pygame.event.Event(pygame.KEYDOWN, key=k, scancode=0, mod=0, unicode=""))
    depart = p.kc
    for k in (pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_UP):
        touche(k)
    i, j = p.kc
    h0, foi0 = p.monde.h[i][j], p.monde.foi[0]
    touche(pygame.K_e)
    print(f"clavier : curseur {depart} -> {p.kc}, E : altitude {h0} -> {p.monde.h[i][j]}, foi {foi0:.0f} -> {p.monde.foi[0]:.0f}")
    p.monde.h[i + 1][j] = max(0, p.monde.h[i][j] - 1)
    p.monde.foi[0] = 80
    touche(pygame.K_r)
    voisins = [p.monde.h[a][b] for a in range(i - 1, i + 2) for b in range(j - 1, j + 2)]
    hors = sum(not p.monde.peut_agir(0, a, b) for a in range(i - 1, i + 2) for b in range(j - 1, j + 2))
    print(f"R (aplanir) autour de {p.kc} : altitudes {voisins} ({hors} sommets hors territoire)")
    touche(pygame.K_TAB)
    print("Tab : curseur sur", p.kc, "habitation" if (p.kc in p.monde.habitations) else "?")
    touche(pygame.K_n)
    graine = p.monde.h
    for _ in range(10):
        p.maj(1 / 60)
    print("N une fois : même île" if p.monde.h is graine else "N une fois : ÎLE CHANGÉE")
    capture("8_clavier", p)
    # musique
    mus = app.musique
    for _ in range(100):
        if mus.prete or not mus.ok:
            break
        time.sleep(.1)
    print(f"musique : mélangeur {'ok' if mus.ok else 'absent'}, sons prêts {mus.prete}, {len(mus.sons)} sons")
    if mus.prete:
        for _ in range(60 * 7):
            mus.maj(1 / 60)
            time.sleep(1 / 60)
        print("   7 s jouées, demi-temps", mus.demi, "canaux de nappe", len(mus.nappe))
    # mesure de fluidité
    p = Partie(app, "solo", "normal")
    p.ias.append(IA(p.monde, 0, "normal"))
    for _ in range(60 * 120):
        p.ias[0].maj(1 / 60), p.ias[1].maj(1 / 60), p.monde.maj(1 / 60)
    for z in (.72, 1.0, 2.0, 3.0):
        p.cam.zoom = z
        p.cam.centrer(*iso(N / 2, N / 2, 3))
        t0 = time.perf_counter()
        for _ in range(60):
            p.maj(1 / 60)
            p.dessiner(ecran)
        print(f"zoom {z:.1f} : {(time.perf_counter() - t0) / 60 * 1000:.1f} ms par image (simulation + dessin)")


def main():
    if "--test" in sys.argv:
        k = sys.argv.index("--test")
        test_sans_ecran(sys.argv[k + 1] if len(sys.argv) > k + 1 else os.path.join(DOSSIER, "captures"))
        return
    from terra.jeu import Application
    Application().boucle()


if __name__ == "__main__":
    main()
