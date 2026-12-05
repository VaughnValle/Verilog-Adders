```json
{"new_patterns":[
{"a":"0xFFFF","b":"0xAAAA","targets":["bc1_2.e","bc1_4.e","bc1_8.e","bc1_10.e","bc1_12.e","bc1_14.e","bc1_<even>.G (-1 combo)","bc1_<even>.e (11 combo)"],"reason":"Odd bits generate (a=1,b=1) and even bits propagate (a=1,b=0). For every even i, bc1_i gets Pi=p[i]=1 and GiPrev=g[i-1]=1, so e=1 (combo 11) and G is raised by e alone. This gives the 0->1 toggle on e."},
{"a":"0xFFFF","b":"0x5555","targets":["bc1_3.e","bc1_11.e","bc1_13.e","bc1_15.e","bc1_<odd>.G (-1 combo)","bc1_<odd>.e (11 combo)"],"reason":"Even bits generate and odd bits propagate. For odd i, p[i]=1 and g[i-1]=1, so e=1. Following the previous pattern, the even-node e values fall (1->0). The odd-node e values rise here, and the next pattern drops them, which covers bc1_13.e 1->0."},
{"a":"0xFFFF","b":"0x6666","targets":["bc2_4.e","bc2_8.e","bc2_12.e","bc2_<4,8,12> e 11 combo","bc2_<4,8,12>.G (-1 combo)"],"reason":"Each nibble (bit3..0) has b=0110 with a=1111, so bits 3 and 0 propagate and bits 2 and 1 generate. For i=4,8,12: p1[i]=p[i]&p[i-1]=1 (bit0 of the nibble and bit3 below it), and g1[i-2]=1 from the bit-2 generate. So e=Pi&GiPrev=1. The bc1 e nets also toggle back to 0 where this changes them."},
{"a":"0xFFFF","b":"0xCCCC","targets":["bc2_5.e","bc2_9.e","bc2_13.e","bc2_14.e","bc2_15.e","bc2_<5,9,13> e 11 combo","bc2_<5,9,13>.G (-1 combo)"],"reason":"Each nibble has b=1100 with a=1111, so bits 3 and 2 generate and bits 1 and 0 propagate. For i=5,9,13: p1[i]=p[i]&p[i-1]=1 (bits 1 and 0), and g1[i-2]=g[3]|... =1. So e=1. The next pattern drops bc2_14.e and bc2_15.e (1->0), because the previous pattern left them at 1."},
{"a":"0x01F0","b":"0x0010","targets":["bc3_8.e","bc3_8.e 11 combo","bc3_8.G (-1 combo)"],"reason":"Bit 4 generates and bits 5..8 propagate. p2[8] covers bits 8..5 and equals 1. g2[4] covers span [4:1] and equals 1 from the bit-4 generate. So e=Pi&GiPrev=1 at bc3_8."},
{"a":"0x03E0","b":"0x0020","targets":["bc3_9.e","bc3_9.e 11 combo","bc3_9.G (-1 combo)"],"reason":"Bit 5 generates and bits 6..9 propagate. p2[9]=1 and g2[5] (span [5:2])=1. So e=1 at bc3_9."},
{"a":"0x07C0","b":"0x0040","targets":["bc3_10.e","bc3_10.e 11 combo","bc3_10.G (-1 combo)"],"reason":"Bit 6 generates and bits 7..10 propagate. p2[10]=1 and g2[6] (span [6:3])=1. So e=1 at bc3_10. The bc3_8 and bc3_9 e values fall back to 0, which gives 1->0 toggles."},
{"a":"0x0F80","b":"0x0080","targets":["bc3_11.e","bc3_11.e 11 combo","bc3_11.G (-1 combo)"],"reason":"Bit 7 generates and bits 8..11 propagate. p2[11]=1 and g2[7] (span [7:4])=1. So e=1 at bc3_11. bc3_10.e falls to 0, which gives its 1->0 toggle."}
],
"unreachable":[
{"target":"adder16_tb_stimulus.dut.cin","why":"cin is tied to 1'b0 and has no input that can change it, so it never toggles."},
{"target":"adder16_tb_stimulus.dut.tr0.CiPrev","why":"It is connected directly to the constant cin=0, so it cannot toggle."},
{"target":"adder16_tb_stimulus.dut.tr0 line 18 (Si = Pi ^ CiPrev) combos 01 and 11","why":"Both combos need CiPrev=1, but CiPrev is tied to constant 0."}
]}
```