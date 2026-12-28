#!/bin/sh
# run_xram_v1.sh [PORT]: load out/xram1.fs into the Tang Nano 20K (SRAM only) and run the test
cd "$(dirname "$0")" || exit 1; F=../build/out/xram1.fs
[ -f $F ] || { echo "no bitstream yet: sh ../build/build_xram_v1.sh"; exit 1; }
openFPGALoader -b tangnano20k $F || { echo "load failed"; exit 1; }
echo "loaded; waiting 4 s for the serial port"; sleep 4
python3 xram_host_v1.py ${1:+--port "$1"}
