#!/bin/sh
# Builds the tape, loads it in an emulated 48K and plays everything. About five minutes; `all.sh quick` leaves out the sabotage.
# Every line is one test. The exit code is not 0 when anything went wrong.
cd "$(dirname "$0")/.." || exit 1
PATH="$PWD/.venv/bin:$PATH"; T=build/traces; mkdir -p $T
python tools/build.py && python tests/play.py 48 128 tap || exit 1
{ seq 1 18 | sed 's/^/room /'; seq 1 5 | sed 's/^/fuzz /; s/$/ 60/'; } | xargs -P7 -L1 sh -c 'node tests/trace.mjs build/rules.mjs '$T'/$0-$1.json $0 $1 $2 > /dev/null' || exit 1
wrong=0
run() { echo "$1" >> build/jobs.txt; }
: > build/jobs.txt
run "python tests/test_rom.py"; run "python tests/test_tape.py"; run "python tests/test_stripes.py"; run "python tests/test_texts.py"; run "python tests/test_memory.py"
run "python tests/test_password.py"; run "python tests/test_keys.py"; run "python tests/test_speaker.py"; run "python tests/test_music.py"
for r in $(seq 1 18); do
  run "python tests/test_rules.py $T/room-$r.json $r"
  run "python tests/test_session.py $T/room-$r.json $r 1500 $([ $((r % 2)) = 0 ] && echo sk || echo en)"
  run "node tests/trace.mjs build/rules.mjs - every $r | python tests/test_every.py $r"
done
for r in 1 7 12; do run "python tests/test_session.py $T/room-$r.json $r 600 sk 128"; done
for r in 1 2 3 4 5; do run "python tests/test_rules.py $T/fuzz-$r.json"; done
for m in "sk" "en" "sk 128" "en 'Didaktik M'"; do run "python tests/test_game.py $T $m"; done
python - <<'PY' || wrong=1
import subprocess, sys
from concurrent.futures import ThreadPoolExecutor
def job(line):
    done = subprocess.run(['bash', '-o', 'pipefail', '-c', line], capture_output=True, text=True)
    text = (done.stdout + (done.stderr if done.returncode else '')).strip().splitlines()
    print('ok   ' if not done.returncode else 'WRONG', line.split('tests/test_')[-1].replace('build/traces', '').strip(), '|', text[-1][:230] if text else '', flush=True)
    return done.returncode
with ThreadPoolExecutor(7) as pool:
    sys.exit(any(list(pool.map(job, open('build/jobs.txt').read().splitlines()))))
PY
for l in sk en; do
  node tests/test_page.mjs build/game-$l.json || wrong=1
  if [ -f build/chips/zx.h ]; then python tests/test_second.py $l 2>/dev/null || wrong=1; else echo "no build/chips, the second emulator was left out"; fi
done
[ "$1" = quick ] || python tests/test_sabotage.py $T || wrong=1
[ $wrong = 0 ] && echo "everything is right" || echo "SOMETHING IS WRONG"
exit $wrong
