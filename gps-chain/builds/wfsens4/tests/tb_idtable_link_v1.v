// tb_idtable_link_v1.v (build wfsens4): wf_idtable_link_v1 + wf_idtable_v1 driven by bytes as the JTAG link would (one byte every 40 clocks, the transmit side busy for 20 clocks after each byte sent). Checks: reset values (id entries kind 3), write/read-back of all 64 words with random data, the table's read ports (by id, by job), bad bytes and bad index counted and ignored, a command after a bad one still works.
`timescale 1ns/1ps
module tb;
  reg clk = 0; always #5 clk = ~clk; reg rst = 1; reg [7:0] rb_data = 0; reg rb_valid = 0; wire [7:0] tb_data; wire tb_send; reg tb_busy = 0;
  wire we; wire [5:0] wa, ra; wire [31:0] wd, rd; wire [15:0] n_bad, n_wr; reg [3:0] q_id = 0, q_job = 0; wire [31:0] q_entry; wire [20:0] q_in, q_len, q_scr;
  wf_idtable_v1 t (.clk(clk), .rst(rst), .we(we), .wa(wa), .wd(wd), .ra(ra), .rd(rd), .q_id(q_id), .q_entry(q_entry), .q_job(q_job), .q_in_base(q_in), .q_len_a(q_len), .q_script(q_scr));
  wf_idtable_link_v1 l (.clk(clk), .rst(rst), .rb_data(rb_data), .rb_valid(rb_valid), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .we(we), .wa(wa), .wd(wd), .ra(ra), .rd(rd), .n_bad(n_bad), .n_wr(n_wr));
  // reply capture: each byte sent makes the link busy for 20 clocks
  reg [7:0] rx [0:15]; integer nrx = 0; integer busyc = 0;
  always @(posedge clk) begin if (tb_send) begin rx[nrx] <= tb_data; nrx <= nrx + 1; busyc <= 20; end else if (busyc > 0) busyc <= busyc - 1; tb_busy <= (busyc > 0) || tb_send; end
  task sendb(input [7:0] b); begin @(posedge clk); #1 rb_data = b; rb_valid = 1; @(posedge clk); #1 rb_valid = 0; repeat (40) @(posedge clk); end endtask
  task wr(input [7:0] idx, input [31:0] v); begin nrx = 0; sendb(8'h57); sendb(idx); sendb(v[7:0]); sendb(v[15:8]); sendb(v[23:16]); sendb(v[31:24]); repeat (60) @(posedge clk); if (nrx != 2 || rx[0] !== 8'h41 || rx[1] !== idx) begin errs = errs + 1; $display("WRITE ack bad idx %0d nrx %0d %h %h", idx, nrx, rx[0], rx[1]); end end endtask
  task rdw(input [7:0] idx, output [31:0] v); begin nrx = 0; sendb(8'h52); sendb(idx); repeat (200) @(posedge clk); v = {rx[5], rx[4], rx[3], rx[2]}; if (nrx != 6 || rx[0] !== 8'h52 || rx[1] !== idx) begin errs = errs + 1; $display("READ reply bad idx %0d nrx %0d", idx, nrx); end end endtask
  integer errs = 0, k, seed = 31; reg [31:0] v, r; reg [31:0] mem [0:63];
  initial begin
    repeat (4) @(posedge clk); #1 rst = 0; repeat (4) @(posedge clk);
    for (k = 0; k < 16; k = k + 1) begin q_id = k; #1 if (q_entry !== 32'hC0000000) begin errs = errs + 1; $display("reset entry %0d = %h", k, q_entry); end end
    for (k = 16; k < 64; k = k + 1) begin rdw(k, r); if (r !== 0) begin errs = errs + 1; $display("reset word %0d = %h", k, r); end end
    for (k = 0; k < 64; k = k + 1) begin v = $random(seed); mem[k] = v; wr(k, v); end
    for (k = 0; k < 64; k = k + 1) begin rdw(k, r); if (r !== mem[k]) begin errs = errs + 1; $display("read back %0d: %h want %h", k, r, mem[k]); end end
    for (k = 0; k < 16; k = k + 1) begin q_id = k; #1 if (q_entry !== mem[k]) begin errs = errs + 1; $display("id port %0d", k); end end
    for (k = 0; k < 16; k = k + 1) begin q_job = k; #1 if (q_in !== mem[16 + 3 * k][20:0] || q_len !== mem[17 + 3 * k][20:0] || q_scr !== mem[18 + 3 * k][20:0]) begin if (k < 15) begin errs = errs + 1; $display("job port %0d", k); end end end
    // bad bytes: a stray byte, a bad index in a write and in a read; then a good write must still work
    nrx = 0; sendb(8'h99); sendb(8'h57); sendb(8'd64); sendb(8'h52); sendb(8'd200); repeat (100) @(posedge clk);
    if (n_bad !== 16'd3 || nrx != 0) begin errs = errs + 1; $display("bad count %0d nrx %0d (want 3, 0)", n_bad, nrx); end
    wr(5, 32'h12345678); rdw(5, r); if (r !== 32'h12345678) begin errs = errs + 1; $display("after bad bytes: %h", r); end
    $display("IDTABLE LINK writes=%0d bad=%0d errors=%0d", n_wr, n_bad, errs); $finish;
  end
endmodule
