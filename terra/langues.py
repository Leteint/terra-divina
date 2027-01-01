"""Langues du jeu. Le texte français sert de clé : tr("Retour") donne « Back » en anglais.
Les phrases avec des valeurs utilisent des modèles : tr("Pas assez de foi ({cout} nécessaires)", cout=150).

Les messages du monde (erreurs, annonces) peuvent voyager sur le réseau : ce sont soit un texte
français, soit [modèle, {valeurs}] ; chaque appareil les traduit dans sa propre langue (tr_msg)."""
import locale
import os

from .plateforme import ANDROID

LANGUES = [("fr", "Français"), ("en", "English"), ("es", "Español"), ("de", "Deutsch"), ("ru", "Русский")]
CODES = [c for c, _ in LANGUES]
NOM_LANGUE = dict(LANGUES)

_langue = "fr"
_table = {}
_tables = {}
# outil de contrôle : textes affichés qui n'ont pas de traduction (voir terra_divina.py --langues)
releve = None          # None : rien n'est noté ; sinon un ensemble
_deja = set()          # textes déjà traduits (l'affichage les reçoit une seconde fois : ne pas les relever)


def langue():
    return _langue


def table(code):
    if code not in _tables:
        if code == "fr":
            _tables[code] = {}
        else:
            from .traductions import LIGNES
            k = CODES.index(code) - 1           # colonnes : anglais, espagnol, allemand, russe
            _tables[code] = {fr: trad[k] for fr, trad in LIGNES.items() if trad[k]}
    return _tables[code]


def regler(code):
    global _langue, _table
    _langue = code if code in CODES else "fr"
    _table = table(_langue)


def langue_systeme():
    """Langue de l'appareil, si le jeu la connaît (sinon le français)."""
    code = ""
    if ANDROID:
        try:
            from jnius import autoclass
            code = str(autoclass("java.util.Locale").getDefault().getLanguage())
        except Exception:
            code = ""
    if not code:
        for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
            if os.environ.get(var):
                code = os.environ[var]
                break
    if not code:
        try:
            code = locale.getlocale()[0] or ""
        except (ValueError, TypeError):
            code = ""
    code = code.split(":")[0].split("_")[0].split("-")[0].lower()
    # noms Windows (« French_France ») et codes ISO
    code = {"french": "fr", "english": "en", "spanish": "es", "german": "de", "russian": "ru"}.get(code, code)
    return code if code in CODES else "fr"


def _a_traduire(s):
    import re
    return sum(c.isalpha() for c in re.sub(r"\{\w*\}", "", s)) >= 2


def tr(_texte, **valeurs):
    """Traduit un texte français (ou un modèle) dans la langue choisie."""
    if not isinstance(_texte, str):
        return _texte
    t = _table.get(_texte)
    if t is None:
        t = _texte
        if releve is not None and _langue != "fr" and _a_traduire(_texte) and _texte not in _deja:
            releve.add(_texte)
    if valeurs:
        try:
            t = t.format(**valeurs)
        except (KeyError, IndexError, ValueError):
            t = _texte.format(**valeurs)
    if releve is not None and len(_deja) < 20000:
        _deja.add(t)
    return t


def tr_msg(m):
    """Message du monde : texte français, ou [modèle, {valeurs}] (les valeurs textuelles sont traduites aussi)."""
    if isinstance(m, (list, tuple)) and len(m) == 2 and isinstance(m[0], str) and isinstance(m[1], dict):
        vals = {str(k): (tr(v) if isinstance(v, str) else v) for k, v in m[1].items()}
        return tr(m[0], **vals)
    return tr(str(m))


def msg(modele, **valeurs):
    """Fabrique un message du monde à traduire plus tard (à l'affichage, sur chaque appareil)."""
    return [modele, valeurs]
