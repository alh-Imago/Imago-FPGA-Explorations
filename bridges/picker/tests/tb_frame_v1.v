// test bench of in_frame_v1 and out_frame_v1 for one description (macro PARAMS_IN, PARAMS_OUT). stim.txt: "t a d" table, "b xx" byte, "q" silence, "o value ident seq" one reading to the OUT block. GAP 60, a byte every 6 clocks.
`timescale 1ns/1ps
module tb; reg clk = 0; always #5 clk = ~clk; reg rst = 1; reg we = 0; reg [3:0] ca = 0; reg [11:0] cd = 0; reg [7:0] b = 0; reg bv = 0; wire wv, eb, ej; wire [31:0] w; wire [2:0] ew; wire [3:0] en;
in_frame_v1 #(.GAP(24'd60), `PARAMS_IN) u(.clk(clk), .rst(rst), .cfg_we(we), .cfg_a(ca), .cfg_d(cd), .b(b), .bv(bv), .wv(wv), .word(w), .ev_bad(eb), .ev_why(ew), .ev_jump(ej), .ev_jn(en));
reg [23:0] v = 0; reg [10:0] id = 0; reg [15:0] sq = 0; reg ov = 0; wire wr, obv, ol, no; wire [7:0] ob; reg br = 0; wire [3:0] nn; integer since = 1000, shortp = 0;
out_frame_v1 #(.PAUSE(24'd30), `PARAMS_OUT) o(.clk(clk), .rst(rst), .value(v), .ident(id), .seq(sq), .wv(ov), .wr(wr), .b(ob), .bv(obv), .blast(ol), .br(br), .n_ok(), .ev_no(no), .ev_num(nn));
`ifdef HAND
wire hv, hb; wire [31:0] hw; `HAND #(.GAP(16'd60)) h(.clk(clk), .rst(rst), .cfg_we(we), .cfg_a(ca), .cfg_d(`HTAB), .b(b), .bv(bv), .wv(hv), .word(hw), .ev_bad(hb), .ev_why(), .ev_jump(), .ev_jn());
always @(posedge clk) begin if (hv) $display("H %0d %0d", hw[31:28], $signed(hw[23:0])); if (hb) $display("K"); end
`endif
integer f, r, x, y, z; reg [7:0] op; reg first = 1;
always @(posedge clk) begin since <= since + 1; if (ej) $display("J %0d", en); if (wv) $display("W %0d %0d", w[31:28], $signed(w[23:0])); if (eb) $display("X %0d", ew); if (no) $display("N %0d", nn);
  if (br && obv) begin if (first && since < 30) shortp = shortp + 1; first <= ol; if (ol) since <= 0; $display("%s %02x", ol ? "L" : "B", ob); end end
initial begin f = $fopen("stim.txt", "r"); repeat (3) @(negedge clk); rst = 0;
  while ($fscanf(f, " %c", op) == 1) case (op)
    "t": begin r = $fscanf(f, "%d %d", x, y); ca = x; cd = y; we = 1; @(negedge clk); we = 0; end
    "b": begin r = $fscanf(f, "%h", x); b = x; bv = 1; @(negedge clk); bv = 0; repeat (5) @(negedge clk); end
    "q": repeat (70) @(negedge clk);
    "o": begin r = $fscanf(f, "%d %d %d", x, y, z); while (!wr) begin br = 1; @(negedge clk); end br = 0; v = x; id = y; sq = z; ov = 1; @(negedge clk); ov = 0; repeat (3) @(negedge clk); while (!wr) begin br = ($random & 3) != 0; @(negedge clk); end br = 0; end
  endcase
  repeat (100) @(negedge clk); $display("E %0d", shortp); $finish; end
endmodule
