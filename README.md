# sky130_bmlabs_reram

Reusable SKY130 ReRAM hard-macro library from BM Labs.

This repository is the **IP source repository**. Chip projects consume a pinned
revision of it as a Git submodule; project-specific wrappers, placement, PDN and
routing constraints stay in the chip project repository.

## Cell catalog

| Cell | Function | Interface | Release state |
|---|---|---|---|
| `sky130_bmlabs_reram__cim32x32` | 32 x 32 ReRAM compute-in-memory accelerator | Selectable raw signals or Wishbone, plus analog/test pins | Supplied black-box GDS/LEF; uncharacterized Liberty; physical validation pending |
| `sky130_bmlabs_reram__cim32x32wb` | 32 x 32 ReRAM compute-in-memory accelerator | 32-bit Wishbone plus analog/test pins | Released; 1910 x 2010.14 um |
| `sky130_bmlabs_reram__nvm32x32wb` | 32 x 32 ReRAM non-volatile memory | 32-bit Wishbone plus analog/test pins | Released; 1910 x 2010.14 um |

Cell names follow the open-PDK convention:

`<node>_<vendor>_<library>__<cell>`

The `cim` and `nvm` portions identify the macro capability. The `wb` suffix
identifies the Wishbone interface. A cell name is not tied to the project that
consumes the IP.

`sky130_bmlabs_reram__cim32x32wb` and
`sky130_bmlabs_reram__nvm32x32wb` have complete, cross-checked
GDS/LEF/Liberty/Verilog releases in this repository. The selectable-interface
cell has a behavioral model, testbenches and a matching Verilog header with
282 expanded pins (277 non-power wires plus five optional supply pins).
Its GDS/LEF come from the supplied 7 December 2026 black-box package
and include the external analog bias pin `Vbias_res`. The Liberty file remains
an uncharacterized interface shell with `dont_use : true`. Physical validation
is still pending; these views are not a qualified signoff/tapeout release. See
[RAW_INTERFACE.md](doc/RAW_INTERFACE.md) and [IP_CATALOG.md](doc/IP_CATALOG.md).
The X1 command encoding, modeled behavior and simulation limitations are
documented in `doc/NVM_BEHAVIORAL_MODEL.md`.
Analog bias pins must connect to analog pads using thick NDR routes; pin widths,
nominal values and verification requirements are in `doc/ANALOG_ROUTING.md`.

## Selectable-interface clock/reset connections

For `sky130_bmlabs_reram__cim32x32`, set `interface_sel=0` for direct/raw
operation or `1` for Wishbone. Both modes in the behavioral model use
`wb_clk_i` and `wb_rst_i`; drive these even in direct-only simulations.
The `user_clk` and `user_rst` inputs are present to match the LEF but are
ignored by the behavioral model. For simulation, connect them to the same
clock and reset as `wb_clk_i` and `wb_rst_i`, respectively.

The level-shifter control is active-high. Drive `i_Levelsh_enable` to `1` to
enable the level shifters in direct mode, or to `0` to disable them.

Use the exact, case-sensitive names `i_cmd_Valid` and
`i_compute_all_column`. The twelve analog/bias pins and five optional supply
pins retain their Verilog `inout` declarations. See
[the connection example and migration table](doc/RAW_INTERFACE.md).

## Repository layout

- `gds/`: stream layout
- `lef/`: abstract physical view
- `lib/`: timing/library view
- `verilog/vh/`: LibreLane Verilog headers (`.vh`)
- `verilog/behavioral/`: behavioral models and self-checking testbenches
- `doc/`: integration, interface and power-pin notes
- `scripts/check_views.py`: cross-view consistency validation
- `ip_manifest.json`: machine-readable IP catalog

## Power pins

The released Wishbone macros use separate 1.8 V digital connections and
separate 3.3 V analog connections. For Caravel integration, connect
`VDDC1 -> vccd1`, `VDDC2 -> vccd2`, `VDDA1 -> vdda1`, `VDDA2 -> vdda2`, and
the common `VSS` pin to `vssd1`. Do not short either numbered supply pair. See
`doc/POWER_PINS.md` for the supply rules and `doc/ANALOG_ROUTING.md` for the
separate analog-bias routing requirements.

## Using from a chip project

```sh
git submodule add https://github.com/BMsemi/sky130_bmlabs_reram.git ip/sky130_bmlabs_reram
git submodule update --init --recursive
python3 ip/sky130_bmlabs_reram/scripts/check_views.py
```

Pin the submodule to a reviewed commit or release tag. Do not copy the IP views
into the project because that allows GDS, LEF, Liberty and Verilog to drift.

## Validation

Run:

```sh
python3 scripts/check_views.py
```

The check validates released-cell identities and interfaces, and checks the
selectable cell's 63 port declarations / 282 expanded pins across the header,
behavioral model, LEF and Liberty shell. Analog, supply and ground directions
and uses are checked consistently across the views. The validator also requires
a macro-only `CLASS BLOCK` LEF with full-macro obstructions on `li1`, `met1`,
and `met3`. The `met2` obstruction starts at Y = 2 µm and extends to the top
of the macro. The LEF also includes a local `met4` obstruction. The validator
compares GDS labels and pin geometry against the supplied LEF. It does not
assume the former synthetic placement or X1 geometry. Physical discrepancies
remain errors rather than being waived.
See [the current physical-view limitations](doc/RAW_INTERFACE.md#physical-views-and-open-validation-items).

Refresh only the uncharacterized Liberty shell after a header change:

```sh
python3 scripts/generate_provisional_raw_views.py --liberty-only
```

The generator refuses to overwrite the supplied black-box GDS/LEF.
See `CHANGELOG.md` for repository changes.
