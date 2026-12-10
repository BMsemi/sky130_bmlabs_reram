# Selectable direct/raw and Wishbone interface

`sky130_bmlabs_reram__cim32x32` supports a decoded direct/raw command stream
(`interface_sel=0`) and a Wishbone packet interface (`interface_sel=1`).
Change the selection only while both interfaces are idle and their queues
are drained. Both interfaces share the modeled 32x32 array and operation core.

## External boundary

With `USE_POWER_PINS` enabled, the model and header have 63 port declarations
and 282 expanded pins, including five supply pins. Without that define they
expose 58 declarations and 277 wires. The LEF lists all 282 pins. There are
260 ordinary digital wires, five scan/test wires, twelve analog/bias pins and
five supplies.

| Previous name | Current name |
|---|---|
| `clk_i` | `wb_clk_i` |
| `rst_i` | `wb_rst_i` |
| `i_cmd_valid` | `i_cmd_Valid` |
| `i_compute_all_columns` | `i_compute_all_column` |
| Not present | `user_clk`, `user_rst` (unused in the behavioral model) |

Named-port connections are case-sensitive. The LEF, GDS, header and
behavioral model expose both bits of `i_tdc_dead_time[1:0]`.

## Clock and reset connections

`wb_clk_i` and `wb_rst_i` are common to BOTH direct/raw and Wishbone
operation in the behavioral model, including the shared operation core.
Drive them even when only the direct/raw interface is used. The reset is
active high; the model retains its existing reset behavior.

`user_clk` and `user_rst` are declared for LEF interface compatibility
and have no effect on behavioral operation or reset. For simulation they
can connect to the same clock/reset nets as the Wishbone-named inputs:

```systemverilog
// Connection excerpt; connect the remaining data, control and analog ports.
sky130_bmlabs_reram__cim32x32 u_cim (
    .user_clk             (clk),
    .user_rst             (rst),
    .wb_clk_i             (clk),
    .wb_rst_i             (rst),
    .interface_sel        (interface_sel),
    .i_Levelsh_enable     (levelsh_enable),
    .i_cmd_Valid          (cmd_valid),
    .i_compute_all_column (compute_all_columns)
    // ... remaining named connections
);
```

This describes the behavioral model. It does not establish how the physical
implementation handles independent clocks or resets.

## Level-shifter control

The macro's level-shifter control is active-high. `1` enables the level
shifters and `0` disables them. In direct mode, drive `i_Levelsh_enable`
with the desired value. In Wishbone mode, bit 27 of the third configuration
packet sets the control. The Wishbone register resets to `0` (disabled).
The behavioral model exposes the control pin and simulates digital
transactions independently of the analog level shifters.

## Analog, supply and scan pins

The header and behavioral model declare all twelve analog/bias pins as
`inout`. The pins are `Iref`, `Vcc_read`, `Vcomp`, `Bias_comp2`,
`Vcc_wl_read`, `Vcc_wl_set`, `Vbias`, `Vbias_res`, `Vcc_wl_reset`,
`Vcc_set`, `VCC_SNEAK` and `dc_bias`. Their electrical behavior is
outside the digital model. `Vbias_res` is a 2.5 V nominal analog bias that
controls the level-shifter pull-up for shutdown.

The five supply pins remain optional Verilog `inout` under
`USE_POWER_PINS`: `VDDC1`, `VDDC2`, `VDDA1`, `VDDA2` and `VSS`.
The LEF and Liberty shell retain the same directions. The twelve analog/bias
pins use `USE ANALOG`, the four supply rails use `USE POWER`, and `VSS` uses
`USE GROUND` in the LEF.

The scan/test boundary remains `ScanInCC`, `ScanInDL`, `ScanInDR`,
`ScanOutCC` and `TM`. See [POWER_PINS.md](POWER_PINS.md) and
[ANALOG_ROUTING.md](ANALOG_ROUTING.md) for physical connection requirements.

## Available views

- `verilog/behavioral/sky130_bmlabs_reram__cim32x32.sv`: functional model.
- `verilog/vh/sky130_bmlabs_reram__cim32x32.vh`: matching interface-only header.
- `lef/sky130_bmlabs_reram__cim32x32.lef`: supplied 282-pin physical abstract.
- `gds/sky130_bmlabs_reram__cim32x32.gds`: supplied black-box stream.
- `lib/sky130_bmlabs_reram__cim32x32.lib`: uncharacterized interface shell,
  with no timing arcs and `dont_use : true`.

The analog/TDC stop bus remains internal. While the internal ramp is active,
the model asserts the selected bitline stop mask after 240 ns and clears it
when ramp or reset becomes inactive. Customers do not drive a `stop_bit_i`
port. Analog comparator/stop-edge accuracy requires separate verification.

## Physical views and open validation items

The GDS/LEF come from `DECEMBER_2026_07`, supplied on 7 December 2026
as `Neuromorphic_X1_wb` and renamed to the library cell name. The GDS has
a full-macro `prBoundary` on layer/datatype 235/4 over 1910 x 2010.14 um.
The new `Vbias_res` pin has a 2 um-wide met3 access. Use the checked-in
LEF as the physical access reference.

The GDS has 282 unique pin labels. The dead-time rectangle at
X=1858.02..1858.32 um is labeled `i_tdc_dead_time<1>` and the rectangle at
X=1854.28..1854.58 um is labeled `i_tdc_dead_time<0>`. Using this package's
datatype-16 pin shapes, the met2/met3 pin labels and rectangle sets match the
LEF.
The macro-only LEF relies on the SKY130 PDK technology LEF and uses the SKY130
`li1` name for its local-interconnect obstruction. It declares `CLASS BLOCK`,
applies full-macro obstructions on `li1`, `met1` and `met3`, and applies the
required met2 obstruction from Y=2 um to the macro top at Y=2010.14 um.
These files remain outside the qualified
signoff release, and Liberty characterization is still required.

Run `python3 scripts/check_views.py` for current findings. It no longer requires
synthetic PROVISIONAL markers or identical X1-reference geometry in the supplied
physical views. It still requires exact GDS/LEF pin-label and geometry agreement
and the uncharacterized Liberty warning.

To refresh only the Liberty shell from the header:

```sh
python3 scripts/generate_provisional_raw_views.py --liberty-only
```

The full placeholder generator refuses to overwrite the supplied black-box
views. Do not regenerate or relabel a different macro to hide physical issues.

## Behavioral regression coverage

The four testbenches cover the 12-case raw suite, 17 direct-mode scenarios,
10 dual-interface checks and the direct-controller smoke sequence. Their DUT
connections use the new pin names. They drive `user_clk` with the inverted
test clock and hold `user_rst` high while operations proceed on
`wb_clk_i`/`wb_rst_i`, exercising the unused user-pin behavior.

## Before physical release

Confirm the physical clock/reset semantics, characterize matching Liberty, and
complete the required timing and chip-level DRC/LVS checks before tapeout.
