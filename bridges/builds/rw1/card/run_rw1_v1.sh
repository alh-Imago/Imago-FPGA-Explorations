#!/bin/sh
# run_rw1_v1.sh [PORT]: loads build/out/rw1.fs into the Tang Nano 20K (SRAM only, gone at power off) and watches the wires for 30 s
cd "$(dirname "$0")" || exit 1; F=../build/out/rw1.fs
[ -f $F ] || { echo "no bitstream yet: sh ../build/build_rw1_v1.sh"; exit 1; }
openFPGALoader -b tangnano20k $F || { echo "load failed"; exit 1; }
echo "loaded; waiting 4 s for the serial port"; sleep 4
python3 rw1_monitor_v1.py test ${1:+--port "$1"}
