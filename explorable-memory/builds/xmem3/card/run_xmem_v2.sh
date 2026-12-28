#!/bin/sh
# run_xmem_v2.sh [PORT]: load out/xmem3.fs into the Tang Nano 20K (SRAM only, gone at power off), look at the SD card,
# and run the card test if the SD card has been made ready
cd "$(dirname "$0")" || exit 1; F=../build/out/xmem3.fs
[ -f $F ] || { echo "no bitstream yet: sh ../build/build_xmem_v2.sh"; exit 1; }
openFPGALoader -b tangnano20k $F || { echo "load failed"; exit 1; }
echo "loaded; waiting 4 s for the serial port"; sleep 4
python3 xmem_host_v2.py card ${1:+--port "$1"}; R=$?
[ $R = 3 ] && { echo "Next, if nothing on this SD card matters:  python3 card/xmem_host_v2.py erase   then   python3 card/xmem_host_v2.py test"; exit 0; }
[ $R = 0 ] && python3 xmem_host_v2.py test ${1:+--port "$1"}
