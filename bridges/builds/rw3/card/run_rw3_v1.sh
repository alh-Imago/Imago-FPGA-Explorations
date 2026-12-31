#!/bin/sh
# run_rw3_v1.sh [SECONDS]: loads build/out/rw3.fs into the Tang Nano 20K (SRAM only, gone at power off) and watches the wires for 30 s or SECONDS
cd "$(dirname "$0")" || exit 1; F=../build/out/rw3.fs
[ -f $F ] || { echo "no bitstream yet: sh ../build/build_rw3_v1.sh"; exit 1; }
openFPGALoader -b tangnano20k $F || { echo "load failed"; exit 1; }
echo "loaded; waiting 4 s for the serial port"; sleep 4
python3 rw3_monitor_v1.py test "$@"
