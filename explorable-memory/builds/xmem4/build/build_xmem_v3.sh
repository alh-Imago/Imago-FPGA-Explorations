#!/bin/sh
# build_xmem_v3.sh: build xmem_top_tang_v3 for the Tang Nano 20K, the same open flow and pin file as the wirefab
# builds (build_wfram_v1.sh in the core repository): yosys synth_gowin -nowidelut, nextpnr at 27 MHz, gowin_pack.
#   usage: [BLOCKS=99] sh build_xmem_v3.sh [SEED]      writes out/xmem4.fs and out/xmem4.usage.txt
cd "$(dirname "$0")" || exit 1; mkdir -p out; SEED=${1:-1}; N=out/xmem4; R=../rtl
rm -f $N.fs; cp pins_xmem_v2.cst $N.cst
yosys -q -p "read_verilog -sv -DXMEM_DATE=32'h$(date +%Y%m%d) xmem_top_tang_v3.v $R/xmem_live_v3.v $R/xmem_store_v2.v $R/xmem_sdlog_v2.v $R/sd_spi_v1.v $R/board_uart_rx.v $R/board_uart_tx.v; chparam -set NBLK ${BLOCKS:-49} xmem_top_tang_v3; hierarchy -check -top xmem_top_tang_v3; synth_gowin -top xmem_top_tang_v3 -nowidelut -json $N.json; tee -o $N.stat stat" || exit 1
OK=0
for PNR in nextpnr-himbaechel nextpnr-himbaechel-gowin yowasp-nextpnr-himbaechel-gowin; do
  command -v $PNR >/dev/null || continue
  if $PNR --device 'GW2AR-LV18QN88C8/I7' --vopt family=GW2A-18C --vopt cst=$N.cst --seed $SEED --json $N.json --write ${N}_r.json --report ${N}_rep.json --freq 27 > $N.pnr.log 2>&1; then OK=1; break; fi
  echo "$PNR failed:"; grep -E "^ERROR" $N.pnr.log | head -3
done
[ $OK = 1 ] || { echo "not routed: try another seed, for example  sh build_xmem_v3.sh 2"; exit 1; }
{ echo "== xmem4, nextpnr, GW2AR-18, seed $SEED, $(date +%F) =="
  awk '/Device utilisation/ { blk = "" } /Device utilisation/, /^Info: Placed/ { blk = blk $0 "\n" } END { printf "%s", blk }' $N.pnr.log | grep -E "LUT4|ALU:|DFF:|IOB|BSRAM|RAM16" | grep -vE ":\s+0/" | sed 's/^Info: *//'
  grep -E "Max frequency" $N.pnr.log | tail -1 | sed 's/^Info: *//'; } | tee $N.usage.txt
gowin_pack -d 'GW2AR-LV18QN88C8/I7' -o $N.fs -s $N.phys.cst ${N}_r.json && echo "bitstream: $PWD/$N.fs"
