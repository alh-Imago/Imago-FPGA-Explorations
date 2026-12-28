#!/bin/sh
# needs Icarus Verilog and Python 3
cd "$(dirname "$0")" && iverilog -g2005 -Wall -o tb.vvp tb_xmem_live_v1.v ../rtl/xmem_live_v1.v || exit 1
t(){ name=$1; shift; L=$(vvp -n tb.vvp +events=events_$name.txt +out=out.hex "$@" | grep end_time); echo "$name $* : $L"
  set -- $(echo "$L" | sed 's/[a-z_]*=//g'); python3 check_blocks_v1.py events_$name.txt out.hex $1 $3 || FAIL=1; [ "$4" = 0 ] || { echo "tick error"; FAIL=1; }; }
t sim; t random; t quiet; t flood
t flood +stall_from=200 +stall_to=500
t random +stall_from=2000 +stall_to=12000
rm -f tb.vvp out.hex; [ -z "$FAIL" ] && echo "ALL PASS" || { echo FAILED; exit 1; }
