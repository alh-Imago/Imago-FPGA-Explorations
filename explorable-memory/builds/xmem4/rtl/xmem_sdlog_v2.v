// xmem_sdlog_v2 - the SD card as the slowest layer of the explorable memory
// Changed from xmem_sdlog_v1: the sector buffer is one block RAM (xmem_store_v2), and the writes are timed: how many there
// were, how many took longer than 2, 5, 10, 20, 50, 100 and 250 ms, and the most blocks that were ever waiting. All since `start`.
//
// While logging, three waiting blocks (3 x 41 words) and a 5-word label make one 512-byte sector, written one
// after the other to raw sectors of the card (no file system). The PC can be away. The PC borrows the same
// 128-word buffer to read any sector back; logging carries on in between.
//
// Sector, 32-bit words, low byte first:
//   word 0        {16'h584D, format id}             a new id at every format, so old sectors do not count
//   word 1        start time of the run (from the PC, seconds since 1970)
//   word 2        this sector's own number on the card
//   word 3        number of the run's first sector (tells the runs apart)
//   word 4        {blocks in this sector (1 to 3), 1'b0, block number of the first [12:0], sum[15:0]}
//   word 5 on     the blocks, 41 words each, exactly as in block RAM (layout: xmem_live_v2.v)
//   sum = both halves of words 0 to 3 and of the used block words added up, 16 bits (the SD driver has no CRC check)
//
// A write or read that fails is tried 3 times, starting the card up again each time. If it still fails, logging
// stops and `failed` stays high; blocks then wait in the block RAM as before.
`default_nettype none
module xmem_sdlog_v2 #(parameter INIT_DIV = 34, parameter FAST_DIV = 2, parameter RSTW = 16) (
    input  wire        clk, input wire rst,
    output wire        sd_clk, output wire sd_mosi, input wire sd_miso, output wire sd_cs_n,
    // block store
    input  wire [7:0]  waiting, input wire [12:0] rd_blk, output wire [5:0] rd_word, input wire [31:0] rd_data, input wire rd_ok, output reg free,
    // logging
    input  wire        start, input wire stop,          // one clock pulses; stop writes the blocks that are waiting first
    input  wire [31:0] start_sector, input wire [31:0] start_time, input wire [15:0] fmt,
    output reg         logging, output reg failed, output reg [31:0] next_sector, output reg [31:0] slowest,   // slowest write, clocks
    output reg  [7:0]  retries, output reg [31:0] writes, output reg [111:0] slow, output reg [7:0] most,
    // the PC's use of the buffer and the card
    input  wire        want,                            // held high while the PC needs the buffer
    output reg         have,                            // it has it
    input  wire        go_rd, input wire go_wr, input wire [31:0] sector, output reg done, output reg ok,
    input  wire [6:0]  pc_a, input wire pc_we, input wire [31:0] pc_d, output wire [31:0] buf_q,
    // card state
    output wire        sd_ready, output wire sd_error, output reg [4:0] err_code, output reg [5:0] err_cmd, output reg [7:0] err_rx
);
    localparam IDLE = 0, LBL = 1, C0 = 2, C1 = 3, C2 = 4, FIN = 5, OP = 6, RUN = 7, RST = 8, UP = 9;
    reg [3:0] st; reg [6:0] w; reg [1:0] n, b; reg [5:0] rw; reg [15:0] sum; reg [12:0] blk0;
    reg flush, wr, pc_op; reg [1:0] tries; reg [RSTW-1:0] rc; reg sd_rst, rd_req, wr_req; reg [31:0] run0, run_t, clocks; reg [15:0] fid;
    assign rd_word = rw;

    wire sd_busy, sd_done, w_valid; wire [6:0] w_index, src_addr; wire [31:0] w_data; wire [4:0] ec; wire [5:0] ecm; wire [7:0] erx;
    wire [31:0] sec = pc_op ? sector : next_sector;
    sd_spi_v1 #(.INIT_DIV(INIT_DIV), .FAST_DIV(FAST_DIV)) sd (.clk(clk), .rst(sd_rst), .sd_clk(sd_clk), .sd_mosi(sd_mosi), .sd_miso(sd_miso), .sd_cs_n(sd_cs_n),
        .ready(sd_ready), .error(sd_error), .err_code(ec), .err_cmd(ecm), .err_rx(erx), .busy(sd_busy), .rd_req(rd_req), .wr_req(wr_req), .block(sec),
        .block_done(sd_done), .w_valid(w_valid), .w_data(w_data), .w_index(w_index), .src_addr(src_addr), .src_data(buf_q));

    // the sector buffer: 4 block RAMs in the shape proven on the card
    wire [31:0] lbl = (w == 0) ? {16'h584D, fid} : (w == 1) ? run_t : (w == 2) ? next_sector : run0;
    wire put_l = (st == LBL), put_b = (st == C2) && rd_ok, put_s = (st == FIN);
    wire [31:0] put_d = put_l ? lbl : put_b ? rd_data : {n, 1'b0, blk0, sum};
    wire we = put_l | put_b | put_s | (w_valid && st == RUN) | (pc_we && have);
    wire [6:0]  ba = (st == RUN) ? (wr ? src_addr : w_index) : put_s ? 7'd4 : (put_l | put_b) ? w : pc_a;
    wire [31:0] bd = (st == RUN) ? w_data : (put_l | put_b | put_s) ? put_d : pc_d;
    xmem_store_v2 #(.NB(1), .AW(7)) sbuf (.clk(clk), .a(ba), .we(we), .wd(bd), .q(buf_q));

    // clocks at 27 MHz for 2, 5, 10, 20, 50, 100 and 250 ms
    wire [6:0] over = {clocks > 32'd6750000, clocks > 32'd2700000, clocks > 32'd1350000, clocks > 32'd540000, clocks > 32'd270000, clocks > 32'd135000, clocks > 32'd54000};
    integer k;
    always @(posedge clk) begin
        free <= 0; done <= 0; rd_req <= 0; wr_req <= 0;
        if (rst) begin
            st <= RST; rc <= 0; sd_rst <= 1; logging <= 0; failed <= 0; flush <= 0; have <= 0; ok <= 0; pc_op <= 0; wr <= 0; tries <= 0;
            next_sector <= 0; slowest <= 0; retries <= 0; writes <= 0; slow <= 0; most <= 0; err_code <= 0; err_cmd <= 0; err_rx <= 0; w <= 0; n <= 0; b <= 0; rw <= 0; sum <= 0;
            blk0 <= 0; run0 <= 0; run_t <= 0; fid <= 0; clocks <= 0;
        end else begin
            if (start) begin logging <= 1; failed <= 0; flush <= 0; next_sector <= start_sector; run0 <= start_sector; run_t <= start_time; fid <= fmt; slowest <= 0; retries <= 0; writes <= 0; slow <= 0; most <= 0; end
            else if (logging && waiting > most) most <= waiting;
            if (stop) flush <= 1;
            if (sd_error) begin err_code <= ec; err_cmd <= ecm; err_rx <= erx; end
            clocks <= clocks + 32'd1;
            case (st)
            IDLE: begin
                pc_op <= 0; tries <= 0; w <= 0; b <= 0; rw <= 0; sum <= 0;
                if (have) begin
                    if (go_rd || go_wr) begin pc_op <= 1; wr <= go_wr; st <= OP; end
                    else if (!want) have <= 0;
                end else if (logging && (waiting >= 3 || (flush && waiting != 0))) begin
                    n <= (waiting >= 3) ? 2'd3 : waiting[1:0]; blk0 <= rd_blk; st <= LBL;
                end else begin
                    if (flush) begin logging <= 0; flush <= 0; end
                    if (want) have <= 1;
                end
            end
            LBL: begin
                sum <= sum + lbl[31:16] + lbl[15:0];
                if (w == 3) begin w <= 7'd5; st <= C0; end else w <= w + 7'd1;
            end
            C0: st <= C1;                                    // rd_word is out; two clocks for the block RAM
            C1: st <= C2;
            C2: if (rd_ok) begin
                sum <= sum + rd_data[31:16] + rd_data[15:0]; w <= w + 7'd1; st <= C0;
                if (rw == 6'd40) begin
                    rw <= 0; free <= 1; b <= b + 2'd1;       // it is in the buffer now, so its room can be used again
                    if (b + 2'd1 == n) st <= FIN;
                end else rw <= rw + 6'd1;
            end
            FIN: begin wr <= 1; st <= OP; end
            OP:  if (sd_error) st <= RST;
                 else if (sd_ready && !sd_busy) begin rd_req <= !wr; wr_req <= wr; clocks <= 0; st <= RUN; end
            RUN: if (sd_error) st <= RST;
                 else if (sd_done) begin
                     if (pc_op) begin done <= 1; ok <= 1; end
                     else begin next_sector <= next_sector + 32'd1; if (clocks > slowest) slowest <= clocks; writes <= writes + 32'd1;
                         for (k = 0; k < 7; k = k + 1) if (over[k] && slow[16*k +: 16] != 16'hFFFF) slow[16*k +: 16] <= slow[16*k +: 16] + 16'd1; end
                     st <= IDLE;
                 end
            RST: begin                                       // start the card up again
                sd_rst <= 1; rc <= rc + 1'b1;
                if (&rc) begin sd_rst <= 0; st <= UP; end
            end
            UP: if (!sd_rst && (sd_ready || sd_error)) begin
                if (!pc_op && !wr) st <= IDLE;               // after power-up nothing was in hand
                else if (sd_ready && tries != 2'd2) begin tries <= tries + 2'd1; retries <= retries + 8'd1; st <= OP; end
                else if (sd_error && tries != 2'd2) begin tries <= tries + 2'd1; retries <= retries + 8'd1; st <= RST; end
                else begin
                    if (pc_op) begin done <= 1; ok <= 0; end else begin failed <= 1; logging <= 0; flush <= 0; end
                    st <= IDLE; wr <= 0;
                end
            end
            default: st <= IDLE;
            endcase
            if (st == IDLE) wr <= (have && go_wr);
        end
    end
endmodule
`default_nettype wire
