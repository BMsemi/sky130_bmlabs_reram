# IP catalog

| Product | Open-PDK cell name | Capability | Interface | Release state |
|---|---|---|---|---|
| X2 | `sky130_bmlabs_reram__cim32x32` | program/read plus compute-in-memory dot product | selectable raw signals or Wishbone, plus analog/test pins | Supplied black-box GDS/LEF; uncharacterized Liberty; validation pending |
| X2 | `sky130_bmlabs_reram__cim32x32wb` | program/read plus compute-in-memory dot product | Wishbone | Physical release available |
| X1 | `sky130_bmlabs_reram__nvm32x32wb` | non-volatile program/read | Wishbone | Physical release available |

The names describe capability and interface, not the consuming project.
The selectable-interface macro has 281 LEF pins and a matching behavioral/header
interface. Its supplied GDS labels both dead-time pin rectangles as bit 0,
leaving bit 1 unlabeled; its Liberty shell is not characterized. It is not a
signoff hard macro. See [RAW_INTERFACE.md](RAW_INTERFACE.md) for current names,
shared behavioral clock/reset wiring and the physical release gate.
