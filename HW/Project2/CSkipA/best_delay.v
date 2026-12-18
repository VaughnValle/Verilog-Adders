module FA(output sum, output cout, input a, input b, input cin);
  wire w0, w1, w2;

  assign w0   = a ^ b;
  assign sum  = w0 ^ cin;
  assign w1   = w0 & cin;
  assign w2   = a & b;
  assign cout = w1 | w2;
endmodule

// Skip unit for an N-bit block: block propagate P from the operand bits,
// selects the block carry-in when P = 1, else the block generate.
module SkipLogic #(parameter N = 4) (output cin_next, input [N-1:0] a, input [N-1:0] b, input cin, input cout);
  wire [N-1:0] p;
  wire P, nP, P1Cout, P0Cout;

  assign p        = a ^ b;
  assign P        = &p;
  assign nP       = ~P;
  assign P1Cout   = P & cin;
  assign P0Cout   = nP & cout;
  assign cin_next = P1Cout | P0Cout;
endmodule

// N-bit ripple-carry block built from FA instances.
module RCA #(parameter N = 4) (output [N-1:0] sum, output cout, input [N-1:0] a, input [N-1:0] b, input cin);
  wire [N:0] c;
  genvar i;

  assign c[0] = cin;
  generate
    for (i = 0; i < N; i = i + 1) begin : g_bit
      FA fa(.sum(sum[i]), .cout(c[i+1]), .a(a[i]), .b(b[i]), .cin(c[i]));
    end
  endgenerate
  assign cout = c[N];
endmodule

// Carry-only N-bit ripple chain with carry-in fixed to 0: its carry-out is
// the block generate G, independent of the block carry-in.
// The sum outputs are left unused and are removed by synthesis.
module RCAGen #(parameter N = 4) (output gen, input [N-1:0] a, input [N-1:0] b);
  wire [N:0] c;
  wire [N-1:0] unused_sum;
  genvar i;

  assign c[0] = 1'b0;
  generate
    for (i = 0; i < N; i = i + 1) begin : g_bit
      FA fa(.sum(unused_sum[i]), .cout(c[i+1]), .a(a[i]), .b(b[i]), .cin(c[i]));
    end
  endgenerate
  assign gen = c[N];
endmodule

module CSkipA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);
  // Block partition 2-3-4-4-3: [1:0], [4:2], [8:5], [12:9], [15:13]
  wire [5:0] block_carry;
  wire [4:1] ripple_cout;
  wire [4:1] block_gen;

  assign block_carry[0] = 1'b0;
  assign cout = block_carry[5];

  // Block 0 (2 bits): carry-in is the constant 0, so its skip unit is
  // provably useless; the ripple carry-out drives block 1 directly.
  RCA #(2) rca0(.sum(sum[1:0]), .cout(block_carry[1]), .a(a[1:0]), .b(b[1:0]), .cin(block_carry[0]));

  // Block 1 (3 bits)
  RCA       #(3) rca1 (.sum(sum[4:2]), .cout(ripple_cout[1]), .a(a[4:2]), .b(b[4:2]), .cin(block_carry[1]));
  RCAGen    #(3) gen1 (.gen(block_gen[1]), .a(a[4:2]), .b(b[4:2]));
  SkipLogic #(3) skip1(.cin_next(block_carry[2]), .a(a[4:2]), .b(b[4:2]), .cin(block_carry[1]), .cout(block_gen[1]));

  // Block 2 (4 bits)
  RCA       #(4) rca2 (.sum(sum[8:5]), .cout(ripple_cout[2]), .a(a[8:5]), .b(b[8:5]), .cin(block_carry[2]));
  RCAGen    #(4) gen2 (.gen(block_gen[2]), .a(a[8:5]), .b(b[8:5]));
  SkipLogic #(4) skip2(.cin_next(block_carry[3]), .a(a[8:5]), .b(b[8:5]), .cin(block_carry[2]), .cout(block_gen[2]));

  // Block 3 (4 bits)
  RCA       #(4) rca3 (.sum(sum[12:9]), .cout(ripple_cout[3]), .a(a[12:9]), .b(b[12:9]), .cin(block_carry[3]));
  RCAGen    #(4) gen3 (.gen(block_gen[3]), .a(a[12:9]), .b(b[12:9]));
  SkipLogic #(4) skip3(.cin_next(block_carry[4]), .a(a[12:9]), .b(b[12:9]), .cin(block_carry[3]), .cout(block_gen[3]));

  // Block 4 (3 bits)
  RCA       #(3) rca4 (.sum(sum[15:13]), .cout(ripple_cout[4]), .a(a[15:13]), .b(b[15:13]), .cin(block_carry[4]));
  RCAGen    #(3) gen4 (.gen(block_gen[4]), .a(a[15:13]), .b(b[15:13]));
  SkipLogic #(3) skip4(.cin_next(block_carry[5]), .a(a[15:13]), .b(b[15:13]), .cin(block_carry[4]), .cout(block_gen[4]));
endmodule
