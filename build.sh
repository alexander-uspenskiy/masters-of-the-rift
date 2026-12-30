#!/bin/sh
# Build the game core for the browser (and the balance simulator with `./build.sh all`).
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.blood/bin:$PATH"
: "${BLOOD_WASM_LD:=/opt/homebrew/opt/lld@21/bin/wasm-ld}"
export BLOOD_WASM_LD
mkdir -p build
blood build rift.rift_new --target wasm32-unknown-unknown --emit cdylib -o web/rift.wasm
if [ "${1:-}" = all ]; then blood build rift.sim.main -o build/sim; fi
ls -la web/rift.wasm
