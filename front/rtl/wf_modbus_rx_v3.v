// wf_modbus_rx_v3.v (front): wf_modbus_rx_v2.v (build brg1, unchanged there) with one change: the silence GAP is counted in 24 bits, not 16. At 27 MHz 16 bits end at 2.4 ms, which is too short below 14,400 baud; 9600 baud needs 3.6 ms.
// wf_modbus_rx_v2.v (bridges, build brg1): the IN half for Modbus. wf_modbus_rx_v1.v (build wfsens5, left as it ran on the card) with two changes, so that nothing is lost quietly:
//   - the channel's TABLE entry (t_id -> t_entry = {two bytes, function 4, channel in use}) says what its frames look like. What is stripped (function, byte count) is thus known at the other end; a frame that differs is refused: ev_bad, why 6.
//   - a value that does not fit 24 bits is refused (why 5), not cut and passed on.
//   After why 5 and 6 the frame was whole, so the next one is taken without a pause.
// Stripped: function, byte count (table), CRC (checked). Kept in the word: address and value.
// From v1: Modbus RTU response parser, one protocol per port. Bytes in (b, bv), sensorpack words out.
// Frame taken: slave address 1..16, function 3 or 4 (read registers), byte count 2 or 4, that many data bytes (big endian, two's complement), CRC-16 (low byte first), as sensorpack/sp_protocols_v1.py makes them.
// Good frame  -> wv pulse with word = {id[3:0] = address-1, 3'b010 (protocol code 2), 1'b0, counts[23:0]} (n_sat counts the refused ones).
// Bad frame   -> ev_bad pulse with ev_why: 1 CRC, 2 format (function, byte count), 3 address, 4 truncated (line quiet in the middle of a frame). After 1, 2, 3 the parser HUNTS: bytes are thrown away until the line has been quiet for GAP clocks (the RTU frame boundary), then it waits for an address byte.
// Between good frames no silence is needed (frames are length delimited). n_gap counts the resyncs by silence.
`default_nettype none
module wf_modbus_rx_v3 #(parameter [23:0] GAP = 24'd4000) (
    input  wire clk, input wire rst,
    input  wire [7:0] b, input wire bv,
    output wire [3:0] t_id, input wire [2:0] t_entry,
    output reg  wv, output reg [31:0] word,
    output reg  ev_bad, output reg [2:0] ev_why,
    output reg  [15:0] n_ok, n_crc, n_fmt, n_addr, n_trunc, n_sat, n_gap, n_tab
);
    localparam ADDR = 0, FUNC = 1, CNT = 2, DATA = 3, CRCL = 4, CRCH = 5, HUNT = 6;
    reg [2:0] st = ADDR; reg [15:0] crc = 16'hFFFF; reg [7:0] addr = 0, cnt = 0, crcl = 0; reg fn4 = 0; reg [2:0] idx = 0; reg [31:0] dat = 0; reg [23:0] quiet = 0;
    function [15:0] crc8(input [15:0] c, input [7:0] d); integer i; reg [15:0] x; begin x = c ^ {8'd0, d}; for (i = 0; i < 8; i = i + 1) x = x[0] ? ((x >> 1) ^ 16'hA001) : (x >> 1); crc8 = x; end endfunction
    wire [15:0] crc_n = crc8(crc, b);
    // counts: sign extend the 16 or 32 bit value, then saturate to 24 bit
    wire [31:0] full = (cnt == 8'd2) ? {{16{dat[15]}}, dat[15:0]} : dat;
    wire sat_hi = !full[31] && (full[30:23] != 8'd0), sat_lo = full[31] && (full[30:23] != 8'hFF);
    wire [23:0] cnts = sat_hi ? 24'h7FFFFF : sat_lo ? 24'h800000 : full[23:0];
    assign t_id = addr[3:0] - 4'd1; wire as_table = t_entry[0] && (t_entry[1] == fn4) && (t_entry[2] == (cnt == 8'd2));
    task bad(input [2:0] why); begin ev_bad <= 1'b1; ev_why <= why; end endtask
    always @(posedge clk) begin
        wv <= 1'b0; ev_bad <= 1'b0;
        if (rst) begin st <= ADDR; crc <= 16'hFFFF; quiet <= 0; n_ok <= 0; n_crc <= 0; n_fmt <= 0; n_addr <= 0; n_trunc <= 0; n_sat <= 0; n_gap <= 0; n_tab <= 0; end
        else begin
            if (bv) quiet <= 24'd0; else if (quiet != GAP) quiet <= quiet + 24'd1;
            if (!bv && quiet == GAP - 24'd1 && st != ADDR) begin       // silence: end of whatever frame this was
                if (st != HUNT) begin bad(3'd4); n_trunc <= n_trunc + 16'd1; end
                st <= ADDR; crc <= 16'hFFFF; n_gap <= n_gap + 16'd1;
            end
            if (bv) case (st)
              ADDR: if (b >= 8'd1 && b <= 8'd16) begin addr <= b; crc <= crc_n; st <= FUNC; end else begin bad(3'd3); n_addr <= n_addr + 16'd1; st <= HUNT; end
              FUNC: if (b == 8'd3 || b == 8'd4) begin crc <= crc_n; fn4 <= (b == 8'd4); st <= CNT; end else begin bad(3'd2); n_fmt <= n_fmt + 16'd1; st <= HUNT; end
              CNT:  if (b == 8'd2 || b == 8'd4) begin cnt <= b; idx <= 0; dat <= 0; crc <= crc_n; st <= DATA; end else begin bad(3'd2); n_fmt <= n_fmt + 16'd1; st <= HUNT; end
              DATA: begin dat <= {dat[23:0], b}; crc <= crc_n; idx <= idx + 3'd1; if ({5'd0, idx} + 8'd1 == cnt) st <= CRCL; end
              CRCL: begin crcl <= b; st <= CRCH; end
              CRCH: begin
                  if ({b, crcl} == crc) begin
                      if (!as_table) begin bad(3'd6); n_tab <= n_tab + 16'd1; end
                      else if (sat_hi || sat_lo) begin bad(3'd5); n_sat <= n_sat + 16'd1; end
                      else begin wv <= 1'b1; word <= {t_id, 3'b010, 1'b0, cnts}; n_ok <= n_ok + 16'd1; end
                      crc <= 16'hFFFF; st <= ADDR;
                  end else begin bad(3'd1); n_crc <= n_crc + 16'd1; crc <= 16'hFFFF; st <= HUNT; end
              end
              HUNT: ;
            endcase
            if (st == ADDR && !bv) crc <= 16'hFFFF;
        end
    end
endmodule
