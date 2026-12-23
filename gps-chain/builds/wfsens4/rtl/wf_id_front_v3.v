// wf_id_front_v3.v (build wfsens3): wf_id_front_v2.v (build wfsens2, left as it ran on the card) with two parameters for JOBS PER ID: JOBMASK (16 bits, bit i = 1: id i is a job id) and JSLOT (the key slot, 5 bits, of the S-Core route).
//   A word whose id is a job id gets the key {JSLOT} (the route that ends at the S-Core input, the sink whose table word the host sets to ID 0x10 + JSLOT), whatever the member counter says, and the counter of that id is not advanced; the data frame is the word unchanged
//   (the adapter wf_sc_adapter_v4 reads the id from it and chooses the job). All other ids as v2 (MB member bits, round robin). JOBMASK = 0: identical to v2.
`default_nettype none
module wf_id_front_v3 #(parameter MB = 0, parameter [15:0] JOBMASK = 16'h0000, parameter [4:0] JSLOT = 5'd0) (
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
  wire isjob = JOBMASK[wordnow[31:28]];
  wire [4:0] klow0 = (MB == 0) ? {1'b0, wordnow[31:28]} : ((member5 << IDB) | {{(5-IDB){1'b0}}, id_w});
  wire [4:0] klow = isjob ? JSLOT : klow0;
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
          if (MB != 0 && !isjob) cnt[id_w] <= cnt[id_w] + 1'b1;
        end
      end
    end
  end
endmodule
`default_nettype wire
