# Integration guide

## Dependency direction

The chip project depends on this repository:

```text
chip project
└── ip/sky130_bmlabs_reram  (Git submodule)
    ├── gds
    ├── lef
    ├── lib
    └── verilog
        ├── vh
        └── behavioral
```

This IP repository must never point back to a chip project.

## OpenLane / LibreLane

Reference the files beneath the submodule directly from the project's
`MACROS` configuration. Keep these project-specific items outside this
repository:

- macro instance names, locations and orientations;
- PDN connections and voltage-domain selection;
- non-default-routing rules;
- wrapper RTL and external bus bridges;
- foundry-fixed pin templates.

Use LibreLane's supported configuration fields for NDR. Do not patch files in
an installed LibreLane or Nix store.

## Cell identity

The released stream structure, LEF macro, Liberty cell and Verilog module names
are:

- `sky130_bmlabs_reram__cim32x32wb` for the X2 compute-in-memory Wishbone macro;
- `sky130_bmlabs_reram__nvm32x32wb` for the X1 non-volatile-memory Wishbone
  macro.

Both boundaries are 1910 x 2010.14 um.

`sky130_bmlabs_reram__cim32x32` provides behavioral simulation and interface
views for selectable direct/raw and Wishbone operation. Set `interface_sel` to
`0` for the direct/raw stream or `1` for Wishbone. In the behavioral model,
both modes use `wb_clk_i` and `wb_rst_i`. The unused `user_clk` and
`user_rst` inputs may share those same clock/reset nets in simulation.
Use the exact names `i_cmd_Valid` and `i_compute_all_column`.

Its supplied black-box GDS/LEF replace the earlier synthetic placeholders.
The Liberty shell is still uncharacterized, and physical validation remains
open. The views are not signoff/tapeout qualified. See
`RAW_INTERFACE.md` for its release gate and `POWER_PINS.md` before connecting
the supply pins. Its analog and scan/test boundary names match the released X2
Wishbone reference, but the behavioral model does not simulate analog
electrical behavior. Every analog bias pin requires an analog-pad connection
and a matching-or-wider NDR as described in `ANALOG_ROUTING.md`. See
`NVM_BEHAVIORAL_MODEL.md` for the X1 command format and the limits of its
functional simulation model.
