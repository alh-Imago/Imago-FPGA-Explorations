// xmem_unit_v1 - the explorable memory beside a wirefab grid: listens to the word arriving at the selected sink, keeps it, and
// gives the blocks to the PC over a byte link (JTAG user register 4).
//
// The grid runs one word at a time (about 1,900 clocks each), so one double buffer behind the grid's sink selector serves all
// sinks, and the grid is only listened to: nothing goes back into it. If a third word came before the first is stored it would be
// lost and counted (n_over); one word takes the memory 200 clocks at the very most, so that is not expected.
//
// Kept: words arriving at any sink except the grid's inner inputs SKIP1 and SKIP2 (the front end's and the S-Core's), so each
// reading once, at its final sink; S-Core answers at the return sink RETS too. The front end (source cell FRONT) also sends a small word
// to RETS before each reading, the slot its table named; it is no reading and is left out, and only its source cell tells it apart.
// Row (command M): 0 = the low four bits of the sink's ID, as the sweep hands it out from the sink table; a sink without an ID
// (the return sink) uses the word's channel. 1 = always the word's channel, bits 31:28. n_diff counts words where the two differ.
//
// Commands (numbers low byte first):
//   'V'          -> 'V' "XMEM6   " blocks(1) words per block(1)
//   'C'          -> '.'  clear the memory, time back to 0 (1 tick = TICK clocks = 1 ms)
//   'M' m        -> '.'  how the row is chosen; stays until changed
//   'S'          -> 'S' now(4) waiting(1) lost_rows(2) flags(1: bit 0 tick overrun) words(4) short(2) over(2) diff(2)
//   'B'          -> 'B' waiting(1), and if not 0: block(2), 118 words(472), sum of block and word bytes(2)
//   'K' block(2) -> '.' block freed, '!' it is not the oldest one
//   anything else -> '?'
`default_nettype none
module xmem_unit_v1 #(parameter integer NBLK = 34, parameter integer AW = 12, parameter integer NEG = 0, parameter integer TICK = 50000,
    parameter [7:0] SKIP1 = 8'd10, parameter [7:0] SKIP2 = 8'd113, parameter [7:0] RETS = 8'd127, parameter [7:0] FRONT = 8'd9) (
    input wire clk, input wire rst,
    input wire tap_clr, input wire tap_vld, input wire tap_bit, input wire tap_tail, input wire [7:0] tap_cell, input wire [7:0] tap_src,
    input wire tap_kid_we, input wire [7:0] tap_kid_cell, input wire [8:0] tap_kid,
    input wire [7:0] rb_data, input wire rb_valid, output reg [7:0] tb_data, output reg tb_send, input wire tb_busy,
    output wire trouble);
    // everything from the grid is registered first, so that no path of the grid gets longer
    reg clr1 = 0, vld1 = 0, bit1 = 0, tail1 = 0, kwe1 = 0; reg [7:0] cell1 = 0, src1 = 0, kc1 = 0; reg [8:0] k1 = 0;
    always @(posedge clk) begin clr1 <= tap_clr; vld1 <= tap_vld; bit1 <= tap_bit; tail1 <= tap_tail; cell1 <= tap_cell; src1 <= tap_src; kwe1 <= tap_kid_we; kc1 <= tap_kid_cell; k1 <= tap_kid; end
    // the sinks' IDs, by cell
    reg [8:0] kidm [0:255]; reg [255:0] kset = 0; reg [8:0] kid = 0; reg skip = 1; reg clr2 = 0, vld2 = 0, bit2 = 0, tail2 = 0;
    always @(posedge clk) begin
        if (kwe1) kidm[kc1] <= k1;
        if (rst) kset <= 0; else if (kwe1) kset[kc1] <= 1'b1;
        kid <= kset[cell1] ? kidm[cell1] : 9'd0; skip <= (cell1 == SKIP1) || (cell1 == SKIP2) || (cell1 == RETS && src1 == FRONT);
        clr2 <= clr1; vld2 <= vld1; bit2 <= bit1; tail2 <= tail1;
    end
    // double buffer
    reg [31:0] sh = 0; reg [4:0] bc = 0; reg h = 0; reg [27:0] w = 0; reg by_word = 0; reg clear = 0; wire ready; wire mrst = rst | clear;
    reg [31:0] n_words = 0; reg [15:0] n_short = 0, n_over = 0, n_diff = 0;
    wire bitin = vld2 && !skip; wire [31:0] full = {bit2, sh[31:1]};
    wire [3:0] row = (kid[8] && !by_word) ? kid[3:0] : full[31:28];
    always @(posedge clk) begin
        if (h && ready) h <= 0;
        if (mrst) begin bc <= 0; h <= 0; n_words <= 0; n_short <= 0; n_over <= 0; n_diff <= 0; end
        else if (bitin) begin
            sh <= full; bc <= bc + 5'd1;
            if (bc == 5'd31) begin
                if (h && !ready) n_over <= n_over + 16'd1; else begin w <= {row, full[23:0]}; h <= 1; end
                n_words <= n_words + 32'd1; if (kid[8] && kid[3:0] != full[31:28]) n_diff <= n_diff + 16'd1;
            end else if (tail2) begin bc <= 0; n_short <= n_short + 16'd1; end
        end else if (clr2 && bc != 0) begin bc <= 0; n_short <= n_short + 16'd1; end
    end
    // time
    reg [16:0] tc = 0; reg tick = 0;
    always @(posedge clk) begin tick <= 0; if (mrst) tc <= 0; else if (tc == TICK - 1) begin tc <= 0; tick <= 1; end else tc <= tc + 17'd1; end
    // the memory
    wire [7:0] waiting; wire [12:0] rd_blk; reg [6:0] rw = 0; wire [31:0] rd; wire rd_ok, terr; reg kfree = 0; wire [31:0] now; wire [15:0] lost;
    xmem_live_v5 #(.NEG(NEG), .NBLK(NBLK), .AW(AW)) mem (.clk(clk), .rst(mrst), .tick(tick), .in_valid(h), .in_ready(ready), .in_sensor(w[27:24]), .in_value(w[23:0]),
        .waiting(waiting), .rd_blk(rd_blk), .rd_word(rw), .rd_data(rd), .rd_ok(rd_ok), .free(kfree), .now(now), .lost_rows(lost), .tick_err(terr));
    assign trouble = terr | (n_over != 0);      // not lost rows: they are normal once nobody reads any more

    // commands
    localparam IDLE = 0, ARG = 1, RUN = 2, SEND = 3, W1 = 4, W2 = 5, PUT = 6;
    reg [2:0] st = IDLE; reg [7:0] cmd = 0, a0 = 0, a1 = 0, wq = 0; reg two = 0, got = 0; reg [8:0] ti = 0, tn = 0; reg [15:0] sum = 0; reg [159:0] sq = 0; reg [7:0] txb;
    localparam [63:0] NAME = "XMEM6   "; wire [8:0] bi = ti - 9'd4; wire data = (cmd == "B") && (ti >= 4) && (ti < 476); wire good = (waiting != 0) && ({a1, a0} == {3'd0, rd_blk});
    always @* begin
        txb = cmd;
        if (ti != 0) case (cmd)
            "V": txb = (ti <= 8) ? NAME[8*(8 - ti) +: 8] : (ti == 9) ? NBLK : 8'd118;
            "S": txb = sq[8*(ti - 1) +: 8];
            default: case (ti) 1: txb = wq; 2: txb = rd_blk[7:0]; 3: txb = {3'd0, rd_blk[12:8]}; 476: txb = sum[7:0]; 477: txb = sum[15:8]; default: txb = rd[8*bi[1:0] +: 8]; endcase
        endcase
    end
    always @(posedge clk) begin
        clear <= 0; kfree <= 0; tb_send <= 0;
        if (rst) begin st <= IDLE; by_word <= 0; end
        else case (st)
        IDLE: if (rb_valid) begin
                  cmd <= rb_data; got <= 0; ti <= 0; tn <= 1; sum <= 0; two <= (rb_data == "K");
                  st <= (rb_data == "K" || rb_data == "M") ? ARG : RUN;
              end
        ARG:  if (rb_valid) begin if (got) a1 <= rb_data; else a0 <= rb_data; got <= 1; if (got || !two) st <= RUN; end
        RUN:  begin
                  st <= SEND; wq <= waiting; sq <= {8'd0, n_diff, n_over, n_short, n_words, 7'd0, terr, lost, waiting, now};
                  case (cmd)
                  "V": tn <= 11;
                  "S": tn <= 19;
                  "B": tn <= (waiting == 0) ? 9'd2 : 9'd478;
                  "C": begin clear <= 1; cmd <= "."; end
                  "M": begin by_word <= a0[0]; cmd <= "."; end
                  "K": begin kfree <= good; cmd <= good ? "." : "!"; end
                  default: cmd <= "?";
                  endcase
              end
        SEND: if (ti == tn) st <= IDLE; else if (data) begin rw <= bi[8:2]; st <= W1; end else st <= PUT;
        W1:   st <= W2;
        W2:   if (rd_ok) st <= PUT;
        PUT:  if (data && !rd_ok) st <= W2;
              else if (!tb_busy && !tb_send) begin
                  tb_data <= txb; tb_send <= 1; ti <= ti + 9'd1; st <= SEND;
                  if (cmd == "B" && ti >= 2 && ti < 476) sum <= sum + txb;
              end
        default: st <= IDLE;
        endcase
    end
endmodule
`default_nettype wire
