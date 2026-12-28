// xram_shapes_v1 - memory shapes to be tried on the Tang Nano 20K, all 32 bits wide, one address for read and write.
// The block RAMs get address, data and write enable at the falling clock edge (as xmem_store_v1, proven on the card).
`default_nettype none
module xram_block_v1 #(parameter AW = 5) (input wire clk, input wire [9:0] a, input wire we, input wire [31:0] d, output reg [31:0] q);
    (* ram_style = "block" *) reg [31:0] m [0:(1<<AW)-1];
    reg [AW-1:0] an; reg wn = 0; reg [31:0] dn;
    always @(negedge clk) begin an <= a[AW-1:0]; wn <= we; dn <= d; end
    always @(posedge clk) begin if (wn) m[an] <= dn; q <= m[an]; end
endmodule
module xram_lut_v1 #(parameter AW = 6) (input wire clk, input wire [9:0] a, input wire we, input wire [31:0] d, output reg [31:0] q);
    (* ram_style = "distributed" *) reg [31:0] m [0:(1<<AW)-1];
    always @(posedge clk) begin if (we) m[a[AW-1:0]] <= d; q <= m[a[AW-1:0]]; end
endmodule
`default_nettype wire
