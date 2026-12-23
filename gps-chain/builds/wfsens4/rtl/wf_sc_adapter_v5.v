// wf_sc_adapter_v5.v (build wfsens4): wf_sc_adapter_v4.v (build wfsens3, on the card) with the job table in the HOST-LOADED id table instead of build-time parameters: the id (bits 31:28) of the arriving word gives the entry (t_id -> t_entry2, bits 29:26 = job number), the job number gives the three addresses IN_BASE, LEN_A and script (t_job -> t_in_base, t_len_a, t_script).
// Everything else is v4. OUT_BASE stays a parameter. With the table loaded as wfsens3's build-time values it behaves as v4 (test tb_adapter_v5_v1.v).
`default_nettype none
module wf_sc_adapter_v5 #(parameter [20:0] OUT_BASE = 21'h001000, parameter OUTMAX = 32)
  (input wire clk, input wire rst,
   input wire in_vld, input wire in_bit, input wire in_tail, output wire in_ready,
   input wire out_rewind, input wire out_adv, output wire out_bit, output wire out_tail,
   output reg f_v, output reg f_we, output reg [20:0] f_a, output reg [31:0] f_wd, input wire f_rdy, input wire f_ack, input wire [31:0] f_ack_d,
   output reg bs_start, output wire [20:0] bs_a, input wire bs_busy, input wire bs_done, input wire [3:0] bs_err,
   output wire [3:0] t_id, input wire [31:0] t_entry2, output wire [3:0] t_job, input wire [20:0] t_in_base, input wire [20:0] t_len_a, input wire [20:0] t_script,
   output reg busy, output reg res_ready, output reg [3:0] err_code, output reg [15:0] in_words);
  localparam IW = (OUTMAX <= 2) ? 1 : $clog2(OUTMAX);
  localparam [3:0] S_COL = 0, S_WQ = 1, S_WA = 2, S_LQ = 3, S_LA = 4, S_ST = 5, S_RUN = 6, S_OQ = 7, S_OA = 8, S_RQ = 9, S_RA = 10;
  reg [3:0] st; reg [31:0] sh; reg [4:0] bc; reg saw_busy; reg [15:0] to; reg [7:0] ridx, nout;
  reg [31:0] res [0:OUTMAX-1];
  reg [15:0] oidx; reg [7:0] res_words;
  integer ii;
  reg [3:0] jsel;
  wire [20:0] LEN_A = t_len_a;
  assign bs_a = t_script;
  assign in_ready = (st == S_COL);
  wire [31:0] full = {in_bit, sh[31:1]};
  wire [31:0] wnow = (bc == 5'd31) ? full : (full >> (5'd31 - bc));
  assign t_id = wnow[31:28];
  wire [3:0] jnew = t_entry2[29:26];                 // the job of the id of the word that has just been completed (from the table)
  wire [3:0] jcur = (in_words == 16'd0) ? jnew : jsel;
  assign t_job = (st == S_COL) ? jcur : jsel;
  assign out_bit = res[oidx[IW+4:5]][oidx[4:0]];
  assign out_tail = (oidx[4:0] == 5'd31);
  wire out_last = (oidx == {res_words, 5'd0} - 16'd1);
  initial begin jsel = 0; st = S_COL; f_v = 0; f_we = 0; bs_start = 0; busy = 0; res_ready = 0; err_code = 0; in_words = 0; oidx = 0; res_words = 1; bc = 0; for (ii = 0; ii < OUTMAX; ii = ii + 1) res[ii] = 32'd0; end
  always @(posedge clk) begin
    bs_start <= 1'b0;
    if (rst) begin st <= S_COL; f_v <= 0; busy <= 0; res_ready <= 0; err_code <= 0; in_words <= 0; bc <= 0; oidx <= 0; end
    else begin
      if (out_rewind) oidx <= 16'd0; else if (out_adv) oidx <= oidx + 16'd1;
      if (res_ready && out_adv && out_last) res_ready <= 1'b0;
      case (st)
        S_COL: if (in_vld) begin
            if (in_words == 16'd0 && bc == 5'd0) err_code <= 4'd0;
            sh <= full; bc <= bc + 5'd1;
            if (bc == 5'd31 || in_tail) begin
              if (in_words == 16'd0) jsel <= jnew;
              if (bc != 5'd31) err_code <= 4'd1;
              st <= S_WQ; f_v <= 1; f_we <= 1; f_a <= t_in_base + in_words; f_wd <= (bc == 5'd31) ? full : (full >> (5'd31 - bc)); bc <= 5'd0; busy <= 1;
            end
          end
        S_WQ: if (f_rdy) begin f_v <= 0; st <= S_WA; end
        S_WA: if (f_ack) begin in_words <= in_words + 16'd1; st <= S_LQ; f_v <= 1; f_we <= 0; f_a <= LEN_A; end
        S_LQ: if (f_rdy) begin f_v <= 0; st <= S_LA; end
        S_LA: if (f_ack) begin
            if (in_words >= f_ack_d[15:0]) begin if (in_words > f_ack_d[15:0]) err_code <= 4'd2; st <= S_ST; end
            else begin st <= S_COL; busy <= 0; end
          end
        S_ST: begin bs_start <= 1'b1; saw_busy <= 0; to <= 0; st <= S_RUN; end
        S_RUN: begin
          to <= to + 16'd1;
          if (bs_busy) saw_busy <= 1'b1;
          if (saw_busy && bs_done && !bs_busy) begin
            if (bs_err != 4'd0) begin err_code <= 4'd4 + bs_err; busy <= 0; st <= S_COL; in_words <= 0; end
            else begin st <= S_OQ; f_v <= 1; f_we <= 0; f_a <= LEN_A + 21'd2; end
          end else if (!saw_busy && to == 16'hFFFF) begin err_code <= 4'd3; busy <= 0; st <= S_COL; in_words <= 0; end
        end
        S_OQ: if (f_rdy) begin f_v <= 0; st <= S_OA; end
        S_OA: if (f_ack) begin
            if (f_ack_d == 32'd0) begin busy <= 0; st <= S_COL; in_words <= 0; res_words <= 8'd1; res_ready <= 1'b1; end   // a job with no output words: nothing to read, the host sees res_ready and an empty frame
            else begin
              nout <= (f_ack_d > OUTMAX) ? OUTMAX : f_ack_d[7:0]; res_words <= (f_ack_d > OUTMAX) ? OUTMAX : f_ack_d[7:0]; if (f_ack_d > OUTMAX) err_code <= 4'd5;
              ridx <= 0; st <= S_RQ; f_v <= 1; f_we <= 0; f_a <= OUT_BASE;
            end
          end
        S_RQ: if (f_rdy) begin f_v <= 0; st <= S_RA; end
        S_RA: if (f_ack) begin
          res[ridx[IW-1:0]] <= f_ack_d;
          if (ridx == nout - 8'd1) begin st <= S_COL; res_ready <= 1'b1; busy <= 0; in_words <= 0; end
          else begin ridx <= ridx + 8'd1; st <= S_RQ; f_v <= 1; f_we <= 0; f_a <= OUT_BASE + ridx + 21'd1; end
        end
        default: st <= S_COL;
      endcase
    end
  end
endmodule
`default_nettype wire
