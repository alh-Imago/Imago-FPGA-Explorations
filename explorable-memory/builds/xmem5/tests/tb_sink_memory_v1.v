// 16 real wirefab sinks (wf_sinkp_v5, unchanged from the core repository) -> xmem_sink_v1 -> xmem_live_v4.
// Each sink first gets its route set up by a scout wave, as in the grid, then takes words bit by bit; the route is kept.
// Event file: "tick sink word(hex) bits" (bits < 32: a word cut short). +hurry=1: ticks do not wait for the words to be in.
`timescale 1ns/1ps
module tb_sink_memory_v1;
    localparam N = 16; reg clk = 0, rst = 1, tick = 0; always #5 clk = ~clk;
    reg [N-1:0] wv = 0, arm = 0, start = 0; wire [N-1:0] hdr, k_vld, k_bit, k_tail, k_ready, done, rdy;
    reg [9*N-1:0] kid; wire ov, ordy, empty, terr, rd_ok; wire [3:0] os; wire [23:0] oval; wire [15:0] nshort, lost; wire [7:0] waiting; wire [12:0] rb; wire [31:0] rd, now;
    reg [6:0] rw = 0; reg fr = 0;
    reg [31:0] q [0:N*4096-1]; reg [5:0] qn [0:N*4096-1]; integer qw [0:N-1], qr [0:N-1]; reg [N-1:0] act = 0;
    reg gaps; integer seed = 5;
    genvar g; generate for (g = 0; g < N; g = g + 1) begin : k
        reg dv = 0, dd = 0, dt = 0; reg [5:0] bn = 0; reg [31:0] w = 0; wire [5:0] r, b0, b1, b2, b3, b4;
        wf_sinkp_v5 u (.clk(clk), .rst(rst), .halt(1'b0), .clr_all(1'b0), .wv_i({2'b0, wv[g], 3'b0}), .bt_i(6'd0), .dv_i({2'b0, dv, 3'b0}), .dd_i({2'b0, dd, 3'b0}), .dt_i({2'b0, dt, 3'b0}), .rdy_i(6'd0),
            .wv_o(b0), .bt_o(b1), .dv_o(b2), .dd_o(b3), .dt_o(b4), .rdy_o(r), .arm(arm[g]), .grant(1'b1), .start(start[g]), .keep(1'b1), .rel_i(1'b0), .tick_i(1'b0), .hold_i(1'b1),
            .hdr(hdr[g]), .k_ready(k_ready[g]), .k_vld(k_vld[g]), .k_bit(k_bit[g]), .k_tail(k_tail[g]), .done(done[g]), .used(), .busy());
        assign rdy[g] = r[3];
        always @(posedge clk) begin
            start[g] <= 0;
            if (dv && rdy[g]) begin                              // this bit was taken
                dv <= 0; if (dt) begin act[g] <= 0; qr[g] = qr[g] + 1; end
            end
            if ((!dv || rdy[g]) && !(gaps && $random(seed) % 3 == 0)) begin
                if (act[g] && !(dv && dt)) begin dv <= 1; dd <= w[0]; w <= w >> 1; dt <= (bn == 1); bn <= bn - 1; end
            end
            if (!act[g] && !start[g] && qr[g] != qw[g] && !rst && hdr[g]) begin
                if (done[g]) start[g] <= 1;                      // the kept route takes its next word
                else begin act[g] <= 1; w <= q[g*4096 + (qr[g] & 4095)]; bn <= qn[g*4096 + (qr[g] & 4095)]; end
            end
        end
    end endgenerate
    xmem_sink_v1 #(.N(N)) sk (.clk(clk), .rst(rst), .in_vld(k_vld), .in_bit(k_bit), .in_tail(k_tail), .in_ready(k_ready), .kid(kid),
        .out_valid(ov), .out_ready(ordy), .out_sensor(os), .out_value(oval), .n_short(nshort), .empty(empty));
    xmem_live_v4 mem (.clk(clk), .rst(rst), .tick(tick), .in_valid(ov), .in_ready(ordy), .in_sensor(os), .in_value(oval),
        .waiting(waiting), .rd_blk(rb), .rd_word(rw), .rd_data(rd), .rd_ok(rd_ok), .free(fr), .now(now), .lost_rows(lost), .tick_err(terr));
    reg [1023:0] ef, of; integer fe, fo, i, c, t, s, n, T = 0, hurry, noid, stalls = 0, blocks = 0, busy; reg [31:0] w; reg stop = 0;
    always @(posedge clk) if (!rst) for (i = 0; i < N; i = i + 1) if (!k_ready[i]) stalls = stalls + 1;
    initial begin
        if (!$value$plusargs("events=%s", ef) || !$value$plusargs("out=%s", of)) $finish;
        if (!$value$plusargs("hurry=%d", hurry)) hurry = 0; if (!$value$plusargs("noid=%d", noid)) noid = 0;
        if (!$value$plusargs("gaps=%d", gaps)) gaps = 0;
        for (i = 0; i < N; i = i + 1) begin qw[i] = 0; qr[i] = 0; kid[9*i +: 9] = noid ? 9'd0 : {1'b1, 8'h10 + i[7:0]}; end
        fe = $fopen(ef, "r"); fo = $fopen(of, "w"); repeat (4) @(negedge clk); rst = 0;
        @(negedge clk) arm = ~0; wv = ~0; @(negedge clk) wv = 0; repeat (4) @(negedge clk); arm = 0; repeat (4) @(negedge clk);
        c = $fscanf(fe, "%d %d %h %d", t, s, w, n);
        while (c == 4) begin
            while (T < t) begin
                if (!hurry) begin busy = 1; while (busy) begin repeat (3) @(negedge clk); busy = !empty || (|act) || !ordy; for (i = 0; i < N; i = i + 1) if (qr[i] != qw[i]) busy = 1; end end
                @(negedge clk) tick = 1; @(negedge clk) tick = 0; T = T + 1; repeat (hurry ? 2000 : 200) @(negedge clk);
            end
            q[s*4096 + (qw[s] & 4095)] = w; qn[s*4096 + (qw[s] & 4095)] = n; qw[s] = qw[s] + 1;
            c = $fscanf(fe, "%d %d %h %d", t, s, w, n);
        end
        repeat (30000) @(negedge clk); stop = 1;
        $display("end_time=%0d lost_rows=%0d tick_err=%0d short=%0d blocks=%0d stall_clocks=%0d", now, lost, terr, nshort, blocks, stalls); $fclose(fo); $finish;
    end
    initial begin wait (!rst);
        forever begin @(negedge clk); if (waiting != 0) begin
            for (c2 = 0; c2 < 118; c2 = c2 + 1) begin rw = c2; repeat (2) @(negedge clk); while (!rd_ok) @(negedge clk); $fwrite(fo, "%08x\n", rd); end
            fr = 1; @(negedge clk) fr = 0; blocks = blocks + 1; @(negedge clk); end end
    end
    integer c2;
endmodule
