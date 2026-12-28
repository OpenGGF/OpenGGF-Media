#!/bin/sh
# take.sh <on|off> <name> <from> <to> <capture options...>: final take, one PNG per tick from <from>, plus its effects stem
T=/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW; l=$1; n=$2; a=$3; b=$4; shift 4
LOOK=$l sh $T/cap2.sh $n "$@" --keep-from $a --ticks $b --every 0 --scale 1 --frames $T/cap/$n/frames --audio $T/cap/$n/sfx.wav --stem sfx > $T/cap/$n.out
echo "$n $(ls $T/cap/$n/frames | wc -l) frames, $(ffprobe -v error -show_entries format=duration -of csv=p=0 $T/cap/$n/sfx.wav) s; $(grep -c 'Doom stopped\|Exception' $T/cap/$n.log) errors"
