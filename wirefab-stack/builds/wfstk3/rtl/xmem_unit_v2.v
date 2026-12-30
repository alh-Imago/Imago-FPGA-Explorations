// xmem_unit_v2 (build wfstk3): the explorable memory beside JOINED wirefabs. xmem_unit_v1 (build xmem6, left as it ran on the card) listened to the bits at the sinks of one grid; this one is handed every finished word of N wirefabs, whole.
// It only listens: a word it keeps goes on to its line, S-Core or the PC as if the memory were not there.
// Which row a word belongs to is told by its NAME, {group, channel} = bits {27:24, 31:28}: the command 'N' gives a name a row. A name without a row is not kept (counted in 'diff', which had no other use here).
// The words of one wirefab are at least some 1,800 clocks apart, and the memory takes 200 at most, so one place for each wirefab is enough; 'over' counts what would not fit.
//
// Commands (numbers low byte first):
//   'V'          -> 'V' "XMEM6   " blocks(1) words per block(1)
//   'C'          -> '.'  clear the memory, time back to 0 (1 tick = TICK clocks = 1 ms)
//   'N' name row  -> '.'  row = 16 + number (0 to 15): this name is kept there; 0: not kept. Stays when the memory is cleared
//   'S'          -> 'S' now(4) waiting(1) lost_rows(2) flags(1: bit 0 tick overrun) words(4) short(2) over(2) diff(2)
//   'B'          -> 'B' waiting(1), and if not 0: block(2), 118 words(472), sum of block and word bytes(2)
//   'K' block(2) -> '.' block freed, '!' it is not the oldest one
//   anything else -> '?'
`default_nettype none
module xmem_unit_v2 #(parameter integer N = 2, parameter integer NBLK = 34, parameter integer AW = 12, parameter integer NEG = 0, parameter integer TICK = 50000) (
    input wire clk, input wire rst,
    input wire [N-1:0] iv, input wire [32*N-1:0] iw,
    input wire [7:0] rb_data, input wire rb_valid, output reg [7:0] tb_data, output reg tb_send, input wire tb_busy,
    output wire trouble);
    // one place for each wirefab, then the name looked up, then the memory
    reg [N-1:0] pv = 0; reg [32*N-1:0] pw = 0; reg [3:0] rowm [0:255]; reg [255:0] keep = 0; reg name_we = 0; reg h = 0; reg [27:0] w = 0; reg clear = 0; wire ready; wire mrst = rst | clear;
    reg [31:0] n_words = 0; reg [15:0] n_over = 0, n_diff = 0; wire [15:0] n_short = 16'd0; reg [7:0] cmd = 0, a0 = 0, a1 = 0;
    integer i; reg any; reg [2:0] k; always @* begin any = 0; k = 0; for (i = N - 1; i >= 0; i = i - 1) if (pv[i]) begin any = 1; k = i; end end
    wire [31:0] x = pw[32*k +: 32]; wire [7:0] nm = {x[27:24], x[31:28]};
    always @(posedge clk) begin
        if (name_we) rowm[a0] <= a1[3:0]; if (rst) keep <= 0; else if (name_we) keep[a0] <= a1[4];
        if (h && ready) h <= 0;
        if (mrst) begin pv <= 0; h <= 0; n_words <= 0; n_over <= 0; n_diff <= 0; end
        else begin
            if (any && !h) begin pv[k] <= 0; if (keep[nm]) begin h <= 1; w <= {rowm[nm], x[23:0]}; n_words <= n_words + 32'd1; end else n_diff <= n_diff + 16'd1; end
            for (i = 0; i < N; i = i + 1) if (iv[i]) begin if (pv[i] && !(any && !h && k == i)) n_over <= n_over + 16'd1; else begin pv[i] <= 1; pw[32*i +: 32] <= iw[32*i +: 32]; end end
        end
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
    reg [2:0] st = IDLE; reg [7:0] wq = 0; reg two = 0, got = 0; reg [8:0] ti = 0, tn = 0; reg [15:0] sum = 0; reg [159:0] sq = 0; reg [7:0] txb;
    localparam [63:0] NAME = "XMEMN   "; wire [8:0] bi = ti - 9'd4; wire data = (cmd == "B") && (ti >= 4) && (ti < 476); wire good = (waiting != 0) && ({a1, a0} == {3'd0, rd_blk});
    always @* begin
        txb = cmd;
        if (ti != 0) case (cmd)
            "V": txb = (ti <= 8) ? NAME[8*(8 - ti) +: 8] : (ti == 9) ? NBLK : 8'd118;
            "S": txb = sq[8*(ti - 1) +: 8];
            default: case (ti) 1: txb = wq; 2: txb = rd_blk[7:0]; 3: txb = {3'd0, rd_blk[12:8]}; 476: txb = sum[7:0]; 477: txb = sum[15:8]; default: txb = rd[8*bi[1:0] +: 8]; endcase
        endcase
    end
    always @(posedge clk) begin
        clear <= 0; kfree <= 0; tb_send <= 0; name_we <= 0;
        if (rst) st <= IDLE;
        else case (st)
        IDLE: if (rb_valid) begin
                  cmd <= rb_data; got <= 0; ti <= 0; tn <= 1; sum <= 0; two <= (rb_data == "K" || rb_data == "N");
                  st <= (rb_data == "K" || rb_data == "N") ? ARG : RUN;
              end
        ARG:  if (rb_valid) begin if (got) a1 <= rb_data; else a0 <= rb_data; got <= 1; if (got || !two) st <= RUN; end
        RUN:  begin
                  st <= SEND; wq <= waiting; sq <= {8'd0, n_diff, n_over, n_short, n_words, 7'd0, terr, lost, waiting, now};
                  case (cmd)
                  "V": tn <= 11;
                  "S": tn <= 19;
                  "B": tn <= (waiting == 0) ? 9'd2 : 9'd478;
                  "C": begin clear <= 1; cmd <= "."; end
                  "N": begin name_we <= 1; cmd <= "."; end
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
