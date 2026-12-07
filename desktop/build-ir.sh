#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $# -ne 1 ]]; then
  echo 'Uso: bash build-ir.sh /caminho/OpenNI-Linux-x64 (contendo Include e Redist)' >&2; exit 1
fi
sdk="$(realpath "$1")"
test -f "$sdk/Include/OpenNI.h"
test -f "$sdk/Redist/libOpenNI2.so"
test -d "$sdk/Redist/OpenNI2/Drivers"
mkdir -p .ir
g++ -std=c++17 -O2 -Wall -Wextra -I"$sdk/Include" astra_ir.cpp -L"$sdk/Redist" -Wl,-rpath,"$sdk/Redist" -lOpenNI2 -o .ir/astra_ir
printf '%s\n' "$sdk/Redist" > .ir/redist
echo 'Bridge IR preparado. Feche o visualizador da Orbbec antes de iniciar o EyeMouse.'
