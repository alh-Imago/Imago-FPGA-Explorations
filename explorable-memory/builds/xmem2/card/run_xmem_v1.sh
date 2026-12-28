#!/bin/sh
# run_xmem_v1.sh [PORT]: load out/xmem2.fs into the Tang Nano 20K (SRAM only, gone at power off) and run the card test
cd "$(dirname "$0")" || exit 1; F=../build/out/xmem2.fs
[ -f $F ] || { echo "no bitstream yet: sh ../build/build_xmem_v1.sh"; exit 1; }
openFPGALoader -b tangnano20k $F || { echo "load failed"; exit 1; }
echo "loaded; waiting 4 s for the serial port"; sleep 4
python3 xmem_host_v1.py test "$@"
