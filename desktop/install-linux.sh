#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "$(uname -s)" != Linux || "$(uname -m)" != x86_64 ]]; then
    echo "Este pacote experimental requer Linux x86_64." >&2; exit 1
fi
if [[ "$(id -u)" == 0 ]]; then
    echo "Execute como usuário normal, sem sudo." >&2; exit 1
fi
python="${PYTHON:-python3}"
if ! "$python" -c 'import sys; assert (3,10)<=sys.version_info[:2]<=(3,12); import tkinter' 2>/dev/null; then
    if command -v uv >/dev/null && [[ -z "${PYTHON:-}" ]]; then
        uv python install 3.12
        python="$(uv python find --managed-python 3.12)"
    else
        echo "Python 3.10–3.12 com Tkinter necessário. Instale uv e execute uv python install 3.12, depois PYTHON=\"$(command -v python3.12 || true)\" bash install-linux.sh ou use PYTHON=\"\$(uv python find --managed-python 3.12)\" bash install-linux.sh." >&2
        exit 1
    fi
fi
"$python" -c 'import sys, tkinter; assert (3,10)<=sys.version_info[:2]<=(3,12); print("Python",sys.version.split()[0],"Tkinter OK")'
"$python" -m venv .venv
.venv/bin/python -m pip install -r requirements-linux.txt
if [[ ! -f face_landmarker.task ]]; then
    tmp="$(mktemp .model.XXXXXX)"
    trap 'rm -f "$tmp"' EXIT
    curl --fail --location --retry 2 --max-time 120 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task' -o "$tmp"
    test "$(wc -c < "$tmp")" -gt 1000000
    mv "$tmp" face_landmarker.task
fi
.venv/bin/python -c 'from webcam_capture import smoke; assert smoke()'
echo "Instalação preparada. Execute: bash run-linux.sh"
