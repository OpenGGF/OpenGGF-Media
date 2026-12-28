#!/bin/sh
# still9.sh <out.png> <frames>: 9:16 stills side by side at half size
T=/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW; cd $T/hs; rm -rf $T/hs/work/will-it-run/frames/9x16
i=0; for f in $2; do i=$((i+1)); eval "g$((i%3))=\"\$g$((i%3)) $f\""; done
for k in 0 1 2; do eval "l=\$g$k"; [ -n "$l" ] && $T/venv/bin/python house_style.py frames ../spec/will-it-run.toml 9x16 $l >/dev/null & done; wait
$T/venv/bin/python - $1 <<'P'
import sys,glob
from PIL import Image
a=[Image.open(f).convert('RGB').resize((432,768),1) for f in sorted(glob.glob('/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW/hs/work/will-it-run/frames/9x16/*.png'))]
o=Image.new('RGB',(6*440,-(-len(a)//6)*776),(255,255,255))
for i,x in enumerate(a): o.paste(x,(i%6*440,i//6*776))
o.save(sys.argv[1])
P
