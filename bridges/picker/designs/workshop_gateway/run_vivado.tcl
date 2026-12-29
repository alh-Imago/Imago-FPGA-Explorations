# run_vivado.tcl: made by gen_bridge_v1.py for 'workshop_gateway', from run_vivado_brg4_v1.tcl (build brg4). SAFETY: the .bit is written ONLY if no unrouted nets, WNS >= 0 and WHS >= 0. SRAM load only, never flash.
# Run:  vivado -mode batch -source run_vivado.tcl -tclargs workshop_gateway
set name [lindex $argv 0]
set here [file dirname [file normalize [info script]]]
set core [expr {[llength $argv] > 1 ? [lindex $argv 1] : "$::env(HOME)/Imago-Unicell-score/s-core/wirefab/k7"}]
cd $core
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
read_verilog -sv [wfcopy [file normalize ../../fpga/jtag_link_v2.v] $cp]
foreach f {board_uart_rx.v board_uart_tx.v brg_events_v1.v brg_merge_v1.v brg_obuf_v2.v brg_play_v1.v in_can_v1.v in_modbus_v1.v in_nmea_v1.v line_uart_tx_v1.v out_modbus_v1.v out_nmea_v1.v wf_can_tx_v1.v wf_modbus_rx_v2.v wf_modbus_tx_v1.v wf_nmea_tx_v1.v} { read_verilog -sv [wfcopy [file normalize $here/../../blocks/$f] $cp] }
read_verilog -sv [wfcopy $here/workshop_gateway_bridge.v $cp]
read_verilog -sv [wfcopy $here/workshop_gateway_bench.v $cp]
read_verilog -sv [wfcopy $here/workshop_gateway_top.v $cp]
read_xdc wfk7_v1.xdc
synth_design -top workshop_gateway_top -part $part
report_utilization -file $out/utilization_synth.txt
opt_design
place_design
route_design
report_utilization -file $out/utilization_routed.txt
report_timing_summary -file $out/timing_summary.txt
report_route_status -file $out/route_status.txt
set wns [get_property SLACK [get_timing_paths -max_paths 1 -setup]]
set whs [get_property SLACK [get_timing_paths -max_paths 1 -hold]]
set unrouted [llength [get_nets -hier -filter {ROUTE_STATUS == UNROUTED}]]
puts "workshop_gateway: WNS $wns  WHS $whs  unrouted nets $unrouted"
if {$wns eq "" || $whs eq "" || $wns < 0 || $whs < 0 || $unrouted > 0} {
    puts "workshop_gateway: TIMING NOT MET (or nets unrouted): NO BITSTREAM WRITTEN.  Do not load anything."
    exit 2
}
write_bitstream -force $out/$name.bit
puts "workshop_gateway: timing met, safe to load (SRAM only): $out/$name.bit"
