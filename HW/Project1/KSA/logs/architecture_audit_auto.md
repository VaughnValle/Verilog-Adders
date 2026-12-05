# Automated architecture audit: `final_adder16.v`

Top module expected: `KSA16` (16-bit)

## Hard violations (behavioural shortcuts / state)

- none

## Warnings

- none

## Modules defined

- `Square`
- `BigCircle`
- `SmallCircle`
- `Triangle`
- `KSA16`

## Instance count per module type (elaborated)

| Module | Instances |
|---|---|
| `BigCircle` | 49 |
| `SmallCircle` | 16 |
| `Square` | 16 |
| `Triangle` | 16 |

## Elaborated instance tree

```
adder16_tb_stimulus  <(generate block)>
  dut  <(generate block)>
    bc1_1  <BigCircle>
    bc1_10  <BigCircle>
    bc1_11  <BigCircle>
    bc1_12  <BigCircle>
    bc1_13  <BigCircle>
    bc1_14  <BigCircle>
    bc1_15  <BigCircle>
    bc1_2  <BigCircle>
    bc1_3  <BigCircle>
    bc1_4  <BigCircle>
    bc1_5  <BigCircle>
    bc1_6  <BigCircle>
    bc1_7  <BigCircle>
    bc1_8  <BigCircle>
    bc1_9  <BigCircle>
    bc2_10  <BigCircle>
    bc2_11  <BigCircle>
    bc2_12  <BigCircle>
    bc2_13  <BigCircle>
    bc2_14  <BigCircle>
    bc2_15  <BigCircle>
    bc2_2  <BigCircle>
    bc2_3  <BigCircle>
    bc2_4  <BigCircle>
    bc2_5  <BigCircle>
    bc2_6  <BigCircle>
    bc2_7  <BigCircle>
    bc2_8  <BigCircle>
    bc2_9  <BigCircle>
    bc3_10  <BigCircle>
    bc3_11  <BigCircle>
    bc3_12  <BigCircle>
    bc3_13  <BigCircle>
    bc3_14  <BigCircle>
    bc3_15  <BigCircle>
    bc3_4  <BigCircle>
    bc3_5  <BigCircle>
    bc3_6  <BigCircle>
    bc3_7  <BigCircle>
    bc3_8  <BigCircle>
    bc3_9  <BigCircle>
    bc4_10  <BigCircle>
    bc4_11  <BigCircle>
    bc4_12  <BigCircle>
    bc4_13  <BigCircle>
    bc4_14  <BigCircle>
    bc4_15  <BigCircle>
    bc4_8  <BigCircle>
    bc4_9  <BigCircle>
    sc0  <SmallCircle>
    sc1  <SmallCircle>
    sc10  <SmallCircle>
    sc11  <SmallCircle>
    sc12  <SmallCircle>
    sc13  <SmallCircle>
    sc14  <SmallCircle>
    sc15  <SmallCircle>
    sc2  <SmallCircle>
    sc3  <SmallCircle>
    sc4  <SmallCircle>
    sc5  <SmallCircle>
    sc6  <SmallCircle>
    sc7  <SmallCircle>
    sc8  <SmallCircle>
    sc9  <SmallCircle>
    sq0  <Square>
    sq1  <Square>
    sq10  <Square>
    sq11  <Square>
    sq12  <Square>
    sq13  <Square>
    sq14  <Square>
    sq15  <Square>
    sq2  <Square>
    sq3  <Square>
    sq4  <Square>
    sq5  <Square>
    sq6  <Square>
    sq7  <Square>
    sq8  <Square>
    sq9  <Square>
    tr0  <Triangle>
    tr1  <Triangle>
    tr10  <Triangle>
    tr11  <Triangle>
    tr12  <Triangle>
    tr13  <Triangle>
    tr14  <Triangle>
    tr15  <Triangle>
    tr2  <Triangle>
    tr3  <Triangle>
    tr4  <Triangle>
    tr5  <Triangle>
    tr6  <Triangle>
    tr7  <Triangle>
    tr8  <Triangle>
    tr9  <Triangle>
```

## Manual audit checklist (fill in)

- [ ] Required hierarchy and submodules exist (compare with spec)
- [ ] Carry / prefix structure matches the specification
- [ ] Widths and indices correct
- [ ] Repeated instances cover all bits exactly once
- [ ] No behavioural shortcut replaced the architecture
- [ ] No latches, clocks, or state
- [ ] Every output driven for every input combination
