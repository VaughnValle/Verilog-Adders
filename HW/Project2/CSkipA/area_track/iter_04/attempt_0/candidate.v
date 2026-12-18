module FA(output sum, output cout, input a, input b, input cin);
  wire w0, w1, w2;

  assign w0   = a ^ b;
  assign sum  = w0 ^ cin;
  assign w1   = w0 & cin;
  assign w2   = a & b;
  assign cout = w1 | w2;
endmodule

// Full adder with propagate-select carry: when p = 0, a == b, so the
// generate a & b equals a; when p = 1 the carry-out equals the carry-in.
// The carry therefore reuses the sum's propagate XOR and needs no
// separate generate/kill gate.
module FA_PSel(output sum, output cout, input a, input b, input cin);
  wire p, sel1, sel0;

  assign p    = a ^ b;
  assign sum  = p ^ cin;
  assign sel1 = p & cin;
  assign sel0 = ~p & a;
  assign cout = sel1 | sel0;
endmodule

module SkipLogic(output cin_next, input [3:0] a, input [3:0] b, input cin, input cout);
  wire p0, p1, p2, p3, P, nP, P1Cout, P0Cout;

  assign p0 = a[0] ^ b[0];
  assign p1 = a[1] ^ b[1];
  assign p2 = a[2] ^ b[2];
  assign p3 = a[3] ^ b[3];
  assign P  = p0 & p1 & p2 & p3;

  assign nP       = ~P;
  assign P1Cout   = P & cin;
  assign P0Cout   = nP & cout;
  assign cin_next = P1Cout | P0Cout;
endmodule

module RCA4(output [3:0] sum, output cout, input [3:0] a, input [3:0] b, input cin);
  wire [3:1] c;

  FA fa0(.sum(sum[0]), .cout(c[1]), .a(a[0]), .b(b[0]), .cin(cin));
  FA fa1(.sum(sum[1]), .cout(c[2]), .a(a[1]), .b(b[1]), .cin(c[1]));
  FA fa2(.sum(sum[2]), .cout(c[3]), .a(a[2]), .b(b[2]), .cin(c[2]));
  FA fa3(.sum(sum[3]), .cout(cout), .a(a[3]), .b(b[3]), .cin(c[3]));
endmodule

module RCA4_PSel(output [3:0] sum, output cout, input [3:0] a, input [3:0] b, input cin);
  wire [3:1] c;

  FA_PSel fa0(.sum(sum[0]), .cout(c[1]), .a(a[0]), .b(b[0]), .cin(cin));
  FA_PSel fa1(.sum(sum[1]), .cout(c[2]), .a(a[1]), .b(b[1]), .cin(c[1]));
  FA_PSel fa2(.sum(sum[2]), .cout(c[3]), .a(a[2]), .b(b[2]), .cin(c[2]));
  FA_PSel fa3(.sum(sum[3]), .cout(cout), .a(a[3]), .b(b[3]), .cin(c[3]));
endmodule

module CSkipA16(output [15:0] sum, output cout, input [15:0] a, input [15:0] b);
  wire [4:0] block_carry;
  wire [3:0] ripple_cout;

  assign block_carry[0] = 1'b0;
  assign cout = block_carry[4];

  // Block 0: carry-in is constant 0, so a skip unit can never change the result
  // (P0 = 1 implies ripple_cout[0] = 0 = block_carry[0]); it is dropped.
  RCA4 rca0(.sum(sum[3:0]),   .cout(ripple_cout[0]), .a(a[3:0]),   .b(b[3:0]),   .cin(block_carry[0]));
  assign block_carry[1] = ripple_cout[0];

  // Block 1: keeps the fast generate/kill full adders (early part of the critical path).
  RCA4 rca1(.sum(sum[7:4]),   .cout(ripple_cout[1]), .a(a[7:4]),   .b(b[7:4]),   .cin(block_carry[1]));
  SkipLogic skip1(.cin_next(block_carry[2]), .a(a[7:4]),   .b(b[7:4]),   .cin(block_carry[1]), .cout(ripple_cout[1]));

  // Blocks 2 and 3: propagate-select full adders (no separate generate/kill gates).
  RCA4_PSel rca2(.sum(sum[11:8]),  .cout(ripple_cout[2]), .a(a[11:8]),  .b(b[11:8]),  .cin(block_carry[2]));
  SkipLogic skip2(.cin_next(block_carry[3]), .a(a[11:8]),  .b(b[11:8]),  .cin(block_carry[2]), .cout(ripple_cout[2]));

  RCA4_PSel rca3(.sum(sum[15:12]), .cout(ripple_cout[3]), .a(a[15:12]), .b(b[15:12]), .cin(block_carry[3]));
  SkipLogic skip3(.cin_next(block_carry[4]), .a(a[15:12]), .b(b[15:12]), .cin(block_carry[3]), .cout(ripple_cout[3]));
endmodule
