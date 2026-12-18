module FA(output sum, output cout, input a, input b, input cin);
  wire w0, w1, w2;

  assign w0   = a ^ b;
  assign sum  = w0 ^ cin;
  assign w1   = w0 & cin;
  assign w2   = a & b;
  assign cout = w1 | w2;
endmodule

// Block skip unit: block propagate from the operand bits, then
// select the block carry-in when the block fully propagates,
// else the (carry-in independent) block carry-out / generate.
module SkipLogic #(parameter N = 4)
                 (output cin_next, input [N-1:0] a, input [N-1:0] b, input cin, input cout);
  wire [N-1:0] p;
  wire P, nP, P1Cout, P0Cout;

  assign p  = a ^ b;
  assign P  = &p;

  assign nP       = ~P;
  assign P1Cout   = P & cin;
  assign P0Cout   = nP & cout;
  assign cin_next = P1Cout | P0Cout;
endmodule

// N-bit ripple-carry block built from FA cells.
module RCA #(parameter N = 4)
           (output [N-1:0] sum, output cout, input [N-1:0] a, input [N-1:0] b, input cin);
  wire [N:0] c;

  assign c[0] = cin;
  assign cout = c[N];

  genvar i;
  generate
    for (i = 0; i < N; i = i + 1) begin : g_fa
      FA fa(.sum(sum[i]), .cout(c[i+1]), .a(a[i]), .b(b[i]), .cin(c[i]));
    end
  endgenerate
endmodule

// Carry-only ripple chain with carry-in fixed to 0: its carry-out is the
// block generate G, which does not depend on the block carry-in.
// The sum outputs are left unused and are removed by synthesis.
module RCAGen #(parameter N = 4)
              (output gen, input [N-1:0] a, input [N-1:0] b);
  wire [N:0] c;
  wire [N-1:0] unused_sum;

  assign c[0] = 1'b0;
  assign gen  = c[N];

  genvar i;
  generate
    for (i = 0; i < N; i = i + 1) begin : g_fa
      FA fa(.sum(unused_sum[i]), .cout(c[i+1]), .a(a[i]), .b(b[i]), .cin(c[i]));
    end
  endgenerate
endmodule

module CSkipA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);
  // Variable block sizes 2-3-4-4-3:
  //   block 0: bits [1:0], block 1: [4:2], block 2: [8:5],
  //   block 3: [12:9],     block 4: [15:13]
  wire [5:0] block_carry;
  wire       ripple_cout0;
  wire [4:1] ripple_cout;
  wire [4:1] block_gen;

  assign block_carry[0] = 1'b0;
  assign cout = block_carry[5];

  // Block 0: carry-in is 0, so the ripple carry-out already equals the block generate.
  RCA #(2) rca0(.sum(sum[1:0]), .cout(ripple_cout0), .a(a[1:0]), .b(b[1:0]), .cin(block_carry[0]));
  SkipLogic #(2) skip0(.cin_next(block_carry[1]), .a(a[1:0]), .b(b[1:0]),
                       .cin(block_carry[0]), .cout(ripple_cout0));

  // Blocks 1-4: the skip mux selects the carry-in when P=1, else the cin-independent generate.
  RCA #(3) rca1(.sum(sum[4:2]), .cout(ripple_cout[1]), .a(a[4:2]), .b(b[4:2]), .cin(block_carry[1]));
  RCAGen #(3) gen1(.gen(block_gen[1]), .a(a[4:2]), .b(b[4:2]));
  SkipLogic #(3) skip1(.cin_next(block_carry[2]), .a(a[4:2]), .b(b[4:2]),
                       .cin(block_carry[1]), .cout(block_gen[1]));

  RCA #(4) rca2(.sum(sum[8:5]), .cout(ripple_cout[2]), .a(a[8:5]), .b(b[8:5]), .cin(block_carry[2]));
  RCAGen #(4) gen2(.gen(block_gen[2]), .a(a[8:5]), .b(b[8:5]));
  SkipLogic #(4) skip2(.cin_next(block_carry[3]), .a(a[8:5]), .b(b[8:5]),
                       .cin(block_carry[2]), .cout(block_gen[2]));

  RCA #(4) rca3(.sum(sum[12:9]), .cout(ripple_cout[3]), .a(a[12:9]), .b(b[12:9]), .cin(block_carry[3]));
  RCAGen #(4) gen3(.gen(block_gen[3]), .a(a[12:9]), .b(b[12:9]));
  SkipLogic #(4) skip3(.cin_next(block_carry[4]), .a(a[12:9]), .b(b[12:9]),
                       .cin(block_carry[3]), .cout(block_gen[3]));

  RCA #(3) rca4(.sum(sum[15:13]), .cout(ripple_cout[4]), .a(a[15:13]), .b(b[15:13]), .cin(block_carry[4]));
  RCAGen #(3) gen4(.gen(block_gen[4]), .a(a[15:13]), .b(b[15:13]));
  SkipLogic #(3) skip4(.cin_next(block_carry[5]), .a(a[15:13]), .b(b[15:13]),
                       .cin(block_carry[4]), .cout(block_gen[4]));
endmodule
