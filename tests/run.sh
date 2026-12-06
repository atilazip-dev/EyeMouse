#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d);trap 'rm -rf "$tmp"' EXIT
kotlinc app/src/main/java/br/com/eyemouse/GazeEngine.kt app/src/main/java/br/com/eyemouse/CalibrationSession.kt app/src/main/java/br/com/eyemouse/GestureEngine.kt app/src/test/java/br/com/eyemouse/EngineTest.kt -include-runtime -d "$tmp/tests.jar"
java -jar "$tmp/tests.jar"
