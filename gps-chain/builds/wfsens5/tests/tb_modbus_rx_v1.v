// tb_modbus_rx_v1.v (build wfsens5): drives wf_modbus_rx_v1 (GAP 40) from a stimulus file (+stim=FILE: lines "B hh n" = byte hh then n idle clocks, "G" = line quiet GAP+2 clocks) and writes every output event (+out=FILE: "OK hhhhhhhh", "BAD n") and the counters at the end.
`timescale 1ns/1ps
module tb;
  reg clk = 0; always #5 clk = ~clk; reg rst = 1; reg [7:0] b = 0; reg bv = 0;
  wire wv, ev_bad; wire [31:0] word; wire [2:0] ev_why; wire [15:0] n_ok, n_crc, n_fmt, n_addr, n_trunc, n_sat, n_gap;
  wf_modbus_rx_v1 #(.GAP(16'd40)) dut (.clk(clk), .rst(rst), .b(b), .bv(bv), .wv(wv), .word(word), .ev_bad(ev_bad), .ev_why(ev_why), .n_ok(n_ok), .n_crc(n_crc), .n_fmt(n_fmt), .n_addr(n_addr), .n_trunc(n_trunc), .n_sat(n_sat), .n_gap(n_gap));
  integer fi, fo, rc, nidle, i; reg [8*256-1:0] sname, oname; reg [7:0] hb; reg [7:0] tag;
  always @(posedge clk) begin
    if (wv) $fwrite(fo, "OK %08x\n", word);
    if (ev_bad) $fwrite(fo, "BAD %0d\n", ev_why);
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
    repeat (50) @(posedge clk);
    $fwrite(fo, "CNT ok=%0d crc=%0d fmt=%0d addr=%0d trunc=%0d sat=%0d gap=%0d\n", n_ok, n_crc, n_fmt, n_addr, n_trunc, n_sat, n_gap);
    $fclose(fo); $finish;
  end
endmodule
