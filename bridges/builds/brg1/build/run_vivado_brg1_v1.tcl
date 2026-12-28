# run_vivado_brg1_v1.tcl (bridges, build brg1): Vivado batch build of the bridge test chip (brg1_top_v1: JTAG user register 4 -> jtag_link_v2 -> Modbus in -> word -> Modbus out).
# From gps-chain/builds/wfsens5/build/run_vivado_wfk7_t4_v1.tcl. Same SAFETY rule: the .bit is written ONLY if no unrouted nets, WNS >= 0 and WHS >= 0. SRAM load only, never flash.
# Run:  vivado -mode batch -source build/run_vivado_brg1_v1.tcl -tclargs brg1        (optional 2nd argument: the core repository's s-core/wirefab/k7 folder)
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
read_verilog -sv [wfcopy [file normalize $here/../rtl/wf_modbus_rx_v2.v] $cp]
read_verilog -sv [wfcopy [file normalize $here/../rtl/wf_modbus_tx_v1.v] $cp]
read_verilog -sv [wfcopy [file normalize $here/../rtl/brg_port_v1.v] $cp]
read_verilog -sv [wfcopy $here/brg1_top_v1.v $cp]
read_xdc wfk7_v1.xdc
synth_design -top brg1_top_v1 -part $part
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
puts "brg1: WNS $wns  WHS $whs  unrouted nets $unrouted"
if {$wns eq "" || $whs eq "" || $wns < 0 || $whs < 0 || $unrouted > 0} {
    puts "brg1: TIMING NOT MET (or nets unrouted): NO BITSTREAM WRITTEN.  Do not load anything."
    exit 2
}
write_bitstream -force $out/$name.bit
puts "brg1: timing met, safe to load (SRAM only): $out/$name.bit"
