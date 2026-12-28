// Replays an event file (time sensor value) and writes every drained word to a file
`timescale 1ns/1ps
module tb_xmem_live_v1;
    reg clk = 0, rst = 1, tick = 0, iv = 0, ord = 0; always #5 clk = ~clk;
    reg [2:0] is = 0; reg [7:0] iv8 = 0;
    wire ir, ov, ol, terr; wire [31:0] od, now; wire [15:0] lost;
    xmem_live_v1 dut(.clk(clk),.rst(rst),.tick(tick),.in_valid(iv),.in_ready(ir),.in_sensor(is),.in_value(iv8),
        .out_valid(ov),.out_ready(ord),.out_data(od),.out_last(ol),.now(now),.lost_rows(lost),.tick_err(terr));
    reg [1023:0] ef, of; integer fe, fo, k, t, s, v, stall_a, stall_b, T, n, slow, words = 0, peak = 0;
    initial begin
        if (!$value$plusargs("events=%s", ef) || !$value$plusargs("out=%s", of)) $finish;
        if (!$value$plusargs("stall_from=%d", stall_a)) stall_a = -1;
        if (!$value$plusargs("stall_to=%d", stall_b)) stall_b = -1;
        fe = $fopen(ef, "r"); fo = $fopen(of, "w"); T = 0;
        repeat (4) @(negedge clk); rst = 0;
        k = $fscanf(fe, "%d %d %d", t, s, v);
        while (k == 3) begin
            while (T < t) begin
                @(negedge clk) tick = 1; @(negedge clk) tick = 0; T = T + 1;
                repeat (80) @(negedge clk);
            end
            iv = 1; is = s; iv8 = v; #1; while (!ir) begin @(negedge clk); #1; end
            @(negedge clk) iv = 0;
            k = $fscanf(fe, "%d %d %d", t, s, v);
        end
        repeat (20000) @(negedge clk);
        $display("end_time=%0d words=%0d lost_rows=%0d tick_err=%0d peak_blocks=%0d", now, words, lost, terr, peak);
        $fclose(fo); $finish;
    end
    always @(negedge clk) begin
        ord = !(T >= stall_a && T < stall_b) && ($urandom % 4 != 0);
        if (dut.sealed > peak) peak = dut.sealed;
    end
    always @(posedge clk) if (!rst && ov && ord) begin $fwrite(fo, "%08x\n", od); words = words + 1; end
endmodule
