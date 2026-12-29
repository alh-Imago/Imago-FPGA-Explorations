// wf_id_front_v5.v (build wfstk1): wf_id_front_v4.v (left as it ran on the card) with ONE change: GROUP = 1 lets the front end look at the GROUP of a word, bits 27:24, instead of its channel, bits 31:28 (Alan, 29 Dec 2026: the low bits still guide, as grouped values).
//   A name has 8 bits: {channel in the group, group}. A wirefab that shares out to others looks at the group only, the last one at the channel only, so each needs a table of 16 and not of 256. With GROUP = 0 it is wf_id_front_v4.
//   The group stands where the protocol code (27:25) and the spare bit (24) were; so the protocol check (entry bit 15) must be off where groups are used.
// Was: wf_id_front_v4.v (build wfsens4): wf_id_front_v3.v (build wfsens3, on the card) with the id table: the key of a word is made from the table entry of its id (t_id -> t_entry, wf_idtable_v2) instead of the build-time parameters MB, JOBMASK, JSLOT.
//   kind 0 (sink group): key = slot + member * (32 >> mb), member = count of earlier kind-0 words of that id modulo 2**mb (mb 0..3: 1, 2, 4 or 8 sinks in turn);  kind 1 (S-Core job): key = slot (the route that ends at the S-Core input), counter not advanced;
//   kind 3 and kind 2 (reserved): key = slot (the CATCH-ALL slot), the word is counted in n_drop. The grid waits for a result for every word (its host state machine times out and raises its error flag otherwise), so a word is never swallowed: it goes to the catch-all sink the host has set up.
//   Protocol check (entry bit 15): a word whose bits 27:25 differ from the entry's protocol code is COUNTED in n_prot and routed as the entry says.
//   With the table loaded as wfsens3's build-time values (kind 0, mb 1, slot = id, for ids 4 to 15; kind 1, slot 0 for ids 0 to 3) it behaves as wf_id_front_v3 (test tb_front_v4_v1.v).
`default_nettype none
module wf_id_front_v5 #(parameter GROUP = 0) (
   input wire clk, input wire rst,
   input wire in_vld, input wire in_bit, input wire in_tail, output wire in_ready,
   input wire out_rewind, input wire out_adv, output wire out_bit, output wire out_tail,
   output wire [3:0] t_id, input wire [31:0] t_entry,
   output reg res_ready, output reg [15:0] n_win, output reg [15:0] n_cfg, output reg [15:0] n_bad, output reg [15:0] n_drop, output reg [15:0] n_prot);
  reg [31:0] sh; reg [4:0] bc; reg [31:0] key, dat; reg phase; reg [15:0] oidx;
  reg [2:0] cnt [0:15];
  integer ii;
  assign in_ready = 1'b1;
  wire [31:0] full = {in_bit, sh[31:1]};
  wire [31:0] wordnow = (bc == 5'd31) ? full : (full >> (5'd31 - bc));
  assign out_bit = phase ? dat[oidx[4:0]] : key[oidx[4:0]];
  assign out_tail = (oidx[4:0] == 5'd31);
  assign t_id = GROUP ? wordnow[27:24] : wordnow[31:28];
  wire [1:0] kind = t_entry[31:30]; wire [1:0] mb = t_entry[25:24]; wire [2:0] pcode = t_entry[23:21]; wire [4:0] slot = t_entry[20:16]; wire pchk = t_entry[15];
  wire [2:0] mmask = (3'd1 << mb) - 3'd1; wire [2:0] member = cnt[t_id] & mmask;
  wire [4:0] mkey = slot + ({2'b00, member} << (3'd5 - {1'b0, mb}));             // slot + member * (32 >> mb)
  wire [4:0] klow = (kind == 2'd0) ? mkey : slot;
  wire is_drop = (kind == 2'd2) || (kind == 2'd3);
  wire pmis = pchk && (wordnow[27:25] != pcode);
  initial begin sh = 0; bc = 0; key = 0; dat = 0; phase = 0; res_ready = 0; oidx = 0; n_win = 0; n_cfg = 0; n_bad = 0; n_drop = 0; n_prot = 0; for (ii = 0; ii < 16; ii = ii + 1) cnt[ii] = 0; end
  always @(posedge clk) begin
    if (rst) begin phase <= 0; res_ready <= 0; bc <= 0; oidx <= 0; n_win <= 0; n_cfg <= 0; n_bad <= 0; n_drop <= 0; n_prot <= 0; for (ii = 0; ii < 16; ii = ii + 1) cnt[ii] <= 0; end
    else begin
      if (out_rewind) oidx <= 16'd0; else if (out_adv) oidx <= oidx + 16'd1;
      if (res_ready && out_adv && out_tail) begin if (phase) begin res_ready <= 1'b0; phase <= 1'b0; end else phase <= 1'b1; end
      if (in_vld) begin
        sh <= full; bc <= bc + 5'd1;
        if (bc == 5'd31 || in_tail) begin
          bc <= 5'd0; key <= {16'd0, 8'd0, 3'd0, klow}; dat <= wordnow; phase <= 1'b0; res_ready <= 1'b1; n_win <= n_win + 16'd1;
          if (kind == 2'd0) cnt[t_id] <= cnt[t_id] + 3'd1;
          if (is_drop) n_drop <= n_drop + 16'd1;
          if (pmis) n_prot <= n_prot + 16'd1;
        end
      end
    end
  end
endmodule
`default_nettype wire
