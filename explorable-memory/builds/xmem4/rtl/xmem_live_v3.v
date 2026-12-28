// xmem_live_v3 - explorable memory: live table, row freezing, block store
// Changed from xmem_live_v2: the block store is xmem_store_v2, block RAMs used to their full depth.
// Changed from xmem_live_v1 (left as is):
//   - the block store is wf_bram_v1 (inside xmem_store_v1), one address for read and write, the block-RAM shape proven on the
//     Tang Nano 20K (core ledger #1937, #1992). Row writes have priority, reads wait.
//   - the oldest block is read by word number and stays until it is freed, so a broken-off read loses nothing.
//
// Each sensor owns a row of 8 cells. A cell is {gap[7:0], value[7:0]}, where gap is
// the ticks since that sensor's previous reading. When a row fills it is copied as
// one unit into the current block. Eight rows (64 readings) seal a block, which then
// waits in block RAM until the reader has freed it.
//
// Block layout, 41 words of 32 bits:
//   word 0          finish time of the block's first row
//   then per row    {link[15:0], 2'b00, row_gap[10:0], sensor[2:0]}
//                   {cell1,cell0} {cell3,cell2} {cell5,cell4} {cell7,cell6}
//   row_gap = ticks from the previous row's finish to this one's (0 in the first row)
//   link    = {block number[12:0], row[2:0]} of that sensor's previous row, 0 = none
//
// A sensor that stays silent for 255 ticks has its value stored again, so a gap always
// fits 8 bits, every row fills within 2040 ticks, and row_gap always fits 11 bits.
// A repeated value therefore means "still here", because real changes never repeat.
`default_nettype none
module xmem_live_v3 #(
    parameter NBLK = 49,            // blocks held; NBLK*41 must be <= 2**AW
    parameter AW   = 11
)(
    input  wire        clk,
    input  wire        rst,
    input  wire        tick,        // one clock pulse per time unit, at least 80 clocks apart
    input  wire        in_valid,
    output wire        in_ready,
    input  wire [2:0]  in_sensor,
    input  wire [7:0]  in_value,
    output reg  [7:0]  waiting,     // sealed blocks held
    output reg  [12:0] rd_blk,      // number of the oldest one
    input  wire [5:0]  rd_word,     // word 0 to 40 of it
    output wire [31:0] rd_data,     // two clocks after rd_word, once rd_ok is high
    output reg         rd_ok,
    input  wire        free,        // one clock pulse: done with the oldest block
    output reg  [31:0] now,
    output reg  [15:0] lost_rows,   // rows dropped because every block was waiting
    output reg         tick_err     // a tick came before the last one was dealt with
);
    localparam IDLE = 2'd0, SCAN = 2'd1, ROW = 2'd2;
    localparam WORDS = 41;

    reg [1:0] st;
    reg       from_scan, tick_pend;
    reg [2:0] scan_i, rs;

    // per-sensor state, small enough for LUT RAM
    reg [7:0]  age  [0:7];
    reg [7:0]  cur  [0:7];
    reg [2:0]  nx   [0:7];          // the last-slot list
    reg [15:0] link [0:7];
    reg [7:0]  seen, linked;

    assign in_ready = (st == IDLE) && !tick_pend && !tick;

    // one shared path stores either a new reading or a "still here" repeat
    wire [2:0] ps      = (st == SCAN) ? scan_i : in_sensor;
    wire [7:0] ps_age  = age[ps];
    wire [7:0] ps_cur  = cur[ps];
    wire       ps_seen = seen[ps];
    wire [2:0] col     = ps_seen ? nx[ps] : 3'd0;
    wire       beat    = (st == SCAN) && ps_seen && (ps_age == 8'd254);
    wire       fresh   = in_valid && in_ready && (!ps_seen || in_value != ps_cur);
    wire       put     = beat || fresh;
    wire [7:0] pv      = beat ? ps_cur : in_value;
    wire [7:0] pg      = beat ? 8'd255 : (ps_seen ? ps_age : 8'd0);

    // live table: one small RAM per column, so a whole row reads out at once
    wire [127:0] row;
    genvar g;
    generate for (g = 0; g < 8; g = g + 1) begin : cols
        reg [15:0] m [0:7];
        always @(posedge clk) if (put && col == g) m[ps] <= {pg, pv};
        assign row[g*16 +: 16] = m[rs];
    end endgenerate

    always @(posedge clk) begin
        if (put || st == SCAN) age[ps] <= put ? 8'd0 : ps_age + 8'd1;
        if (put) begin cur[ps] <= pv; nx[ps] <= col + 3'd1; end
    end

    // block store
    reg [31:0]   row_t;
    reg [AW-1:0] wbase, wp, rbase;
    reg [12:0]   blk;
    reg [2:0]    r, w;
    wire         full  = (r == 0) && (waiting == NBLK);
    wire [31:0]  since = now - row_t;
    wire [10:0]  gap   = (r == 0) ? 11'd0 : since[10:0];
    wire         we    = (st == ROW) && !full;
    wire [31:0]  wdata = (w == 0) ? now :
                         (w == 1) ? {linked[rs] ? link[rs] : 16'd0, 2'b00, gap, rs} :
                         (w == 2) ? row[31:0]  : (w == 3) ? row[63:32] :
                         (w == 4) ? row[95:64] : row[127:96];
    wire row_done = we && (w == 3'd5);
    wire seal     = row_done && (r == 3'd7);
    wire [AW-1:0] last_base = (NBLK-1)*WORDS;

    wire [AW-1:0] ram_a = we ? wp : rbase + rd_word;
    xmem_store_v2 #(.NB((NBLK*WORDS + 511) / 512), .AW(AW)) store (.clk(clk), .a(ram_a), .we(we), .wd(wdata), .q(rd_data));
    always @(posedge clk) rd_ok <= !we;
    always @(posedge clk) if (row_done) link[rs] <= {blk, r};

    wire freed = free && (waiting != 0);

    always @(posedge clk) begin
        if (rst) begin
            st <= IDLE; from_scan <= 0; tick_pend <= 0; tick_err <= 0; scan_i <= 0; rs <= 0;
            seen <= 0; linked <= 0; now <= 0; lost_rows <= 0; row_t <= 0;
            wbase <= 0; wp <= 0; blk <= 13'd1; r <= 0; w <= 0; waiting <= 0;
            rbase <= 0; rd_blk <= 13'd1;
        end else begin
            if (tick) begin tick_pend <= 1; if (tick_pend || st == SCAN || (st == ROW && from_scan)) tick_err <= 1; end

            case (st)
            IDLE: if (tick_pend) begin
                      now <= now + 1; tick_pend <= tick; scan_i <= 0; st <= SCAN;
                  end
            SCAN: begin scan_i <= scan_i + 1; if (scan_i == 3'd7) st <= IDLE; end
            ROW:  begin
                      if (!full) begin wp <= wp + 1; w <= w + 1; end
                      if (full || w == 3'd5) begin
                          st <= (from_scan && scan_i != 0) ? SCAN : IDLE;
                          if (full) lost_rows <= lost_rows + 1;
                          else begin r <= r + 1; row_t <= now; linked[rs] <= 1; end
                      end
                  end
            default: st <= IDLE;
            endcase

            if (put) begin
                seen[ps] <= 1;
                if (col == 3'd7) begin       // row is full: freeze it
                    st <= ROW; rs <= ps; from_scan <= beat;
                    w <= (r == 0) ? 3'd0 : 3'd1;
                end
            end

            if (seal) begin
                blk   <= (blk == 13'h1fff) ? 13'd1 : blk + 13'd1;   // 0 is kept for "none"
                wbase <= (wbase == last_base) ? 0 : wbase + WORDS;
                wp    <= (wbase == last_base) ? 0 : wbase + WORDS;
            end
            waiting <= waiting + seal - freed;
            if (freed) begin
                rbase  <= (rbase == last_base) ? 0 : rbase + WORDS;
                rd_blk <= (rd_blk == 13'h1fff) ? 13'd1 : rd_blk + 13'd1;
            end
        end
    end
endmodule
`default_nettype wire
