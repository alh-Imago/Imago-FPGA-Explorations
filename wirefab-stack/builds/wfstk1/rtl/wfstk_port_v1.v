// wfstk_port_v1.v (build wfstk1): the PC's side of a chip of joined wirefabs, over one byte link (JTAG user register 4).
//   PC -> chip:  'D' word(4, high byte first)  into the queue in front of the first wirefab (512 places)      'E' stages  bit i = 1: stage i works (its live way in is open)
//                'T' stage   the serial link (register 2) and the table link (register 3) go to this stage     'S' status      'V' name      'Z' counters to 0
//   chip -> PC, always 12 bytes:  'O' stage cell flags word(4) time(4)   a finished word; flags: bit 0 = could not be delivered, bit 1 = route searched
//                'S' waiting-in(2) lost-in(2) flags(1: a joint ran over, 2: a record was lost) peak-of-the-joints(1) held(4: clocks in which the first stage had a word but no room behind it) 0      'V' name(8) stages 0 0
//   time = clocks since the last 'Z'.
`default_nettype none
module wfstk_port_v1 #(parameter integer NS = 2, parameter [63:0] NAME = 0) (input wire clk, input wire rst, input wire [7:0] rb_data, input wire rb_valid, output reg [7:0] tb_data, output reg tb_send, input wire tb_busy,
    output wire iv, output wire [31:0] iw, input wire itake, output reg [NS-1:0] on, output reg [2:0] sel,
    input wire [NS-1:0] rv, input wire [56*NS-1:0] rd, output wire [NS-1:0] rtake, input wire held, input wire over, input wire [7:0] peak, output wire trouble);
    reg [31:0] im [0:511]; reg [9:0] iwp = 0, irp = 0; reg [31:0] iq = 0; reg iqv = 0; wire [9:0] in_n = iwp - irp; reg [15:0] lost_in = 0; reg [31:0] t = 0, heldc = 0;
    wire load = !iqv && (iwp != irp); assign iv = iqv; assign iw = iq;
    reg [95:0] om [0:255]; reg [8:0] ow = 0, or_ = 0; reg [95:0] oq = 0; reg [3:0] on_ = 0; reg pend = 0; wire [8:0] o_n = ow - or_; reg lost_out = 0;
    // records of the stages, in turn; a stage waits (its rv stays) until its record is taken
    reg [2:0] k; reg any; integer i; always @* begin any = 0; k = 0; for (i = NS - 1; i >= 0; i = i - 1) if (rv[i]) begin any = 1; k = i; end end
    reg st_req = 0, v_req = 0; wire roomo = (o_n < 9'd250); wire take = any && roomo && !st_req && !v_req; assign rtake = take ? ({{(NS-1){1'b0}}, 1'b1} << k) : {NS{1'b0}}; wire [55:0] rec = rd >> (56 * k);
    reg [2:0] st = 0; reg [7:0] c = 0; reg [31:0] a = 0; reg [2:0] n = 0; assign trouble = over | lost_out | (lost_in != 0);
    always @(posedge clk) begin
        tb_send <= 0; t <= t + 1; if (held) heldc <= heldc + 1;
        if (rst) begin iwp <= 0; irp <= 0; iqv <= 0; ow <= 0; or_ <= 0; pend <= 0; on_ <= 0; on <= 0; sel <= 0; st <= 0; lost_in <= 0; st_req <= 0; v_req <= 0; t <= 0; heldc <= 0; lost_out <= 0; end
        else begin
            if (itake) iqv <= 0; if (load) begin iq <= im[irp[8:0]]; iqv <= 1; irp <= irp + 1'b1; end
            if (rb_valid) case (st)
                0: begin c <= rb_data; n <= (rb_data == "D") ? 3'd4 : 3'd1; case (rb_data) "D", "E", "T": st <= 1; "S": st_req <= 1; "V": v_req <= 1; "Z": begin t <= 0; heldc <= 0; lost_in <= 0; end default: ; endcase end
                default: begin
                    a <= {a[23:0], rb_data}; n <= n - 1'b1;
                    if (n == 1) begin st <= 0; case (c) "E": on <= rb_data[NS-1:0]; "T": sel <= rb_data[2:0]; default: if (in_n[9]) lost_in <= lost_in + 1'b1; else begin im[iwp[8:0]] <= {a[23:0], rb_data}; iwp <= iwp + 1'b1; end endcase end
                end
            endcase
            // one record a clock into the queue to the PC
            if (st_req && !o_n[8]) begin st_req <= 0; om[ow[7:0]] <= {"S", 6'd0, in_n, lost_in, 6'd0, lost_out, over, peak, heldc, 8'd0}; ow <= ow + 1'b1; end
            else if (v_req && !o_n[8]) begin v_req <= 0; om[ow[7:0]] <= {"V", NAME, 5'd0, NS[2:0], 16'd0}; ow <= ow + 1'b1; end
            else if (take) begin om[ow[7:0]] <= {"O", rec, t}; ow <= ow + 1'b1; end
            // and byte by byte out
            if (on_ == 0) begin if (o_n != 0) begin oq <= om[or_[7:0]]; or_ <= or_ + 1'b1; on_ <= 4'd12; end end
            else if (!tb_busy && !tb_send) begin tb_data <= oq[95:88]; tb_send <= 1; oq <= oq << 8; on_ <= on_ - 1'b1; end
        end
    end
endmodule
`default_nettype wire
