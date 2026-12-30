// SIMULATION ONLY: BSCANE2 driven from the C++ harness (sim_main_v1.cpp), one per user register
module BSCANE2 #(parameter JTAG_CHAIN = 1) (output reg CAPTURE, output reg DRCK, output RESET, output RUNTEST, output reg SEL, output reg SHIFT, output TCK, output reg TDI, output TMS, output UPDATE, input TDO);
    import "DPI-C" function int jt_get(input int chain, input int tdo);
    assign RESET = 0; assign RUNTEST = 0; assign TCK = 0; assign TMS = 0; assign UPDATE = 0;
    integer v; initial begin CAPTURE = 0; DRCK = 0; SEL = 0; SHIFT = 0; TDI = 0; end
    always @(posedge simtop.SYS_CLK) begin v = jt_get(JTAG_CHAIN, {31'd0, TDO}); CAPTURE <= v[0]; DRCK <= v[1]; SEL <= v[2]; SHIFT <= v[3]; TDI <= v[4]; end
endmodule
module simtop (input SYS_CLK, output [2:0] led); `TOP #(.CPB(16), .RXGAP(176), .TICK(400), .SCGAP(64)) top (.SYS_CLK(SYS_CLK), .led(led)); endmodule
