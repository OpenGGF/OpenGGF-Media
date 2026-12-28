#!/bin/sh
# [LOOK=on|off] cap.sh <name> <capture options...>: one deterministic Will It Run? take, shareware WAD, all three ROMs.
# Origin: Will It Run? showcase for 27 Dec 2026. Reads the compiled worktree; writes only under this task.
T=/home/farrell/scratch/agent-tmp/runtime/task-Mq6nESEW; S=/home/farrell/scratch/agent-tmp/runtime/task-8CZHGjPp
M=/home/farrell/code/projects/OpenGGF; cd $M/.worktrees/ai-will-it-run
name=$1; shift; rm -rf $T/cap/$name/build $T/cap/$name/saves; mkdir -p $T/cap/$name/saves/mods/will-it-run; cp $T/${LOOK:-on}.cfg $T/cap/$name/saves/mods/will-it-run/doom.cfg; mkdir -p $T/cap/$name $T/tmp/$name
export DOOMWADDIR=$S/wads/shareware/doom-wad-shareware-1.9.fixed XDG_DATA_HOME=$T/empty
unset DISPLAY WAYLAND_DISPLAY
agent-run --cores 4 --mem 832M --est 30s --label "will-it-run promo capture $name" -- java --enable-native-access=ALL-UNNAMED -Xmx1500m \
  -Djava.io.tmpdir=$T/tmp/$name -Dopenggf.headless.gl=surfaceless-egl -Dsonic1.rom.path=$M/s1.gen -Dsonic2.rom.path=$M/s2.gen -Ds3k.rom.path=$M/s3k.gen \
  -cp $T/snap/test-classes:$T/snap/classes:$(cat $S/engine.cp) com.openggf.mods.code.ExampleModCapture --rom $M/s2.gen \
  --mod ${MOD:-examples/will-it-run} --out $T/cap/$name "$@" > $T/cap/$name.log 2>&1
echo "$name exit $?"; grep -n "Doom stopped\|Exception" $T/cap/$name.log | head -3; tail -1 $T/cap/$name.log
