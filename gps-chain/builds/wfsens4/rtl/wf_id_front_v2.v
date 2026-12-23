// wf_id_front_v2.v (build wfsens2): wf_id_front_v1.v (left as it ran on the card, wfsens1-3) with ONE parameter MB (member bits, 0 to 3, default 0 = v1): SEVERAL SINKS PER ID.
//   Key low bits = {member[MB-1:0], id[IDB-1:0]} with IDB = 4 for MB 0 or 1, 5 - MB for MB 2 or 3 (so MB + IDB = 5 for MB >= 1, 32 stored routes: grid made with gen_grid_v54.py --rsel 5).
//   MB 1: 16 ids x 2 sinks. MB 2: 8 ids x 4 sinks (id = word bits [30:28]; bit 31 is ignored, so ids 8..15 alias onto 0..7). MB 3: 4 ids x 8 sinks.
//   The member of an id is a per-id counter that counts up (modulo 2**MB) at every word of that id: the words of one id go to its sinks in turn (round robin). The counters are zero at power-up (and at reset) and are NOT cleared between host runs: a second run continues the rotation.
//   MB 0: the key is {16'd0, 8'd0, 4'd0, id[3:0]} exactly as v1 (bit 4 of the key is 0), no counters.
//   Everything else (frame interface, data frame = the word unchanged, result ready the clock after the tail) as v1.
`default_nettype none
module wf_id_front_v2 #(parameter MB = 0) (
   input wire clk, input wire rst,
   input wire in_vld, input wire in_bit, input wire in_tail, output wire in_ready,
   input wire out_rewind, input wire out_adv, output wire out_bit, output wire out_tail,
   output reg res_ready, output reg [15:0] n_win, output reg [15:0] n_cfg, output reg [15:0] n_bad);
  localparam IDB = (MB <= 1) ? 4 : (5 - MB);
  localparam NID = 1 << IDB;
  localparam MBE = (MB == 0) ? 1 : MB;
  reg [31:0] sh; reg [4:0] bc; reg [31:0] key, dat; reg phase; reg [15:0] oidx;
  reg [MBE-1:0] cnt [0:NID-1];
  integer ii;
  assign in_ready = 1'b1;
  wire [31:0] full = {in_bit, sh[31:1]};
  wire [31:0] wordnow = (bc == 5'd31) ? full : (full >> (5'd31 - bc));
  assign out_bit = phase ? dat[oidx[4:0]] : key[oidx[4:0]];
  assign out_tail = (oidx[4:0] == 5'd31);
  wire [IDB-1:0] id_w = wordnow[28 +: IDB];
  wire [4:0] member5 = (MB == 0) ? 5'd0 : {{(5-MBE){1'b0}}, cnt[id_w]};
  wire [4:0] klow = (MB == 0) ? {1'b0, wordnow[31:28]} : ((member5 << IDB) | {{(5-IDB){1'b0}}, id_w});
  initial begin sh = 0; bc = 0; key = 0; dat = 0; phase = 0; res_ready = 0; oidx = 0; n_win = 0; n_cfg = 0; n_bad = 0; for (ii = 0; ii < NID; ii = ii + 1) cnt[ii] = 0; end
  always @(posedge clk) begin
    if (rst) begin phase <= 0; res_ready <= 0; bc <= 0; oidx <= 0; n_win <= 0; n_cfg <= 0; n_bad <= 0; for (ii = 0; ii < NID; ii = ii + 1) cnt[ii] <= 0; end
    else begin
      if (out_rewind) oidx <= 16'd0; else if (out_adv) oidx <= oidx + 16'd1;
      if (res_ready && out_adv && out_tail) begin if (phase) begin res_ready <= 1'b0; phase <= 1'b0; end else phase <= 1'b1; end
      if (in_vld) begin
        sh <= full; bc <= bc + 5'd1;
        if (bc == 5'd31 || in_tail) begin
          bc <= 5'd0; key <= {16'd0, 8'd0, 3'd0, klow}; dat <= wordnow; phase <= 1'b0; res_ready <= 1'b1; n_win <= n_win + 16'd1;
          if (MB != 0) cnt[id_w] <= cnt[id_w] + 1'b1;
        end
      end
    end
  end
endmodule
`default_nettype wire
