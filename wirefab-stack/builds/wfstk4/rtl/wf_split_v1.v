// wf_split_v1.v (build wfstk4): the splitter in front of the entrance of the first wirefab. A word goes in as it came; for every line of the table whose first name is the word's, a copy with the line's second name goes in behind it.
// So a name can have none, one or several further destinations, and each copy finds its own way like any other word. A copy is not looked up again: no word can multiply without end.
// The table (tab) is held outside, 17 bits a line: {used, name, second name}, a name = {group, channel} (word bits 27:24, 31:28). It can be changed while words are running: a word sees each line as it stands when it gets to it.
`default_nettype none
module wf_split_v1 #(parameter integer M = 16) (input wire clk, input wire rst, input wire [17*M-1:0] tab,
    input wire v, input wire [31:0] w, output wire r,                             // a word is taken when v and r are both 1
    input wire room, output wire wr, output wire [31:0] wd, output wire busy);    // into the queue
    reg on = 0; reg [31:0] h = 0; reg [4:0] i = 0; wire [16:0] t = tab[17*i[3:0] +: 17];
    wire hit = on && t[16] && t[15:8] == {h[27:24], h[31:28]};
    assign r = !on && room; assign wr = (v && r) || (hit && room); assign wd = on ? {t[3:0], t[7:4], h[23:0]} : w; assign busy = on;
    always @(posedge clk) if (rst) begin on <= 0; i <= 0; end
        else if (!on) begin i <= 0; if (v && r) begin h <= w; on <= 1; end end
        else if (!hit || room) begin i <= i + 1'b1; if (i == M - 1) on <= 0; end
endmodule
// the table: written and read back through the link of the id tables (wf_idtable_link_v1); line = {used, 15'd0, name, second name}
module wf_split_table_v1 #(parameter integer M = 16) (input wire clk, input wire rst, input wire we, input wire [5:0] wa, input wire [31:0] wd, input wire [5:0] ra, output wire [31:0] rd, output wire [17*M-1:0] tab);
    reg [17*M-1:0] m = 0; assign tab = m; wire [16:0] q = m[17*ra[3:0] +: 17]; assign rd = (ra < M) ? {q[16], 15'd0, q[15:0]} : 32'd0;
    always @(posedge clk) if (rst) m <= 0; else if (we && wa < M) m[17*wa[3:0] +: 17] <= {wd[31], wd[15:0]};
endmodule
`default_nettype wire
