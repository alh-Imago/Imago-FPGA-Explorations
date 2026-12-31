#!/bin/sh
# build_rw4_v1.sh [SEED]: builds rw4_top_v1 for the Tang Nano 20K, same open flow as explorable-memory/builds/xmem4. Writes out/rw4.fs, only if the 27 MHz are met.
cd "$(dirname "$0")" || exit 1; mkdir -p out; SEED=${1:-1}; N=out/rw4; R=../rtl; rm -f $N.fs; cp pins_rw4_v1.cst $N.cst
yosys -q -p "read_verilog -sv rw4_top_v1.v $R/rw4_monitor_v1.v $R/wf_modbus_rx_v2.v $R/wf_modbus_ask_v1.v $R/wf_gps_rx_v1.v $R/wf_two_in_v1.v $R/board_uart_rx.v $R/board_uart_tx.v; hierarchy -check -top rw4_top_v1; synth_gowin -top rw4_top_v1 -nowidelut -json $N.json" || exit 1
OK=0
for PNR in nextpnr-himbaechel nextpnr-himbaechel-gowin yowasp-nextpnr-himbaechel-gowin; do
  command -v $PNR >/dev/null || continue
  if $PNR --device 'GW2AR-LV18QN88C8/I7' --vopt family=GW2A-18C --vopt cst=$N.cst --seed $SEED --json $N.json --write ${N}_r.json --freq 27 > $N.pnr.log 2>&1; then OK=1; break; fi
  echo "$PNR failed:"; grep -E "^ERROR" $N.pnr.log | head -3
done
[ $OK = 1 ] || { echo "not built: try another seed, for example  sh build_rw4_v1.sh 2"; exit 1; }
grep -E "LUT4:|DFF:|BSRAM:" $N.pnr.log | head -3 | sed 's/^Info: *//'; F=$(grep "Max frequency" $N.pnr.log | tail -1); echo "$F" | sed 's/^Info: *//'
case "$F" in *PASS*) ;; *) echo "timing not met: no bitstream"; exit 1;; esac
gowin_pack -d 'GW2AR-LV18QN88C8/I7' -o $N.fs ${N}_r.json && echo "bitstream: $PWD/$N.fs"
