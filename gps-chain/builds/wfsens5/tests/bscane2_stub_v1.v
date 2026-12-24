// bscane2_stub_v1.v (build wfsens5): a do-nothing stand-in for Xilinx BSCANE2, only so that the test top can be compile-checked with iverilog. Not used in Vivado.
module BSCANE2 #(parameter integer JTAG_CHAIN = 1) (output wire CAPTURE, DRCK, RESET, RUNTEST, SEL, SHIFT, TCK, TDI, TMS, UPDATE, input wire TDO);
    assign {CAPTURE, DRCK, RESET, RUNTEST, SEL, SHIFT, TCK, TDI, TMS, UPDATE} = 10'd0;
endmodule
