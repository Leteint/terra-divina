"""Jeu à deux sur le réseau local.

L'hôte fait tourner la simulation et envoie l'état du monde au second joueur,
qui renvoie ses actions (modeler, séisme, appel...). Messages JSON compressés,
précédés de leur longueur. Les parties sont annoncées sur le réseau local par
UDP (diffusion) pour apparaître toutes seules dans le menu « Rejoindre ».
Aucune donnée ne sort du réseau local.
"""
import json
import queue
import socket
import struct
import threading
import time
import zlib

from .regles import PORT_TCP, PORT_UDP, VERSION_PROTO

TAILLE_MAX = 4 * 1024 * 1024
SIGNATURE = "terra-divina"


def _envoyer(sock, obj):
    data = zlib.compress(json.dumps(obj, separators=(",", ":")).encode("utf-8"), 6)
    sock.sendall(struct.pack("!I", len(data)) + data)


def _lire(sock, n):
    buf = bytearray()
    while len(buf) < n:
        part = sock.recv(n - len(buf))
        if not part:
            raise ConnectionError("connexion fermée")
        buf += part
    return bytes(buf)


def _recevoir(sock):
    (n,) = struct.unpack("!I", _lire(sock, 4))
    if n > TAILLE_MAX:
        raise ConnectionError("message trop gros")
    obj = json.loads(zlib.decompress(_lire(sock, n)).decode("utf-8"))
    if not isinstance(obj, dict):
        raise ConnectionError("message invalide")
    return obj


def adresse_locale():
    """Adresse IP de ce PC sur le réseau local (aucun paquet n'est envoyé)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.254.254.254", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class Connexion:
    """Socket connectée + deux fils d'exécution (lecture, écriture)."""

    def __init__(self, sock):
        self.sock = sock
        sock.settimeout(None)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.entrants = queue.Queue()
        self.sortants = queue.Queue()
        self.vivante = True
        self.erreur = None
        threading.Thread(target=self._lecture, daemon=True).start()
        threading.Thread(target=self._ecriture, daemon=True).start()

    def _lecture(self):
        try:
            while self.vivante:
                self.entrants.put(_recevoir(self.sock))
        except Exception as e:      # connexion perdue
            self.erreur = str(e)
            self.vivante = False

    def _ecriture(self):
        try:
            while self.vivante:
                obj = self.sortants.get()
                if obj is None:
                    break
                _envoyer(self.sock, obj)
        except Exception as e:
            self.erreur = str(e)
            self.vivante = False

    def envoyer(self, obj):
        if self.vivante:
            # ne pas accumuler de retard : on jette les anciens états non encore partis
            if obj.get("t") == "etat" and self.sortants.qsize() > 3:
                try:
                    while self.sortants.qsize() > 1:
                        self.sortants.get_nowait()
                except queue.Empty:
                    pass
            self.sortants.put(obj)

    def recus(self):
        out = []
        while True:
            try:
                out.append(self.entrants.get_nowait())
            except queue.Empty:
                return out

    def fermer(self):
        self.vivante = False
        self.sortants.put(None)
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()


