// wf_modbus_ask_v1.v (bridges, build rw2): a Modbus RTU master's request on an RS-485 line: "unit, function, first register, how many, CRC", 8 bytes, with the switching of the line.
//   go (while !busy) -> de goes high, LEAD clocks of rest, 8 bytes, HOLD clocks, de low, done for one clock.
//   LEAD: with nobody talking an RS-485 pair has no defined level (the receivers may show anything). The driver holds it at rest long enough for the other side to throw away what it heard before:
//   one character plus the 3.5 characters of silence between Modbus frames, and a bit more.
`default_nettype none
module wf_modbus_ask_v1 #(parameter integer CPB = 1406, parameter integer LEAD = 81000, parameter integer HOLD = 1406) (
    input wire clk, input wire rst, input wire go, input wire [7:0] unit, input wire fn4, input wire [15:0] first, input wire [15:0] many,
    output reg de, output wire tx, output wire busy, output reg done, output wire bo, output wire [7:0] bo_d);
    function [15:0] crc8(input [15:0] c, input [7:0] d); integer i; reg [15:0] x; begin x = c ^ {8'd0, d}; for (i = 0; i < 8; i = i + 1) x = x[0] ? ((x >> 1) ^ 16'hA001) : (x >> 1); crc8 = x; end endfunction
    localparam REST = 0, WAIT = 1, SEND = 2, LAST = 3, KEEP = 4;
    reg [2:0] st = REST; reg [19:0] t = 0; reg [3:0] k = 0; reg [15:0] crc = 16'hFFFF; reg start = 0; reg [7:0] d = 0; wire ub;
    reg [7:0] nx; always @* case (k) 0: nx = unit; 1: nx = fn4 ? 8'd4 : 8'd3; 2: nx = first[15:8]; 3: nx = first[7:0]; 4: nx = many[15:8]; 5: nx = many[7:0]; 6: nx = crc[7:0]; default: nx = crc[15:8]; endcase
    initial begin de = 0; done = 0; end
    always @(posedge clk) begin start <= 0; done <= 0;
        if (rst) begin st <= REST; de <= 0; end
        else case (st)
          REST: if (go) begin de <= 1; t <= LEAD - 1; k <= 0; crc <= 16'hFFFF; st <= WAIT; end
          WAIT: if (t != 0) t <= t - 1'b1; else st <= SEND;
          SEND: if (!ub && !start) begin start <= 1; d <= nx; if (k < 6) crc <= crc8(crc, nx); k <= k + 1'b1; if (k == 7) st <= LAST; end
          LAST: if (!ub && !start) begin t <= HOLD - 1; st <= KEEP; end
          KEEP: if (t != 0) t <= t - 1'b1; else begin de <= 0; done <= 1; st <= REST; end
          default: st <= REST;
        endcase
    end
    assign busy = (st != REST); assign bo = start; assign bo_d = d;
    board_uart_tx #(.CPB(CPB)) u (.clk(clk), .start(start), .data(d), .tx(tx), .busy(ub));
endmodule
`default_nettype wire
