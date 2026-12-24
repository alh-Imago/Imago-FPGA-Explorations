// wf_modbus_port_v1.v (build wfsens5): one Modbus RTU "port": the parser wf_modbus_rx_v1 plus an event queue that hands every result to a byte link.
//   every byte from the host link (rb_data, rb_valid) is taken as a byte on the Modbus wire; card -> host, one event per frame result:
//     'F' (0x46) d0 d1 d2 d3   a good frame: the 32-bit sensorpack word, d0 = bits 7:0
//     'X' (0x58) why           a bad frame: 1 CRC, 2 format, 3 address, 4 truncated
//   n_lost counts events dropped because the queue (16 events) was full (the host did not read them).
// This module is the test form (events over a link). In the chip the word output (wv, word) goes to the id front end instead.
`default_nettype none
module wf_modbus_port_v1 #(parameter [15:0] GAP = 16'd4000) (
    input  wire clk, input wire rst,
    input  wire [7:0] rb_data, input wire rb_valid,
    output reg  [7:0] tb_data, output reg tb_send, input wire tb_busy,
    output wire wv, output wire [31:0] word,
    output wire [15:0] n_ok, n_crc, n_fmt, n_addr, n_trunc, n_sat, n_gap, output reg [15:0] n_lost
);
    wire ev_bad; wire [2:0] ev_why;
    wf_modbus_rx_v1 #(.GAP(GAP)) rx (.clk(clk), .rst(rst), .b(rb_data), .bv(rb_valid), .wv(wv), .word(word), .ev_bad(ev_bad), .ev_why(ev_why), .n_ok(n_ok), .n_crc(n_crc), .n_fmt(n_fmt), .n_addr(n_addr), .n_trunc(n_trunc), .n_sat(n_sat), .n_gap(n_gap));
    // event queue: 16 events of {kind, 32 bits} (kind 1 = good word, 0 = bad frame with the reason in the low bits); one event can arrive on every clock
    reg [32:0] eq [0:15]; reg [4:0] ewp = 0, erp = 0; wire [4:0] eused = ewp - erp;
    reg [39:0] pend = 0; reg [2:0] pn = 0, pi = 0;                 // event being sent
    always @(posedge clk) begin
        tb_send <= 1'b0;
        if (rst) begin ewp <= 0; erp <= 0; pn <= 0; pi <= 0; n_lost <= 0; end
        else begin
            if (wv || ev_bad) begin
                if (eused == 5'd16) n_lost <= n_lost + 16'd1;
                else begin eq[ewp[3:0]] <= wv ? {1'b1, word} : {1'b0, 29'd0, ev_why}; ewp <= ewp + 5'd1; end
            end
            if (pn == 3'd0) begin
                if (erp != ewp) begin
                    if (eq[erp[3:0]][32]) begin pend <= {eq[erp[3:0]][31:0], 8'h46}; pn <= 3'd5; end else begin pend <= {32'd0, 5'd0, eq[erp[3:0]][2:0], 8'h58}; pn <= 3'd2; end
                    pi <= 0; erp <= erp + 5'd1;
                end
            end else if (pi == pn) pn <= 3'd0;
            else if (!tb_busy && !tb_send) begin tb_data <= pend[7:0]; tb_send <= 1'b1; pend <= {8'd0, pend[39:8]}; pi <= pi + 3'd1; end
        end
    end
endmodule
