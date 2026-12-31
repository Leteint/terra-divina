#!/bin/bash
# Lance Terra Divina (prototype)
cd "$(dirname "$(readlink -f "$0")")"
exec ./.venv/bin/python terra_divina.py "$@"
