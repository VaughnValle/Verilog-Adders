# Automated architecture audit: `final_adder16.v`

Top module expected: `CSkipA16` (16-bit)

## Hard violations (behavioural shortcuts / state)

- none

## Warnings

- none

## Modules defined

- `FA`
- `SkipLogic`
- `RCA4`
- `CSkipA16`

## Instance count per module type (elaborated)

| Module | Instances |
|---|---|
| `FA` | 16 |
| `RCA4` | 4 |
| `SkipLogic` | 4 |

## Elaborated instance tree

```
adder16_tb_stimulus  <(generate block)>
  dut  <(generate block)>
    rca0  <RCA4>
      fa0  <FA>
      fa1  <FA>
      fa2  <FA>
      fa3  <FA>
    rca1  <RCA4>
      fa0  <FA>
      fa1  <FA>
      fa2  <FA>
      fa3  <FA>
    rca2  <RCA4>
      fa0  <FA>
      fa1  <FA>
      fa2  <FA>
      fa3  <FA>
    rca3  <RCA4>
      fa0  <FA>
      fa1  <FA>
      fa2  <FA>
      fa3  <FA>
    skip0  <SkipLogic>
    skip1  <SkipLogic>
    skip2  <SkipLogic>
    skip3  <SkipLogic>
```

## Manual audit checklist (fill in)

- [ ] Required hierarchy and submodules exist (compare with spec)
- [ ] Carry / prefix structure matches the specification
- [ ] Widths and indices correct
- [ ] Repeated instances cover all bits exactly once
- [ ] No behavioural shortcut replaced the architecture
- [ ] No latches, clocks, or state
- [ ] Every output driven for every input combination
