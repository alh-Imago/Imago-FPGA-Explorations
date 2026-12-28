// xmem_store_v1 - wf_bram_v1 with its address, data and write enable passed on at the falling clock edge.
// Seen from outside it behaves exactly like wf_bram_v1 (word on q one clock after the address).
// Why: the block RAM's address pins on this chip have a hold requirement that nextpnr could not meet from
// rising-edge registers (120 violations here; the same finding is in the core repository, #2076). Changing the
// pins half a clock away from the edge that reads them gives about 18 ns of margin at 27 MHz.
`default_nettype none
module xmem_store_v1 #(parameter NB = 31, parameter AW = 10)
  (input wire clk, input wire [AW-1:0] a, input wire we, input wire [31:0] wd, output wire [31:0] q);
  reg [AW-1:0] a_n; reg we_n = 1'b0; reg [31:0] wd_n;
  always @(negedge clk) begin a_n <= a; we_n <= we; wd_n <= wd; end
  wf_bram_v1 #(.NB(NB), .AW(AW)) ram (.clk(clk), .a(a_n), .we(we_n), .wd(wd_n), .q(q));
endmodule
`default_nettype wire
