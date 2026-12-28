# run_vivado_wfk7_fused_v17.tcl (build xmem6): run_vivado_wfk7_fused_v16.tcl (build wfsens4, left as it ran) for wfk7_fused_top_v17: the explorable memory
# (rtl/xmem_unit_v1.v, xmem_live_v5.v, xmem_store_v3.v) beside the grid; the files of wfsens4 are read from its own folder. Same SAFETY rule: .bit only if
# WNS >= 0, WHS >= 0 and no unrouted nets; SRAM only, never the flash.
# Run:  vivado -mode batch -source .../explorable-memory/builds/xmem6/build/run_vivado_wfk7_fused_v17.tcl -tclargs GRIDDIR NAME [COREK7DIR]
#   GRIDDIR = a folder made by make_grid_v1.sh. COREK7DIR defaults to $HOME/Imago-Unicell-score/s-core/wirefab/k7. The output goes to vivado_out_NAME next to this script.
set griddir [file normalize [lindex $argv 0]]
set name [lindex $argv 1]
set here [file dirname [file normalize [info script]]]   ;# this build's own folder (build/): the top and the front end of this build are read from here and from ../rtl, the core files from the core repository
set ws4 [file normalize $here/../../../../gps-chain/builds/wfsens4]   ;# build wfsens4, whose files are used unchanged
set core [expr {[llength $argv] > 2 ? [lindex $argv 2] : "$::env(HOME)/Imago-Unicell-score/s-core/wirefab/k7"}]
cd $core
set rtl [file normalize ../rtl]
set out $here/vivado_out_$name
file mkdir $out
set part xc7k480tffg1156-1
set cp $out/src
file mkdir $cp
proc wfcopy {src dstdir} {
    set fh [open $src]; set txt [read $fh]; close $fh
    regsub -all {`default_nettype none} $txt {`default_nettype wire} txt
    set dst $dstdir/[file tail $src]
    set fo [open $dst w]; puts -nonewline $fo $txt; close $fo
    return $dst
}
foreach f [glob $rtl/*.vh $griddir/*.vh] { wfcopy $f $cp }
set_property include_dirs [list $cp] [current_fileset]
foreach f {wf_ram_v1.v wf_ram_v2.v wf_hdr_eng_v1.v wf_mut2_v10.v wf_mut2_v12.v wf_mut2_v13.v wf_bram_v1.v wf_mut2_v21.v wf_mut2_v22.v wf_mut2_v23.v wf_mut2_v24.v wf_mut2_v25.v wf_mut2_v26.v wf_mut2_v27.v wf_cell_v12.v wf_srcp_v3.v wf_sinkp_v5.v wf_mut2_v20.v wf_cell_v9.v wf_srcp_v2.v wf_sinkp_v4.v wf_sinkp_v2.v wf_mut2_v11.v wf_cell_v7.v wf_func_v5.v wf_cell_v5.v wf_cell_v4.v wf_func_v4.v wf_nodes_v4.v } { read_verilog -sv [wfcopy $rtl/$f $cp] }
read_verilog -sv [wfcopy $griddir/board_top_wfgrid.v $cp]
read_verilog -sv [wfcopy $griddir/board_uart_rx.v $cp]
read_verilog -sv [wfcopy $griddir/board_uart_tx.v $cp]
read_verilog -sv [wfcopy [file normalize ../../fpga/jtag_link_v2.v] $cp]
read_verilog -sv [wfcopy wfk7_bridge_v2.v $cp]
foreach f {uc_core_v2w.v sc_sys_v30.v fit_search_tree_v2.v uc_unity32.v uc_unitm32.v} { read_verilog -sv [wfcopy [file normalize ../../$f] $cp] }
foreach f {host_bridge_v13.v blk_rd_v2.v blk_cmd_v1.v farram_bram_v2.v far_copy.v batch_seq_v2.v far_arb.v sc_block_v11.v } { read_verilog -sv [wfcopy [file normalize ../../fpga/$f] $cp] }
read_verilog -sv [wfcopy [file normalize $ws4/rtl/wf_sc_adapter_v5.v] $cp]
read_verilog -sv [wfcopy $ws4/build/sc_top_k7_fused_v6.v $cp]
read_verilog -sv [wfcopy [file normalize $ws4/rtl/wf_id_front_v4.v] $cp]
foreach f {wf_idtable_link_v1.v wf_idtable_v2.v} { read_verilog -sv [wfcopy [file normalize $ws4/rtl/$f] $cp] }
foreach f {xmem_store_v3.v xmem_live_v5.v xmem_unit_v1.v} { read_verilog -sv [wfcopy [file normalize $here/../rtl/$f] $cp] }
read_verilog -sv [wfcopy $here/wfk7_fused_top_v17.v $cp]
read_xdc wfk7_v1.xdc
synth_design -top wfk7_fused_top_v17 -part $part -include_dirs [list $cp]
report_utilization -file $out/utilization_synth.txt
opt_design
place_design
report_utilization -file $out/utilization_placed.txt
route_design
report_utilization -file $out/utilization_routed.txt
report_timing_summary -file $out/timing_summary.txt
report_route_status -file $out/route_status.txt
write_checkpoint -force $out/routed.dcp
set wns [get_property SLACK [get_timing_paths -max_paths 1 -setup]]
set whs [get_property SLACK [get_timing_paths -max_paths 1 -hold]]
set unrouted [llength [get_nets -hier -filter {ROUTE_STATUS == UNROUTED}]]
puts "wfk7: WNS $wns  WHS $whs  unrouted nets $unrouted"
if {$wns eq "" || $whs eq "" || $wns < 0 || $whs < 0 || $unrouted > 0} {
    puts "wfk7: TIMING NOT MET (or nets unrouted): NO BITSTREAM WRITTEN.  Do not load anything."
    exit 2
}
write_bitstream -force $out/$name.bit
puts "wfk7: timing met, safe to load (SRAM only): $out/$name.bit"
