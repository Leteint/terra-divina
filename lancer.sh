#!/bin/bash
# Lance Terra Divina. Au premier lancement sur un PC, prépare l'environnement Python (pygame-ce).
cd "$(dirname "$(readlink -f "$0")")" || exit 1
if [ ! -x .venv/bin/python ]; then
    echo "Première utilisation : installation de pygame-ce dans .venv ..."
    python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt || {
        echo "Échec : installez python3-venv (sudo apt install python3-venv) puis relancez."; read -r; exit 1; }
fi
exec ./.venv/bin/python terra_divina.py "$@"
