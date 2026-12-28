#!/bin/sh
# finish.sh: render both formats, check them side by side, collect the delivery
T=/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW; cd $T/hs
HS_WORKERS=4 agent-run --cores 7 --mem 6G --est 6m --label "will-it-run showcase render" -- $T/venv/bin/python house_style.py render ../spec/will-it-run.toml > $T/render.log 2>&1 || { echo RENDER FAILED; tail -5 $T/render.log; exit 1; }
cd $T; for f in 16x9 9x16; do venv/bin/python hs/verify_wir.py spec/will-it-run.toml $f hs/work/will-it-run/will-it-run-$f.mp4 deliver/verify-$f.json 2>/dev/null & done; wait
python3 deliver.py | grep "sha256\|Credit"; cd /mnt/LinuxBulk/Media/Project-Captures/OGGF/will-it-run-showcase-2026-12-27 && sha256sum *.mp4 thumbnails/thumb*.png copy/*.t* > SHA256SUMS && sha256sum -c SHA256SUMS | grep -vc OK
