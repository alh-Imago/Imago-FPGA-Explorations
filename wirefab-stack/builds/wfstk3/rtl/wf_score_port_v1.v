// wf_score_port_v1.v (build wfstk3): an S-Core on an out of a wirefab. Words for it wait in a queue of 16, so the wirefab goes on working while a job runs (a job takes some 47,000 clocks, a word in the wirefab some 1,900; in the builds before, the wirefab stood still).
// Each word goes bit by bit into the adapter that has run on the card (wf_sc_adapter_v5), the answer comes back bit by bit, gets the NAME that the table has for the channel it came from, and leaves as a new word for the entrance of the first wirefab.
// The table is a wf_idtable_v2 of its own, looked up by the channel (bits 31:28): kind 1 and the job number as ever; bits [8:0] of the entry, unused until now: {name given, group, channel} of the answer.
// To the PC as a record (stage = STAGE): a word without a job (cell 15, flag 0), a job that ended with a fault (cell = its code, flag 0), an answer without a name (cell 0, no flag; the word is the answer).
// No standstill: answers enter before everything else, and a next word is only taken while there is a place for its answer. The entrance keeps two places free for answers (wf_joint_v2): others would take the place while a job runs, and as the wirefab can have a second word on its way when this queue closes, a word taken here does not always let one leave the entrance (tests/standstill_v1.py).
`default_nettype none
module wf_score_port_v1 #(parameter [7:0] STAGE = 8'd2) (input wire clk, input wire rst, input wire on,
    input wire wr, input wire [31:0] wd, output wire room,
    output reg in_vld, output wire in_bit, output wire in_tail, input wire in_ready, output reg out_rewind, output wire out_adv, input wire out_bit, input wire res_ready, input wire ad_busy, input wire [3:0] ad_err,
    output wire [3:0] q_id, input wire [31:0] q_entry,
    output wire av, output wire [31:0] aw, input wire ar, output reg rv, output reg [55:0] rd, input wire rt, output wire active, output wire over);
    wire qv, aroom, o1, o2; wire [31:0] qw; reg pop, awr; reg [31:0] sh, w, awd; reg [5:0] n; reg [2:0] st; reg seen;
    wf_joint_v1 #(.AW(4)) q (.clk(clk), .rst(rst), .wr(wr), .wd(wd), .room(room), .v(qv), .q(qw), .rd(pop), .peak(), .over(o1));
    wf_joint_v1 #(.AW(2)) a (.clk(clk), .rst(rst), .wr(awr), .wd(awd), .room(aroom), .v(av), .q(aw), .rd(ar), .peak(), .over(o2));
    assign over = o1 | o2; assign in_bit = sh[0]; assign in_tail = (n == 6'd31); assign q_id = w[31:28]; assign out_adv = (st == 5); assign active = (st != 0) || qv || av || awr || rv;
    localparam IDLE = 0, LOOK = 1, PUT = 2, RUN = 3, REW = 4, GET = 5, NAME = 6;
    always @(posedge clk) begin
        pop <= 0; awr <= 0; out_rewind <= 0; if (rt) rv <= 0;
        if (rst) begin st <= IDLE; in_vld <= 0; rv <= 0; n <= 0; seen <= 0; end
        else case (st)
            IDLE: if (on && qv && !pop && aroom && !av && !awr && !rv) begin w <= qw; sh <= qw; pop <= 1; st <= LOOK; end
            LOOK: if (q_entry[31:30] != 2'd1) begin rv <= 1; rd <= {STAGE, 8'd15, 8'd1, w}; st <= IDLE; end else if (in_ready) begin in_vld <= 1; n <= 0; seen <= 0; st <= PUT; end
            PUT: begin sh <= sh >> 1; n <= n + 1'b1; if (n == 6'd31) begin in_vld <= 0; st <= RUN; end end
            RUN: begin
                if (ad_busy) seen <= 1;
                if (res_ready) begin out_rewind <= 1; st <= REW; end
                else if (seen && !ad_busy) begin if (ad_err != 0) begin rv <= 1; rd <= {STAGE, 4'd0, ad_err, 8'd1, w}; end st <= IDLE; end      // no fault and no answer: the job wants more words
            end
            REW: begin n <= 0; if (!out_rewind) st <= GET; end
            GET: begin sh <= {out_bit, sh[31:1]}; n <= n + 1'b1; if (n == 6'd31) st <= NAME; end
            NAME: begin if (q_entry[8]) begin awr <= 1; awd <= {q_entry[3:0], q_entry[7:4], sh[23:0]}; end else begin rv <= 1; rd <= {STAGE, 8'd0, 8'd0, sh}; end st <= IDLE; end
            default: st <= IDLE;
        endcase
    end
endmodule
`default_nettype wire
