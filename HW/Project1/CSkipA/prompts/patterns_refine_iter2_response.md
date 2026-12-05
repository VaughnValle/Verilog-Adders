{"new_patterns":[
{"a":"0x0F00","b":"0x0800","targets":["FUNC near-skip block 2 (bits 11:8)"],"reason":"Block 2 nibbles are a=1111 and b=1000. Bits 8, 9 and 10 propagate (a!=b). Bit 11 is a generate (both 1), so it is the only non-propagating bit. The low 8 bits are 0, so block_carry[2]=0 while ripple_cout[2]=1, and the two differ."},
{"a":"0x07FF","b":"0x0001","targets":["FUNC near-skip block 2 (bits 11:8)"],"reason":"Block 2 nibbles are a=0111 and b=0000. Bits 8, 9 and 10 propagate. Bit 11 is a kill (both 0), so it is the only non-propagating bit. Blocks 0 and 1 carry through (0xFF+1), so block_carry[2]=1 while ripple_cout[2]=0, and the two differ. This is the kill-type variant."},
{"a":"0x5000","b":"0xE000","targets":["FUNC near-skip block 3 (bits 15:12)"],"reason":"Block 3 nibbles are a=0101 and b=1110. Bits 12, 13 and 15 propagate. Bit 14 is a generate (both 1), so it is the only non-propagating bit. The low 12 bits are 0, so block_carry[3]=0 while ripple_cout[3]=1, and the two differ."},
{"a":"0x9FFF","b":"0x2001","targets":["FUNC near-skip block 3 (bits 15:12)"],"reason":"Block 3 nibbles are a=1001 and b=0010. Bits 12, 13 and 15 propagate. Bit 14 is a kill (both 0), so it is the only non-propagating bit. The low 12 bits are FFF+001, so block_carry[3]=1 while ripple_cout[3]=0, and the two differ. This is the kill-type variant."}
],
"unreachable":[
{"target":"TOGGLE dut.block_carry[0] (0->1 and 1->0)","why":"block_carry[0] is tied to 1'b0, so it can never toggle."},
{"target":"TOGGLE dut.rca0.cin[0]","why":"It is driven by block_carry[0], which is the constant 0."},
{"target":"TOGGLE dut.rca0.fa0.cin[0]","why":"It is driven by block_carry[0], which is the constant 0."},
{"target":"TOGGLE dut.skip0.cin[0]","why":"It is driven by block_carry[0], which is the constant 0."},
{"target":"TOGGLE dut.rca0.fa0.w1","why":"w1 = w0 & cin and cin is always 0, so w1 stays 0."},
{"target":"TOGGLE dut.skip0.P1Cout","why":"P1Cout = P & cin and cin is always 0, so it stays 0."},
{"target":"COMB rca0.fa0 line 5 (sum = w0 ^ cin) missed combos 01 and 11","why":"These combos need cin=1, but fa0.cin is tied to 0."},
{"target":"COMB rca0.fa0 line 6 (w1 = w0 & cin) missed combo 11","why":"This combo needs cin=1, but fa0.cin is tied to 0."},
{"target":"COMB rca0.fa0 line 8 (cout = w1 | w2) missed combo 1-","why":"This combo needs w1=1, which requires cin=1, but cin is tied to 0."},
{"target":"COMB skip0 line 21 (P1Cout = P & cin) missed combo 11","why":"This combo needs cin=1, but skip0.cin is tied to 0."},
{"target":"COMB skip0 line 23 (cin_next = P1Cout | P0Cout) missed combo 1-","why":"This combo needs P1Cout=1, which requires cin=1, but skip0.cin is tied to 0."}
]}