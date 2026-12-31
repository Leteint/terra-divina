"""Ce qui dépend de la plateforme : Android (téléphone) ou ordinateur."""
import os
import socket
import sys

ANDROID = "ANDROID_ARGUMENT" in os.environ or hasattr(sys, "getandroidapilevel")

_verrou = None


def nom_appareil():
    """Nom affiché dans la liste des parties (modèle du téléphone sous Android)."""
    if ANDROID:
        try:
            from jnius import autoclass
            return str(autoclass("android.os.Build").MODEL)
        except Exception:
            return "téléphone"
    return socket.gethostname()


def autoriser_diffusion():
    """Android filtre les paquets diffusés sur le Wi-Fi : il faut un « verrou multicast » pour
    entendre les parties annoncées par les autres appareils."""
    global _verrou
    if not ANDROID or _verrou is not None:
        return
    try:
        from jnius import autoclass
        activite = autoclass("org.kivy.android.PythonActivity").mActivity
        Context = autoclass("android.content.Context")
        wifi = activite.getApplicationContext().getSystemService(Context.WIFI_SERVICE)
        _verrou = wifi.createMulticastLock("terra-divina")
        _verrou.setReferenceCounted(False)
        _verrou.acquire()
    except Exception:
        _verrou = False      # tant pis : il restera la saisie de l'adresse
