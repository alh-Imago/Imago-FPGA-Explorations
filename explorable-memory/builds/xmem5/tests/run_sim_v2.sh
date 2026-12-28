#!/bin/sh
# needs Icarus Verilog and Python 3
cd "$(dirname "$0")" && iverilog -g2005 -Wall -Wno-timescale -I. -o tb.vvp -s tb_sink_memory_v1 tb_sink_memory_v1.v wf_sinkp_v5.v ../rtl/*.v || exit 1
t(){ n=$1; shift; h=0; case "$*" in *hurry=1*) h=1;; esac; L=$(vvp -n tb.vvp +events=events_$n.txt +out=out.hex "$@" | grep end_time); echo "$n $* : $L"
  set -- $(echo "$L" | sed 's/[a-z_]*=//g'); python3 check_blocks_v2.py events_$n.txt out.hex $1 $4 $h || F=1; [ "$2$3" = 00 ] || { echo "rows lost or tick error"; F=1; }; }
t workshop; t workshop +noid=1; t workshop +gaps=1
t busy; t busy +gaps=1; t busy +hurry=1
rm -f tb.vvp out.hex; [ -z "$F" ] && echo "ALL PASS" || { echo FAILED; exit 1; }
