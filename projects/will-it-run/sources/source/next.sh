#!/bin/sh
# next.sh: once the x- takes are complete, compare them, rebuild spec and thumbnails, render and collect
T=/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW; cd $T
while pgrep -f "[t]ake2.sh on x-e1m2|[t]ake2.sh off x-hero" >/dev/null; do sleep 5; done
n() { ls cap/$1/frames | wc -l; }
[ "$(n x-hero)" = 961 ] && [ "$(n x-e1m2)" = 501 ] || { echo "TAKES INCOMPLETE hero $(n x-hero) e1m2 $(n x-e1m2)"; exit 1; }
venv/bin/python cmpx.py hero & venv/bin/python cmpx.py e1m2 & wait
venv/bin/python gen.py || exit 1
grep -n "u-hero\|u-e1m2\|u-d2-sonic" spec/will-it-run.toml && { echo OLD TAKES IN SPEC; exit 1; }
venv/bin/python hs/wir_thumbs.py thumbs || exit 1
python3 mkcopy.py deliver/copy || exit 1
sh finish.sh; date -u +%H:%M
