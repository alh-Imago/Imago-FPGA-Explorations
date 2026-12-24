// tb_modbus_port_v1.v (build wfsens5): drives wf_modbus_port_v1 (parser + event queue, GAP 40; the link is busy for 3 clocks after every byte) from a stimulus file (+stim=FILE: lines "B hh n" = byte hh then n idle clocks, "G" = line quiet GAP+2 clocks) and writes every byte the port sends to the link (+out=FILE: "T hh" per byte) and the counters at the end.
`timescale 1ns/1ps
module tb;
  reg clk = 0; always #5 clk = ~clk; reg rst = 1; reg [7:0] b = 0; reg bv = 0;
  wire wv; wire [31:0] word; wire [15:0] n_ok, n_crc, n_fmt, n_addr, n_trunc, n_sat, n_gap, n_lost; wire [7:0] tb_data; wire tb_send; reg [2:0] busyc = 0; wire tb_busy = busyc != 0;
  wf_modbus_port_v1 #(.GAP(16'd40)) dut (.clk(clk), .rst(rst), .rb_data(b), .rb_valid(bv), .tb_data(tb_data), .tb_send(tb_send), .tb_busy(tb_busy), .wv(wv), .word(word), .n_ok(n_ok), .n_crc(n_crc), .n_fmt(n_fmt), .n_addr(n_addr), .n_trunc(n_trunc), .n_sat(n_sat), .n_gap(n_gap), .n_lost(n_lost));
  integer fi, fo, rc, nidle, i; reg [8*256-1:0] sname, oname; reg [7:0] hb; reg [7:0] tag;
  always @(posedge clk) begin
    if (busyc != 0) busyc <= busyc - 1;
    if (tb_send) begin $fwrite(fo, "T %02x\n", tb_data); busyc <= 3; end
  end
  initial begin
    if (!$value$plusargs("stim=%s", sname)) begin $display("no +stim"); $finish; end
    if (!$value$plusargs("out=%s", oname)) oname = "out.txt";
    fi = $fopen(sname, "r"); fo = $fopen(oname, "w");
    repeat (4) @(posedge clk); #1 rst = 0; repeat (3) @(posedge clk);
    while (!$feof(fi)) begin
      rc = $fscanf(fi, " %c", tag);
      if (rc == 1) begin
        if (tag == "B") begin rc = $fscanf(fi, " %h %d", hb, nidle); @(posedge clk); #1 b = hb; bv = 1; @(posedge clk); #1 bv = 0; repeat (nidle) @(posedge clk); end
        else if (tag == "G") begin repeat (42) @(posedge clk); end
      end
    end
    repeat (400) @(posedge clk);
    $fwrite(fo, "LOST %0d\n", n_lost);
    $fwrite(fo, "CNT ok=%0d crc=%0d fmt=%0d addr=%0d trunc=%0d sat=%0d gap=%0d\n", n_ok, n_crc, n_fmt, n_addr, n_trunc, n_sat, n_gap);
    $fclose(fo); $finish;
  end
endmodule
