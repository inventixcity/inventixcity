#!/usr/bin/env bash
# Build ML-Framework and inventixVM, train today's model and rasterize every checkpoint on the VM.
#
#   render/pipeline.sh ML_DIR VM_DIR RUN_DIR [YYYY-MM-DD]
#
# RUN_DIR ends up with ml/ (the moons export), vm_XX.bin + vm_XX.json per checkpoint,
# vm_int8.bin + vm_int8.json, and run.json for render.py.
set -euo pipefail

ml=$(cd "$1" && pwd)
vm=$(cd "$2" && pwd)
run=$3
day=${4:-$(TZ=Asia/Karachi date +%F)}
# SEED overrides the date-derived seed (visitor runs from issues).
seed=${SEED:-${day//-/}}
exe=""
[[ "${OS:-}" == "Windows_NT" ]] && exe=.exe
python=${PYTHON:-python3}

rm -rf "$run"
mkdir -p "$run/ml"

make -s -C "$ml" examples
make -s -C "$vm"

"$ml/build/moons$exe" --seed "$seed" --checkpoints 8 --out "$run/ml" > /dev/null

rasterize() { # input-file output-stem
  "$vm/inventix$exe" --headless --no-host-fs --load 0x6000 "$1" \
    --frames "$run/$2.bin" --max-instr 50000000 --stats "$run/$2.json" "$vm/examples/field.asm"
}

for frame in "$run"/ml/frame_[0-9]*.bin; do
  n=$(basename "$frame" .bin)
  rasterize "$frame" "vm_${n#frame_}"
done
# The flip mask sits right after the INT8 frame's point table, at 0x7100.
cat "$run/ml/frame_int8.bin" "$run/ml/flips.bin" > "$run/ml/int8-with-flips.bin"
rasterize "$run/ml/int8-with-flips.bin" vm_int8

"$python" "$(dirname "$0")/manifest.py" "$run" "$day" \
  --ml-commit "$(git -C "$ml" rev-parse --short HEAD)" \
  --vm-commit "$(git -C "$vm" rev-parse --short HEAD)"
