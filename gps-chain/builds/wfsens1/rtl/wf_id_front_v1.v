// wf_id_front_v1.v (build wfsens1): ID-KEYED FRONT END. Same frame interface as the detector adapters (wf_hexn_gps_v4 etc.), but no detector: the key is the CHANNEL ID in bits [31:28] of the word, and the data frame is the word itself.
//   IN : 32-bit frames, LSB first, tail on bit 31 (a shorter frame is right-aligned as in wf_hexn_gps_v3). Every word is data (no configuration frames, n_cfg stays 0).
//   OUT: key {16'd0, 8'd0, 4'd0, id[3:0]} then the data frame = the word. The route memory (--rsel 4) keeps 16 key slots, the key's low nibble picks the slot, so the 16 ids fill the 16 slots exactly:
//        the host writes ID = 0x10 + id into the table word of the sink that is to serve that id (page 1, as in step 6), nothing else. No rotation of members in this version (the key has no free bit).
//   The result is ready in the clock after the tail, like the 'none' path of wf_hexn_gps_v4.
`default_nettype none
module wf_id_front_v1 (
   input wire clk, input wire rst,
   input wire in_vld, input wire in_bit, input wire in_tail, output wire in_ready,
   input wire out_rewind, input wire out_adv, output wire out_bit, output wire out_tail,
   output reg res_ready, output reg [15:0] n_win, output reg [15:0] n_cfg, output reg [15:0] n_bad);
  reg [31:0] sh; reg [4:0] bc; reg [31:0] key, dat; reg phase; reg [15:0] oidx;
  assign in_ready = 1'b1;
  wire [31:0] full = {in_bit, sh[31:1]};
  wire [31:0] wordnow = (bc == 5'd31) ? full : (full >> (5'd31 - bc));
  assign out_bit = phase ? dat[oidx[4:0]] : key[oidx[4:0]];
  assign out_tail = (oidx[4:0] == 5'd31);
  initial begin sh = 0; bc = 0; key = 0; dat = 0; phase = 0; res_ready = 0; oidx = 0; n_win = 0; n_cfg = 0; n_bad = 0; end
  always @(posedge clk) begin
    if (rst) begin phase <= 0; res_ready <= 0; bc <= 0; oidx <= 0; n_win <= 0; n_cfg <= 0; n_bad <= 0; end
    else begin
      if (out_rewind) oidx <= 16'd0; else if (out_adv) oidx <= oidx + 16'd1;
      if (res_ready && out_adv && out_tail) begin if (phase) begin res_ready <= 1'b0; phase <= 1'b0; end else phase <= 1'b1; end
      if (in_vld) begin
        sh <= full; bc <= bc + 5'd1;
        if (bc == 5'd31 || in_tail) begin
          bc <= 5'd0; key <= {16'd0, 8'd0, 4'd0, wordnow[31:28]}; dat <= wordnow; phase <= 1'b0; res_ready <= 1'b1; n_win <= n_win + 16'd1;
        end
      end
    end
  end
endmodule
`default_nettype wire
