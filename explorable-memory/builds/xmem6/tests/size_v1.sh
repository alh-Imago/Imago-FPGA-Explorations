#!/bin/sh
# size of the memory unit on the Kintex-7, by yosys (an estimate; Vivado decides)
cd "$(dirname "$0")/../rtl"; yosys -q -p "read_verilog -sv xmem_store_v3.v xmem_live_v5.v xmem_unit_v1.v; synth_xilinx -family xc7 -top xmem_unit_v1 -flatten; tee -o /dev/stdout stat"
