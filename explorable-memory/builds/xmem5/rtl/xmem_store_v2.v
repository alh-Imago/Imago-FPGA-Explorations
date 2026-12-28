// xmem_store_v2 - block RAM 32 bits wide, one address for read and write, NB block RAMs of 512 words
// (or one of fewer words when AW < 9). The word is on q one clock after the address.
// Full depth proven on the Tang Nano 20K by build xram1 (xram1-2). Address, data and write enable are passed on at the
// falling clock edge, as in xmem_store_v1, for the hold time of the block RAM's pins.
`default_nettype none
module xmem_store_v2 #(parameter NB = 4, parameter AW = 11)
  (input wire clk, input wire [AW-1:0] a, input wire we, input wire [31:0] wd, output wire [31:0] q);
  localparam WA = (AW < 9) ? AW : 9;
  reg [AW-1:0] a_n; reg we_n = 1'b0; reg [31:0] wd_n;
  always @(negedge clk) begin a_n <= a; we_n <= we; wd_n <= wd; end
  wire [4:0] bank = a_n >> WA; reg [4:0] bank_q; always @(posedge clk) bank_q <= bank;
  wire [32*NB-1:0] all; genvar g;
  generate for (g = 0; g < NB; g = g + 1) begin : bk
    (* ram_style = "block" *) reg [31:0] m [0:(1<<WA)-1]; reg [31:0] qq;
    always @(posedge clk) begin if (we_n && bank == g) m[a_n[WA-1:0]] <= wd_n; qq <= m[a_n[WA-1:0]]; end
    assign all[32*g +: 32] = qq;
  end endgenerate
  assign q = all[32*bank_q +: 32];
endmodule
`default_nettype wire
