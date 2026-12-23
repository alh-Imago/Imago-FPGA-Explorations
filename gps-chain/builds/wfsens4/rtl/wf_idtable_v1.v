// wf_idtable_v1.v (build wfsens4): the host-loaded id table. 64 words of 32 bits in registers (distributed memory): words 0..15 = id entries (one per id), words 16..63 = the job addresses (job j: words 16 + 3j, +1, +2 = IN_BASE, LEN_A, script address, 21 bits each).
// Id entry layout (shape fixed on the card, fields reserved for later): [31:30] kind (0 sink, 1 S-Core job, 2 wirefab function node (reserved), 3 drop), [29:26] job, [25:24] member bits, [23:21] protocol, [20:16] key slot, [15:0] reserved.
// After reset every id entry is kind 3 (drop) and every job address is 0, so a card with no table loaded cannot misroute a word. One write port (the host), read ports for the front end (by id) and the adapter (by job), and a read-back port for the host. Reads are combinational.
`default_nettype none
module wf_idtable_v1 (
    input  wire clk, input wire rst,
    input  wire we, input wire [5:0] wa, input wire [31:0] wd,         // host write
    input  wire [5:0] ra, output wire [31:0] rd,                       // host read-back
    input  wire [3:0] q_id, output wire [31:0] q_entry,                // front end: entry of an id
    input  wire [3:0] q_job, output wire [20:0] q_in_base, output wire [20:0] q_len_a, output wire [20:0] q_script   // adapter: addresses of a job
);
    reg [31:0] m [0:63]; integer i;
    initial begin for (i = 0; i < 64; i = i + 1) m[i] = (i < 16) ? 32'hC0000000 : 32'd0; end
    always @(posedge clk) begin
        if (rst) begin for (i = 0; i < 64; i = i + 1) m[i] <= (i < 16) ? 32'hC0000000 : 32'd0; end
        else if (we) m[wa] <= wd;
    end
    assign rd = m[ra]; assign q_entry = m[{2'b00, q_id}];
    wire [5:0] jb = 6'd16 + {q_job, 1'b0} + {2'b00, q_job};          // 16 + 3 * job
    assign q_in_base = m[jb][20:0]; assign q_len_a = m[jb + 6'd1][20:0]; assign q_script = m[jb + 6'd2][20:0];
endmodule
