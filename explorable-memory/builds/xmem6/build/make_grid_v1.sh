#!/bin/sh
# make_grid_v1.sh OUTDIR: makes the grid of builds wfsens3 and wfsens4 (gps-chain/builds/wfsens4/build/GRID_COMMAND.txt, same command) and taps it.
# CORE = the core repository's s-core folder (default ~/Imago-Unicell-score/s-core)
set -e; H=$(cd "$(dirname "$0")" && pwd); OUT=${1:?give an output folder}; CORE=${CORE:-$HOME/Imago-Unicell-score/s-core}
[ -f "$CORE/wirefab/tang/wfgrid_prog_v1.py" ] || { echo "core repository not found at $CORE: set CORE="; exit 1; }
K=$(python3 -c "
S=[0,2,9,16];K=[10,113,127,49,51,53,55,57,59,61,63,80,82,84,86,88,90,92,94,65,67,69,71,73,75,77,79,96,98,100,102,104,106,108,110]
print(''.join('S' if c in S else 'K' if c in K else 'W' for c in range(128)))")
rm -rf "$OUT" "$OUT.plain"
PYTHONPATH=$CORE/wirefab/tang python3 "$H/../../../../gps-chain/builds/wfsens4/build/gen_grid_v54.py" --w 16 --h 8 --out "$OUT.plain" --name wfsens3 --ports 113,16 --ports2 10,9 --loop 0 --loopclk --rmem 0x10 --scret --ram10 --rsel 5 --hold --routes --stream --sharedbuf --tol --anysink --idcell --watch 40 --auto --sel --kinds $K
cp "$CORE"/wirefab/tang/wfram/board_uart_rx.v "$CORE"/wirefab/tang/wfram/board_uart_tx.v "$CORE"/wirefab/rtl/wf_ports.vh "$CORE"/wirefab/rtl/wf_ports12_v1.vh "$CORE"/wirefab/rtl/wf_ports_v2.vh "$OUT.plain"/
python3 "$H/tap_grid_v1.py" "$OUT.plain" "$OUT"; rm -rf "$OUT.plain"
