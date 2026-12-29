// in_nmea_v1.v (bridges, build brg4): IN block, NMEA text: $PSNS,<number>,<value>*HH<CR><LF>, as wf_nmea_tx_v1 makes it.
//   Plugs as in in_modbus_v1. Own number = the number in the sentence, 0 to 15. The table is not used.
//   Refused: 1 check sum, 2 format (another sentence, a wrong character, anything between sentences: reported once), 3 number over 15, 4 cut short (silence, or a new $), 5 value over 24 bits.
//   Every sentence starts with $, so after an error the next one is found without a pause. The reading is passed on when the line end is in.
//   Stripped: the sentence name and the form of the number (leading zeros). Never a jump: the sentence has no sequence number.
`default_nettype none
module in_nmea_v1 #(parameter [15:0] GAP = 16'd16709) (input wire clk, input wire rst, input wire cfg_we, input wire [3:0] cfg_a, input wire [11:0] cfg_d, input wire [7:0] b, input wire bv,
    output reg wv, output reg [31:0] word, output reg ev_bad, output reg [2:0] ev_why, output wire ev_jump, output wire [3:0] ev_jn);
    localparam IDLE = 0, HEAD = 1, ID = 2, VAL = 3, H1 = 4, H0 = 5, CR = 6, LF = 7, HUNT = 8;
    reg [3:0] st = IDLE; reg [2:0] p = 0; reg [7:0] cs = 0, rx = 0; reg [6:0] id = 0; reg [23:0] m = 0; reg [3:0] nd = 0; reg neg = 0, over = 0; reg [15:0] quiet = 0; assign ev_jump = 1'b0; assign ev_jn = 4'd0;
    localparam [39:0] HD = "PSNS,"; wire dig = (b >= "0" && b <= "9"), hexl = (b >= "A" && b <= "F"); wire [3:0] hx = dig ? b[3:0] : b[3:0] + 4'd9;
    wire [27:0] m10 = {4'd0, m} * 28'd10 + {24'd0, b[3:0]}; wire big = over || (neg ? (m > 24'h800000) : (m > 24'h7FFFFF));
    reg ok; always @* case (st)
        HEAD: ok = (b == HD[8*(3'd4 - p) +: 8]);
        ID:   ok = dig ? (p != 3'd2) : (b == "," && p != 0);
        VAL:  ok = dig || (b == "-" && nd == 0 && !neg) || (b == "*" && nd != 0);
        H1, H0: ok = dig || hexl;
        CR:   ok = (b == 8'd13);
        LF:   ok = (b == 8'd10);
        default: ok = 0;
    endcase
    always @(posedge clk) begin
        wv <= 0; ev_bad <= 0;
        if (rst) begin st <= IDLE; quiet <= 0; end
        else begin
            if (bv) quiet <= 0; else if (quiet != GAP) quiet <= quiet + 16'd1;
            if (!bv && quiet == GAP - 16'd1) begin if (st != IDLE && st != HUNT) begin ev_bad <= 1; ev_why <= 3'd4; end st <= IDLE; end
            if (bv) begin
                if (b == "$") begin
                    if (st != IDLE && st != HUNT) begin ev_bad <= 1; ev_why <= 3'd4; end
                    st <= HEAD; p <= 0; cs <= 0; id <= 0; m <= 0; nd <= 0; neg <= 0; over <= 0;
                end else if (st == HUNT) st <= HUNT;
                else if (!ok) begin ev_bad <= 1; ev_why <= 3'd2; st <= HUNT; end
                else begin
                    if (st <= VAL && b != "*") cs <= cs ^ b;
                    case (st)
                        HEAD: begin p <= p + 3'd1; if (p == 3'd4) begin st <= ID; p <= 0; end end
                        ID:   if (dig) begin id <= id * 7'd10 + {3'd0, b[3:0]}; p <= p + 3'd1; end else st <= VAL;
                        VAL:  if (dig) begin m <= m10[23:0]; if (nd == 4'd7) over <= 1; else nd <= nd + 4'd1; end else if (b == "-") neg <= 1; else st <= H1;
                        H1:   begin rx[7:4] <= hx; st <= H0; end
                        H0:   begin rx[3:0] <= hx; st <= CR; end
                        CR:   st <= LF;
                        default: begin
                            st <= IDLE;
                            if (rx != cs) begin ev_bad <= 1; ev_why <= 3'd1; end
                            else if (id > 7'd15) begin ev_bad <= 1; ev_why <= 3'd3; end
                            else if (big) begin ev_bad <= 1; ev_why <= 3'd5; end
                            else begin wv <= 1; word <= {id[3:0], 3'b011, 1'b0, neg ? 24'd0 - m : m}; end
                        end
                    endcase
                end
            end
        end
    end
endmodule
`default_nettype wire
