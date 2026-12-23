// wf_idtable_link_v1.v (build wfsens4): the byte protocol of the id table on a byte link (the same rb/tb byte interface as the bridge: rb_data/rb_valid from the host, tb_data/tb_send/tb_busy to the host).
//   host -> card:  'W' (0x57), index, d0, d1, d2, d3   writes the 32-bit word (d0 = bits 7:0) to table word `index` (0..63)         card -> host: 'A' (0x41), index
//                  'R' (0x52), index                    reads table word `index`                                                    card -> host: 'R', index, d0, d1, d2, d3
//   any other byte at the start of a command, or an index above 63, counts in n_bad and is ignored (the parser then waits for the next command byte). n_wr counts writes.
// A command is taken as a whole; the next command may follow as soon as the reply has been handed to the link (the host reads the reply before sending the next, as the card scripts do).
`default_nettype none
module wf_idtable_link_v1 (
    input  wire clk, input wire rst,
    input  wire [7:0] rb_data, input wire rb_valid,
    output reg  [7:0] tb_data, output reg tb_send, input wire tb_busy,
    output reg  we, output reg [5:0] wa, output reg [31:0] wd, output reg [5:0] ra, input wire [31:0] rd,
    output reg  [15:0] n_bad, output reg [15:0] n_wr
);
    localparam IDLE = 0, WIDX = 1, WD = 2, RIDX = 3, SEND = 4;
    reg [2:0] st = IDLE; reg [2:0] k = 0; reg [31:0] sh = 0; reg [7:0] txb [0:5]; reg [2:0] txn = 0, txi = 0; reg rd_wait = 1'b0;
    always @(posedge clk) begin
        we <= 1'b0; tb_send <= 1'b0;
        if (rst) begin st <= IDLE; k <= 0; n_bad <= 0; n_wr <= 0; txn <= 0; txi <= 0; rd_wait <= 1'b0; end
        else begin
            case (st)
              IDLE: if (rb_valid) begin
                  if (rb_data == 8'h57) st <= WIDX; else if (rb_data == 8'h52) st <= RIDX; else n_bad <= n_bad + 16'd1;
              end
              WIDX: if (rb_valid) begin
                  if (rb_data > 8'd63) begin n_bad <= n_bad + 16'd1; st <= IDLE; end else begin wa <= rb_data[5:0]; k <= 0; st <= WD; end
              end
              WD: if (rb_valid) begin
                  sh <= {rb_data, sh[31:8]}; k <= k + 3'd1;
                  if (k == 3'd3) begin wd <= {rb_data, sh[31:8]}; we <= 1'b1; n_wr <= n_wr + 16'd1; txb[0] <= 8'h41; txb[1] <= {2'b00, wa}; txn <= 2; txi <= 0; st <= SEND; end
              end
              RIDX: if (rb_valid) begin
                  if (rb_data > 8'd63) begin n_bad <= n_bad + 16'd1; st <= IDLE; end else begin ra <= rb_data[5:0]; rd_wait <= 1'b1; st <= SEND; txn <= 0; end
              end
              SEND: begin
                  if (rd_wait) begin   // one clock for ra to settle (the read is combinational), then fill the reply
                      rd_wait <= 1'b0; txb[0] <= 8'h52; txb[1] <= {2'b00, ra}; txb[2] <= rd[7:0]; txb[3] <= rd[15:8]; txb[4] <= rd[23:16]; txb[5] <= rd[31:24]; txn <= 6; txi <= 0;
                  end else if (txi == txn) st <= IDLE;
                  else if (!tb_busy && !tb_send) begin tb_data <= txb[txi]; tb_send <= 1'b1; txi <= txi + 3'd1; end
              end
              default: st <= IDLE;
            endcase
        end
    end
endmodule