class Hote:
    """Attend les joueurs et annonce la partie sur le réseau local.

    Hôte qui joue (serveur=False) : il a les bleus, les joueurs qui arrivent ont les rouges, verts, jaunes.
    Serveur seul (serveur=True, il ne joue pas) : le 1er arrivé a les bleus, le 2e les rouges, etc.
    places = nombre de joueurs attendus ; on peut lancer avant (l'ordinateur prend les places libres)."""

    def __init__(self, nom="Partie", port=PORT_TCP, annoncer=True, places=1, serveur=False):
        self.nom = nom[:40]
        self.port = port
        self.places = places
        self.serveur = serveur
        self.inscriptions = True    # on accepte encore des joueurs
        self.liens = []             # [(camp, Connexion)]
        self.connexion = None
        self.erreur = None
        self.actif = True
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind(("", port))
        self.srv.listen(4)
        threading.Thread(target=self._attente, daemon=True).start()
        if annoncer:
            threading.Thread(target=self._annonce, daemon=True).start()

    def complet(self):
        return len(self.liens) >= self.places

    def clore_inscriptions(self):
        """La partie commence : plus personne n'entre (les joueurs déjà là restent connectés)."""
        self.inscriptions = False
        try:
            self.srv.close()
        except OSError:
            pass

    def _attente(self):
        while self.actif and self.inscriptions and not self.complet():
            try:
                sock, adr = self.srv.accept()
            except OSError:
                return
            try:
                sock.settimeout(5)
                bonjour = _recevoir(sock)
                if bonjour.get("t") != "bonjour" or bonjour.get("jeu") != SIGNATURE:
                    sock.close()
                    continue
                if bonjour.get("v") != VERSION_PROTO:
                    _envoyer(sock, {"t": "refus", "raison": "versions du jeu différentes"})
                    sock.close()
                    continue
                if not self.inscriptions or self.complet():
                    _envoyer(sock, {"t": "refus", "raison": "la partie a déjà commencé"})
                    sock.close()
                    continue
                camp = len(self.liens) + (0 if self.serveur else 1)
                _envoyer(sock, {"t": "bienvenue", "camp": camp, "nom": self.nom})
                self.adresse_client = adr[0]
                conn = Connexion(sock)
                self.liens.append((camp, conn))
                if self.connexion is None and not self.serveur:
                    self.connexion = conn
            except Exception:
                sock.close()

    def _annonce(self):
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        u.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        while self.actif and self.inscriptions and not self.complet():
            nom = self.nom if self.places == 1 and not self.serveur else f"{self.nom} ({len(self.liens)}/{self.places} joueurs)"
            msg = json.dumps({"jeu": SIGNATURE, "v": VERSION_PROTO, "nom": nom[:40], "port": self.port}).encode()
            for dest in ("255.255.255.255", "127.255.255.255"):
                try:
                    u.sendto(msg, (dest, PORT_UDP))
                except OSError:
                    pass
            time.sleep(1)
        u.close()

    def fermer(self):
        self.actif = False
        try:
            self.srv.close()
        except OSError:
            pass
        for _, c in self.liens:
            c.fermer()


def rejoindre(adresse, port=PORT_TCP, delai=5):
    """Se connecte à un hôte. Renvoie (Connexion, message de bienvenue) ou lève une erreur lisible."""
    try:
        sock = socket.create_connection((adresse, port), timeout=delai)
    except OSError as e:
        raise ConnectionError("impossible de joindre {a} ({e})", {"a": adresse, "e": str(e.strerror or e)})
    try:
        sock.settimeout(delai)
        _envoyer(sock, {"t": "bonjour", "jeu": SIGNATURE, "v": VERSION_PROTO})
        rep = _recevoir(sock)
    except Exception as e:
        sock.close()
        raise ConnectionError("pas de réponse de {a} ({e})", {"a": adresse, "e": str(e)})
    if rep.get("t") != "bienvenue":
        sock.close()
        raise ConnectionError(rep.get("raison", "connexion refusée"))
    return Connexion(sock), rep


class Ecouteur:
    """Repère les parties annoncées sur le réseau local."""

    def __init__(self):
        self.parties = {}           # ip -> (nom, port, vu à)
        self.u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT"):
            try:
                self.u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except OSError:
                pass
        try:
            self.u.bind(("", PORT_UDP))
            self.u.setblocking(False)
            self.ok = True
        except OSError:
            self.ok = False

    def lister(self):
        if self.ok:
            while True:
                try:
                    data, adr = self.u.recvfrom(2048)
                except (BlockingIOError, OSError):
                    break
                try:
                    d = json.loads(data.decode("utf-8"))
                except ValueError:
                    continue
                if isinstance(d, dict) and d.get("jeu") == SIGNATURE and d.get("v") == VERSION_PROTO:
                    self.parties[adr[0]] = (str(d.get("nom", "?"))[:40], int(d.get("port", PORT_TCP)), time.time())
        maintenant = time.time()
        return [(ip, nom, port) for ip, (nom, port, vu) in sorted(self.parties.items()) if maintenant - vu < 4]

    def fermer(self):
        self.u.close()
