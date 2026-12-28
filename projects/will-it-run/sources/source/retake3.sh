#!/bin/sh
# The three takes that show dead marines, at 1f574a73bd with the pace held at 60, as x-*
T=/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW; cd $T; export MOD=$T/pace60b/examples/will-it-run
sh take2.sh off x-hero 1800 2760 --script-file $T/routes/hero170.keys &
sh take2.sh on x-e1m2 1000 1500 --script-file $T/routes/e1m2.keys &
sh take2.sh on x-d2-sonic 11380 12800 --script 30:enter & wait
