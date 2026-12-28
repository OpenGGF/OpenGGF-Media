#!/bin/sh
# The Sonic-look takes again with the damage look, as u-*. One after another, so one light job at a time.
T=/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW; cd $T
sh take.sh off u-hero 1800 2760 --script-file $T/routes/hero170.keys
sh take.sh on u-e1m2 1000 1500 --script-file $T/routes/e1m2.keys
sh take.sh on u-d1-sonic 1980 3760 --script 30:enter
sh take.sh on u-d2-sonic 11380 12800 --script 30:enter
sh take.sh on u-d3-sonic 17560 18000 --script 30:enter
