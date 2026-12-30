# run_vivado_v4.tcl (build wfstk4): run_vivado_v1.tcl of build wfstk1 for a chip with lines. SAFETY as always: .bit only if WNS >= 0, WHS >= 0 and no unrouted nets; SRAM only, never the flash.
# First:  python3 build/gen_stack_v4.py build/wfstk4.json ~/wfstk4        then:  vivado -mode batch -source build/run_vivado_v4.tcl -tclargs ~/wfstk4 wfstk4
set src [file normalize [lindex $argv 0]]; set name [lindex $argv 1]; set out [file dirname [file normalize [info script]]]/vivado_out_$name; file mkdir $out; file delete $out/timing_result.txt $out/$name.bit; set mark none; if {![catch {open $src/mark.txt} f]} { set mark [string trim [read $f]]; close $f }      ;# nothing old may be loaded by mistake
set_property include_dirs [list $src] [current_fileset]
foreach f [lsort [glob $src/*.v]] { read_verilog -sv $f }
read_xdc $src/wfk7_v1.xdc
synth_design -top ${name}_top -part xc7k480tffg1156-1 -include_dirs [list $src]
opt_design
place_design
route_design
report_utilization -file $out/utilization_routed.txt
report_utilization -hierarchical -hierarchical_depth 2 -file $out/utilization_parts.txt
report_timing_summary -file $out/timing_summary.txt
report_route_status -file $out/route_status.txt
write_checkpoint -force $out/routed.dcp
set wns [get_property SLACK [get_timing_paths -max_paths 1 -setup]]; set whs [get_property SLACK [get_timing_paths -max_paths 1 -hold]]; set unrouted [llength [get_nets -hier -filter {ROUTE_STATUS == UNROUTED}]]
set f [open $out/timing_result.txt w]; puts $f "WNS $wns WHS $whs UNROUTED $unrouted MARK $mark"; close $f
puts "$name: WNS $wns  WHS $whs  unrouted nets $unrouted"
if {$wns eq "" || $whs eq "" || $wns < 0 || $whs < 0 || $unrouted > 0} { puts "$name: TIMING NOT MET (or nets unrouted): NO BITSTREAM WRITTEN. Do not load anything."; exit 2 }
write_bitstream -force $out/$name.bit
puts "$name: timing met, safe to load (SRAM only): $out/$name.bit"
