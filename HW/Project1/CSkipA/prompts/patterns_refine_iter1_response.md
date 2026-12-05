```json
{
  "new_patterns": [
    {
      "a": "0xAB57",
      "b": "0x468A",
      "targets": [
        "FUNC near-skip block 0 bit 1",
        "FUNC near-skip block 1 bit 5",
        "FUNC near-skip block 2 bit 9",
        "FUNC near-skip block 3 bit 12"
      ],
      "reason": "Block 0 uses a[3:0]=0111 and b[3:0]=1010. Bit 1 is the only non-propagating bit (both 1) and bits 0, 2, 3 propagate. cin=0 and ripple_cout=1, so they differ, and block_carry[1]=1. Block 1 uses a=0101 and b=1000. Bit 5 is the only kill bit (both 0), cin=1 and ripple_cout=0, so block_carry[2]=0. Block 2 uses a=1011 and b=0110. Bit 9 is the only generate bit, cin=0 and ripple_cout=1, so block_carry[3]=1. Block 3 uses a=1010 and b=0100. Bit 12 is the only kill bit (both 0), cin=1 and ripple_cout=0."
    },
    {
      "a": "0x5555",
      "b": "0x8E2E",
      "targets": [
        "FUNC near-skip block 0 bit 2",
        "FUNC near-skip block 1 bit 7",
        "FUNC near-skip block 2 bit 10",
        "FUNC near-skip block 3 bit 13"
      ],
      "reason": "Block 0 uses a=0101 and b=1110. Bit 2 is the only generate bit, bits 0, 1, 3 propagate, cin=0 and ripple_cout=1. Block 1 uses a=0101 and b=0010. Bit 7 is the only kill bit, cin=1 and ripple_cout=0. Block 2 uses a=0101 and b=1110. Bit 10 is the only generate bit, cin=0 and ripple_cout=1, which makes block_carry[3]=1. Block 3 uses a=0101 and b=1000. Bit 13 is the only kill bit, cin=1 and ripple_cout=0."
    },
    {
      "a": "0x9099",
      "b": "0x2E0E",
      "targets": [
        "FUNC near-skip block 0 bit 3",
        "FUNC near-skip block 2 bit 11",
        "FUNC near-skip block 3 bit 14"
      ],
      "reason": "Block 0 uses a=1001 and b=1110. Bit 3 is the only generate bit, bits 0, 1, 2 propagate, cin=0 and ripple_cout=1. Block 1 is 0/0 (all kill), which absorbs the carry and gives block_carry[2]=0. Block 2 uses a=1001 and b=1110. Bit 11 is the only generate bit with cin=0, so ripple_cout=1 and block_carry[3]=1. Block 3 uses a=1001 and b=0010. Bit 14 is the only kill bit, cin=1 and ripple_cout=0."
    }
  ],
  "unreachable": [
    {"target": "TOGGLE dut.block_carry[0] (0->1 and 1->0)", "why": "Tied to constant 1'b0, so it can never toggle."},
    {"target": "TOGGLE dut.rca0.cin", "why": "Connected to block_carry[0], which is the constant 0 tie-off."},
    {"target": "TOGGLE dut.rca0.fa0.cin", "why": "Driven by the constant-0 block carry-in."},
    {"target": "TOGGLE dut.rca0.fa0.w1", "why": "w1 = w0 & cin and cin is always 0, so w1 is always 0."},
    {"target": "TOGGLE dut.skip0.cin", "why": "Driven by the constant-0 block carry-in."},
    {"target": "TOGGLE dut.skip0.P1Cout", "why": "P1Cout = P & cin and cin is always 0, so P1Cout is always 0."},
    {"target": "COMB rca0.fa0 line 5 sum = w0 ^ cin, combos 01 and 11", "why": "Both need cin=1, but fa0.cin is always 0."},
    {"target": "COMB rca0.fa0 line 6 w1 = w0 & cin, combo 11", "why": "Needs cin=1, which never happens."},
    {"target": "COMB rca0.fa0 line 8 cout = w1 | w2, combo 1-", "why": "Needs w1=1, but w1 is always 0."},
    {"target": "COMB skip0 line 21 P1Cout = P & cin, combo 11", "why": "Needs cin=1, which never happens."},
    {"target": "COMB skip0 line 23 cin_next = P1Cout | P0Cout, combo 1-", "why": "Needs P1Cout=1, but it is always 0."}
  ]
}
```