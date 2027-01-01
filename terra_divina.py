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
    ph.monde.gagnant = 0                         # fin de partie : le client reçoit la rétrospective
    ph.monde.noter_historique()
    for _ in range(60):
        ph.maj(1 / 60)
        pc.maj(1 / 60)
        time.sleep(1 / 240)
    rc = pc.retro or {}
    print(f"rétrospective : hôte {len(ph.monde.historique)} points / {len(ph.monde.journal)} coups,",
          f"client {len(rc.get('hist', []))} points / {len(rc.get('jr', []))} coups")
    capture("7_client_fin", pc, 2)
    conn_c.fermer()
    for _ in range(30):
        ph.maj(1 / 60)
        time.sleep(1 / 120)
    print("après départ du client, l'hôte passe en mode :", ph.mode)
    hote.fermer()
    # serveur pour deux joueurs : deux clients, chacun son camp
    srv = reseau.Hote("Serveur test", port=47892, annoncer=False, places=2, serveur=True)
    ca, ra = reseau.rejoindre("127.0.0.1", 47892)
    cb, rb = reseau.rejoindre("127.0.0.1", 47892)
    time.sleep(.3)
    ps = Partie(app, "serveur", hote=srv)
    pa = Partie(app, "client", connexion=ca, camp=ra["camp"])
    pb = Partie(app, "client", connexion=cb, camp=rb["camp"])
    for k in range(60 * 6):
        for q in (ps, pa, pb):
            q.maj(1 / 60)
        if k == 60 * 2:
            m = ps.monde
            sa = next((i, j) for i in range(1, N) for j in range(1, N) if m.peut_agir(0, i, j) and m.planifier(i, j, 1))
            sb = next((i, j) for i in range(1, N) for j in range(1, N) if m.peut_agir(1, i, j) and m.planifier(i, j, 1))
            ha, hb = m.h[sa[0]][sa[1]], m.h[sb[0]][sb[1]]
            pa.executer("agir", *sa, 1)
            pb.executer("agir", *sb, 1)
        time.sleep(1 / 240)
    m = ps.monde
    print(f"serveur : camps {ra['camp']}/{rb['camp']}, bleu {ha}->{m.h[sa[0]][sa[1]]}, rouge {hb}->{m.h[sb[0]][sb[1]]},",
          "reliefs identiques" if m.h == pa.monde.h == pb.monde.h else "RELIEFS DIFFÉRENTS")
    ca.fermer()
    for _ in range(30):
        ps.maj(1 / 60)
        time.sleep(1 / 120)
    print("   le bleu part : ordinateur pour les camps", [ia.camp for ia in ps.ias], "· joueurs restants", [c for c, _ in ps.liens])
    capture("10_serveur", ps)
    srv.fermer()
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
    # Armageddon : la touche 8 le déclenche aussitôt, puis plus aucun pouvoir
    p.monde.foi[0] = 900
    p.evenement(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_8, scancode=pygame.KSCAN_8, mod=0, unicode="8"))
    i, j = p.kc
    h0 = p.monde.h[i][j]
    touche(pygame.K_e)
    print(f"touche 8 : Armageddon {'lancé' if p.monde.armageddon else 'NON LANCÉ'}, outil {p.outil},",
          f"foi {p.monde.foi[0]:.0f}, E ensuite : altitude {h0} -> {p.monde.h[i][j]}")
    # jeu au doigt (comme sur un téléphone)
    app.tactile = True
    p = Partie(app, "solo", "facile")
    for _ in range(60):
        p.maj(1 / 60)
    F = pygame.event.Event
    def doigt(typ, fid, x, y):
        p.evenement(F(typ, finger_id=fid, x=x / W, y=y / H, dx=0, dy=0, touch_id=0, pressure=1))
    m = p.monde
    cible = next((i, j) for i in range(N) for j in range(N) if m.peut_agir(0, i, j) and m.planifier(i, j, 1)
                 and 200 < p.ecran_de(i, j)[0] < W - 300 and 150 < p.ecran_de(i, j)[1] < H - 160)
    sx, sy = p.ecran_de(*cible)
    s0 = p.sommet_sous(sx, sy)
    h0 = m.h[s0[0]][s0[1]]
    doigt(pygame.FINGERDOWN, 1, sx, sy); p.maj(.1); doigt(pygame.FINGERUP, 1, sx, sy)
    print(f"doigt : toucher {s0} altitude {h0} -> {m.h[s0[0]][s0[1]]}")
    # Élever maintenu : retire de la terre (une fois l'anneau plein), rien au relâcher
    s1 = p.sommet_sous(sx, sy)                  # le sommet sous le doigt (le relief a bougé)
    h1 = m.h[s1[0]][s1[1]]
    m.foi[0] = max(m.foi[0], 50)
    doigt(pygame.FINGERDOWN, 1, sx, sy)
    for _ in range(int(.8 * 60)):
        p.maj(1 / 60)
    h2 = m.h[s1[0]][s1[1]]
    doigt(pygame.FINGERUP, 1, sx, sy)
    print(f"   Élever maintenu 0,8 s sur {s1} : altitude {h1} -> {h2} ; après relâcher {m.h[s1[0]][s1[1]]}")
    m.h[s1[0]][s1[1]] = h1
    for _ in range(30):
        p.maj(1 / 60)
    m.h[s0[0]][s0[1]] = h0 + 1                  # on remet les sommets pour la suite du test
    m.version += 1
    r = p.rect_outil(1)
    doigt(pygame.FINGERDOWN, 1, *r.center); doigt(pygame.FINGERUP, 1, *r.center)
    print("   outil choisi :", p.outil_t, "(1 = Abaisser)")
    cx0 = p.cam.x
    doigt(pygame.FINGERDOWN, 1, 600, 300)
    for k in range(10):
        doigt(pygame.FINGERMOTION, 1, 600 - 20 * k, 300)
    doigt(pygame.FINGERUP, 1, 420, 300)
    print(f"   glisser : caméra x {cx0:.0f} -> {p.cam.x:.0f}, relief inchangé : {m.h[s0[0]][s0[1]] == h0 + 1}")
    z0 = p.cam.zoom
    doigt(pygame.FINGERDOWN, 1, 500, 360); doigt(pygame.FINGERDOWN, 2, 700, 360)
    for k in range(10):
        doigt(pygame.FINGERMOTION, 1, 500 - 10 * k, 360); doigt(pygame.FINGERMOTION, 2, 700 + 10 * k, 360)
    doigt(pygame.FINGERUP, 1, 400, 360); doigt(pygame.FINGERUP, 2, 800, 360)
    print(f"   pincer : zoom {z0:.2f} -> {p.cam.zoom:.2f}")
    p.cam.zoomer(1 / p.cam.zoom)
    doigt(pygame.FINGERDOWN, 1, *p.rect_menu().center); doigt(pygame.FINGERUP, 1, *p.rect_menu().center)
    p.t_aide = 5; p.aide = True
    capture("9_tactile_pause", p)
    a, _ = p.rects_pause()
    doigt(pygame.FINGERDOWN, 1, *a.center); doigt(pygame.FINGERUP, 1, *a.center)
    print("   bouton pause puis « Reprendre » : pause =", p.pause)
    capture("9_tactile", p)
    app.tactile = False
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
    try:
        Application().boucle()
    except Exception:
        ecran_erreur()


def ecran_erreur():
    """Si le jeu plante (sur téléphone surtout), afficher l'erreur au lieu de se fermer sans rien dire,
    pour pouvoir la photographier. Un toucher ou une touche ferme."""
    import traceback
    import pygame
    lignes = traceback.format_exc().splitlines()[-18:]
    try:
        ecran = pygame.display.get_surface() or pygame.display.set_mode((1280, 720))
        police = pygame.font.Font(None, 24)
        while True:
            for e in pygame.event.get():
                if e.type in (pygame.QUIT, pygame.KEYDOWN, pygame.FINGERUP, pygame.MOUSEBUTTONUP):
                    return
            ecran.fill((30, 10, 10))
            ecran.blit(police.render("Terra Divina a rencontré une erreur (photographiez cet écran) :", True, (255, 200, 120)), (20, 16))
            for n, l in enumerate(lignes):
                ecran.blit(police.render(l[:120], True, (240, 240, 240)), (20, 52 + n * 24))
            pygame.display.flip()
            pygame.time.wait(100)
    except Exception:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
