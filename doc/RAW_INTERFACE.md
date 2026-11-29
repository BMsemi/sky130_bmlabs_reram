# Selectable direct/raw and Wishbone interface

`sky130_bmlabs_reram__cim32x32` supports a decoded direct/raw command stream
(`interface_sel=0`) and a Wishbone packet interface (`interface_sel=1`).
Change the selection only while both interfaces are idle and their queues
are drained. Both interfaces share the modeled 32x32 array and operation core.

## External boundary

The model and header have 62 port declarations when `USE_POWER_PINS` is
enabled: 276 non-power wires plus five supply pins, or 281 expanded pins.
Without that define they expose 57 declarations / 276 wires.
The LEF always lists all 281 pins. There are 260 ordinary digital wires,
five scan/test wires, eleven analog/bias pins and five supplies.

| Previous name | Current name |
|---|---|
| `clk_i` | `wb_clk_i` |
| `rst_i` | `wb_rst_i` |
| `i_cmd_valid` | `i_cmd_Valid` |
| `i_compute_all_columns` | `i_compute_all_column` |
| Not present | `user_clk`, `user_rst` (unused in the behavioral model) |

Named-port connections are case-sensitive. Bus widths and bit indices have
not changed. In particular, `i_tdc_dead_time[1:0]` is complete in both the
LEF and behavioral model; the separate GDS label discrepancy is listed below.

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
    .i_cmd_Valid          (cmd_valid),
    .i_compute_all_column (compute_all_columns)
    // ... remaining named connections
);
```

This describes the behavioral model. It does not establish how the physical
implementation handles independent clocks or resets.

## Analog, supply and scan pins

The eleven analog/bias pins remain Verilog `inout`:
`Iref`, `Vcc_read`, `Vcomp`, `Bias_comp2`, `Vcc_wl_read`,
`Vcc_wl_set`, `Vbias`, `Vcc_wl_reset`, `Vcc_set`, `VCC_SNEAK`
and `dc_bias`. Their electrical behavior is not simulated.

The five supply pins remain optional Verilog `inout` under
`USE_POWER_PINS`: `VDDC1`, `VDDC2`, `VDDA1`, `VDDA2` and `VSS`.
The Liberty shell retains the same directions. The supplied LEF instead
declares these sixteen pins as INPUT; this documented difference is preserved.
Its four supply rails use USE SIGNAL and VSS uses USE ANALOG. Review those
physical classifications with the macro owner before power-flow integration;
the behavioral pin update does not change them.

The scan/test boundary remains `ScanInCC`, `ScanInDL`, `ScanInDR`,
`ScanOutCC` and `TM`. See [POWER_PINS.md](POWER_PINS.md) and
[ANALOG_ROUTING.md](ANALOG_ROUTING.md) for physical connection requirements.

## Available views

- `verilog/behavioral/sky130_bmlabs_reram__cim32x32.sv`: functional model.
- `verilog/vh/sky130_bmlabs_reram__cim32x32.vh`: matching interface-only header.
- `lef/sky130_bmlabs_reram__cim32x32.lef`: supplied 281-pin physical abstract.
- `gds/sky130_bmlabs_reram__cim32x32.gds`: supplied black-box stream.
- `lib/sky130_bmlabs_reram__cim32x32.lib`: uncharacterized interface shell,
  with no timing arcs and `dont_use : true`.

The analog/TDC stop bus remains internal. While the internal ramp is active,
the model asserts the selected bitline stop mask after 240 ns and clears it
when ramp or reset becomes inactive. Customers do not drive a `stop_bit_i`
port. Analog comparator/stop-edge accuracy requires separate verification.

## Physical views and open validation items

The GDS/LEF were supplied in `BBGDS_LEF_29_11_26_Leo` on 29 November 2026,
originally under `Neuromorphic_X1_wb`, and renamed to the current cell name.
They replace the generated placeholders and retain a 1910 x 2010.14 um LEF
boundary. Do not infer their placement or shape counts from the older X1-based
generator. Use the supplied LEF as the physical access reference.

The supplied GDS has 280 unique pin labels: `i_tdc_dead_time[1]` is in the
LEF and model but absent from the GDS labels. Both dead-time rectangles exist,
but both carry the label `i_tdc_dead_time<0>` in the GDS. The rectangle at
X=1858.02..1858.32 um corresponds to LEF bit 1 and needs its label reviewed.
Using this package's datatype-16 pin shapes, the met2/met3 rectangle sets
match the LEF; the remaining mismatch is the dead-time label assignment.
The LEF uses `li` for its local-interconnect obstruction; consumers must
review technology-layer mapping. These files remain outside the qualified
signoff release, and Liberty characterization is still required.

Run `python3 scripts/check_views.py` for current findings. It deliberately
returns failure for unresolved GDS/LEF discrepancies. It no longer requires
synthetic PROVISIONAL markers or identical X1-reference geometry in the supplied
physical views. It still requires the uncharacterized Liberty warning.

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

Resolve the GDS dead-time label assignment, confirm physical clock/reset semantics and
supply classifications, characterize matching Liberty, and complete the
required timing and chip-level DRC/LVS checks. Behavioral regression success
does not qualify the physical macro for tapeout.
