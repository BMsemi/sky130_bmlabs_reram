#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CIM_NAME = "sky130_bmlabs_reram__cim32x32wb"
NVM_NAME = "sky130_bmlabs_reram__nvm32x32wb"
RAW_NAME = "sky130_bmlabs_reram__cim32x32"
RELEASED_NAMES = {CIM_NAME, NVM_NAME}
LEGACY_NAME_PATTERNS = {
    "Neuromorphic_X1_wb": r"Neuromorphic_X1_wb",
    "Neuromorphic_X1_beh": r"Neuromorphic_X1_beh",
    "sky130_bmlabs_reram__nvm32x32": (
        r"sky130_bmlabs_reram__nvm32x32(?!wb)"
    ),
}
WIDTH = 1910.0
HEIGHT = 2010.14
PIN_COUNT = 128
RAW_PORT_COUNT = 62
RAW_WIRE_COUNT = 281
RAW_FUNCTIONAL_PORT_COUNT = 57
RAW_FUNCTIONAL_WIRE_COUNT = 276
RAW_BEHAVIORAL_PORT_COUNT = 62
RAW_SCAN_PORT_COUNT = 5
RAW_ANALOG_PORT_COUNT = 11
RAW_ORDINARY_DIGITAL_WIRE_COUNT = 260
RAW_WISHBONE_WIRE_COUNT = 104
RAW_POWER_PINS = {"VDDC1", "VDDC2", "VDDA1", "VDDA2", "VSS"}
RAW_SCAN_PINS = {"ScanInCC", "ScanInDL", "ScanInDR", "TM", "ScanOutCC"}
REFERENCE_ANALOG_PINS = {
    "Iref",
    "Vcc_read",
    "Vcomp",
    "Bias_comp2",
    "Vcc_wl_read",
    "Vcc_wl_set",
    "Vbias",
    "Vcc_wl_reset",
    "Vcc_set",
    "dc_bias",
}
RAW_ANALOG_PINS = REFERENCE_ANALOG_PINS | {"VCC_SNEAK"}
RAW_STATUS = "provisional-integration-only-awaiting-signoff-views"
MET2_GDS_LAYER = 69
MET3_GDS_LAYER = 70
PIN_GDS_DATATYPE = 20
# The supplied 29 November black-box package uses datatype 16 pin shapes.
RAW_PIN_GDS_DATATYPE = 16
LABEL_GDS_TEXTTYPE = 5
MET2_TRACK_ORIGIN = 0.23
MET2_TRACK_PITCH = 0.46
MET3_TRACK_ORIGIN = 0.34
MET3_TRACK_PITCH = 0.68
EXPECTED_OBSTRUCTION_LAYERS = ["li1", "met1", "met2", "met3", "met4"]

EXPECTED_POWER_CONNECTIONS = {
    "VDDC1": "vccd1",
    "VDDC2": "vccd2",
    "VDDA1": "vdda1",
    "VDDA2": "vdda2",
    "VSS": "vssd1",
}
EXPECTED_POWER_VOLTAGE = {
    "VDDC1": 1.8,
    "VDDC2": 1.8,
    "VDDA1": 3.3,
    "VDDA2": 3.3,
    "VSS": 0,
}
EXPECTED_RAW_ROUTING_CONSTRAINTS = {
    "analog_pad_connection_required": True,
    "geometry_source_view": "lef",
    "geometry_source_package": "BBGDS_LEF_29_11_26_Leo",
    "macro_class": "BLOCK",
    "macro_only_lef": True,
    "analog_route_width_rule": "at-least-selected-pin-access-width",
    "analog_direction": "inout",
    "analog_use": "ANALOG",
    "power_direction": "inout",
    "power_use": "POWER",
    "ground_use": "GROUND",
    "met2_obstruction_rect_um": [0.0, 2.0, WIDTH, HEIGHT],
    "ordinary_digital_wire_count": 260,
    "scan_wire_count": 5,
    "obstruction_layers": [
        "li1",
        "met1",
        "met2",
        "met3",
        "met4"
    ]
}


def expected_views(name):
    return {
        "gds": f"gds/{name}.gds",
        "lef": f"lef/{name}.lef",
        "liberty": f"lib/{name}.lib",
        "verilog_header": f"verilog/vh/{name}.vh",
        "verilog_behavioral": f"verilog/behavioral/{name}.sv",
        "testbench": f"verilog/behavioral/{name}_tb.sv",
    }


def expand_bus(name, bus):
    if not bus:
        return {name}
    numbers = [int(value) for value in re.findall(r"\d+", bus)]
    if len(numbers) != 2:
        return {name}
    low, high = sorted(numbers)
    return {f"{name}[{index}]" for index in range(low, high + 1)}


def verilog_port_declarations(path, module_name):
    text = path.read_text(errors="replace")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//.*", "", text)
    match = re.search(
        rf"\bmodule\s+{re.escape(module_name)}\s*"
        rf"(?:#\s*\(.*?\)\s*)?\((.*?)\)\s*;",
        text,
        re.S,
    )
    if not match:
        return None

    declaration = re.compile(
        r"\b(?:input|output|inout)\b"
        r"(?:\s+(?:wire|reg|logic|signed))*"
        r"\s*(\[[^]]+\])?\s*([A-Za-z_]\w*)"
    )
    return list(declaration.finditer(match.group(1)))


def verilog_ports(path, module_name):
    declarations = verilog_port_declarations(path, module_name)
    if declarations is None:
        return None

    ports = set()
    for port in declarations:
        bus, name = port.groups()
        ports.update(expand_bus(name, bus))
    return ports


def verilog_port_directions(path, module_name):
    text = path.read_text(errors="replace")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//.*", "", text)
    match = re.search(
        rf"\bmodule\s+{re.escape(module_name)}\s*"
        rf"(?:#\s*\(.*?\)\s*)?\((.*?)\)\s*;",
        text,
        re.S,
    )
    if not match:
        return None
    declaration = re.compile(
        r"\b(input|output|inout)\b"
        r"(?:\s+(?:wire|reg|logic|signed))*"
        r"\s*(\[[^]]+\])?\s*([A-Za-z_]\w*)"
    )
    directions = {}
    for direction, bus, name in declaration.findall(match.group(1)):
        for expanded_name in expand_bus(name, bus):
            directions[expanded_name] = direction
    return directions


def lef_pins(text):
    return set(re.findall(r"^\s*PIN\s+(\S+)", text, re.M))


def liberty_pins(text):
    return set(re.findall(r"^\s*pin\s*\(\s*([^\s)]+)", text, re.M))


def liberty_pin_directions(text):
    directions = {}
    for match in re.finditer(
        r"^\s*pin\s*\(\s*([^\s)]+)\s*\)\s*\{(.*?)^\s*\}",
        text,
        re.M | re.S,
    ):
        direction = re.search(r"\bdirection\s*:\s*(input|output|inout)\s*;", match.group(2))
        if direction:
            directions[match.group(1)] = direction.group(1)
    return directions


def lef_pin_details(text):
    details = {}
    current = None
    current_layer = None
    for line in text.splitlines():
        pin = re.match(r"^\s*PIN\s+(\S+)\s*$", line)
        if pin:
            current = pin.group(1)
            details[current] = {"direction": None, "use": None, "shapes": []}
            current_layer = None
            continue
        if current is None:
            continue
        direction = re.match(r"^\s*DIRECTION\s+(\S+)\s*;", line)
        if direction:
            details[current]["direction"] = direction.group(1).lower()
            continue
        use = re.match(r"^\s*USE\s+(\S+)\s*;", line)
        if use:
            details[current]["use"] = use.group(1).upper()
            continue
        layer = re.match(r"^\s*LAYER\s+(\S+)\s*;", line)
        if layer:
            current_layer = layer.group(1)
            continue
        rect = re.match(
            r"^\s*RECT\s+([0-9.+-]+)\s+([0-9.+-]+)\s+"
            r"([0-9.+-]+)\s+([0-9.+-]+)\s*;",
            line,
        )
        if rect and current_layer:
            details[current]["shapes"].append(
                (current_layer, tuple(float(value) for value in rect.groups()))
            )
            continue
        if re.match(rf"^\s*END\s+{re.escape(current)}\s*$", line):
            current = None
            current_layer = None
    return details


def lef_obstructions(text):
    match = re.search(r"^\s*OBS\s*$\n(.*?)^\s*END\s*$", text, re.M | re.S)
    if not match:
        return []
    obstructions = []
    current_layer = None
    for line in match.group(1).splitlines():
        layer = re.match(r"^\s*LAYER\s+(\S+)\s*;", line)
        if layer:
            current_layer = layer.group(1)
            continue
        rect = re.match(
            r"^\s*RECT\s+([0-9.+-]+)\s+([0-9.+-]+)\s+"
            r"([0-9.+-]+)\s+([0-9.+-]+)\s*;",
            line,
        )
        if rect and current_layer:
            obstructions.append(
                (current_layer, tuple(float(value) for value in rect.groups()))
            )
    return obstructions


def is_on_track(position, origin, pitch, tolerance=1e-6):
    track = round((position - origin) / pitch)
    return abs(position - (origin + track * pitch)) <= tolerance


def validate_perimeter_shapes(errors, view_name, layer, rectangles, scale=1.0):
    width = WIDTH * scale
    height = HEIGHT * scale
    tolerance = 1e-6 if scale == 1.0 else 0
    if layer == "met2":
        origin = MET2_TRACK_ORIGIN * scale
        pitch = MET2_TRACK_PITCH * scale
        for rect in rectangles:
            x1, y1, x2, y2 = rect
            if not (abs(y1) <= tolerance or abs(y2 - height) <= tolerance):
                errors.append(f"{view_name} met2 pin does not touch north/south boundary: {rect}")
            if not is_on_track((x1 + x2) / 2, origin, pitch, tolerance):
                errors.append(f"{view_name} met2 pin center is off the X routing grid: {rect}")
    elif layer == "met3":
        origin = MET3_TRACK_ORIGIN * scale
        pitch = MET3_TRACK_PITCH * scale
        for rect in rectangles:
            x1, y1, x2, y2 = rect
            if not (abs(x1) <= tolerance or abs(x2 - width) <= tolerance):
                errors.append(f"{view_name} met3 pin does not touch west/east boundary: {rect}")
            if not is_on_track((y1 + y2) / 2, origin, pitch, tolerance):
                errors.append(f"{view_name} met3 pin center is off the Y routing grid: {rect}")


def validate_no_cross_net_pin_overlaps(errors, view_name, pin_details):
    shapes = [
        (pin, layer, rect)
        for pin, detail in pin_details.items()
        for layer, rect in detail["shapes"]
    ]
    for index, (pin, layer, rect) in enumerate(shapes):
        x1, y1, x2, y2 = rect
        for other_pin, other_layer, other_rect in shapes[index + 1 :]:
            if pin == other_pin or layer != other_layer:
                continue
            ox1, oy1, ox2, oy2 = other_rect
            if (
                min(x2, ox2) - max(x1, ox1) > 1e-9
                and min(y2, oy2) - max(y1, oy1) > 1e-9
            ):
                errors.append(
                    f"{view_name} pin shapes overlap on {layer}: "
                    f"{pin} {rect} and {other_pin} {other_rect}"
                )


def read_gds(path):
    data = path.read_bytes()
    offset = 0
    structures = []
    labels = set()
    while offset < len(data):
        if offset + 4 > len(data):
            raise ValueError(f"truncated GDS record at byte {offset}")
        length = int.from_bytes(data[offset : offset + 2], "big")
        if length < 4 or offset + length > len(data):
            raise ValueError(f"invalid GDS record at byte {offset}")
        record_type = data[offset + 2]
        payload = data[offset + 4 : offset + length].rstrip(b"\0")
        if record_type in {6, 25}:
            value = payload.decode("ascii", errors="replace")
            if record_type == 6:
                structures.append(value)
            else:
                value = re.sub(r"<([0-9]+)>$", r"[\1]", value)
                labels.add(value)
        offset += length
    return structures, labels


def gds_rectangles(path, wanted_layer, wanted_datatype):
    data = path.read_bytes()
    offset = 0
    active = False
    layer = None
    datatype = None
    coordinates = []
    rectangles = set()
    while offset < len(data):
        length = int.from_bytes(data[offset : offset + 2], "big")
        record_type = data[offset + 2]
        payload = data[offset + 4 : offset + length]
        if record_type == 8:
            active = True
            layer = None
            datatype = None
            coordinates = []
        elif active and record_type == 13:
            layer = int.from_bytes(payload, "big", signed=True)
        elif active and record_type == 14:
            datatype = int.from_bytes(payload, "big", signed=True)
        elif active and record_type == 16:
            values = [
                int.from_bytes(payload[index : index + 4], "big", signed=True)
                for index in range(0, len(payload), 4)
            ]
            coordinates = list(zip(values[0::2], values[1::2]))
        elif active and record_type == 17:
            if layer == wanted_layer and datatype == wanted_datatype and coordinates:
                xs = [point[0] for point in coordinates]
                ys = [point[1] for point in coordinates]
                rectangles.add((min(xs), min(ys), max(xs), max(ys)))
            active = False
        offset += length
    return rectangles


def gds_labeled_rectangles(
    path, wanted_layer, wanted_datatype, wanted_texttype
):
    data = path.read_bytes()
    offset = 0
    active = None
    rectangles = []
    labels = []
    while offset < len(data):
        length = int.from_bytes(data[offset : offset + 2], "big")
        record_type = data[offset + 2]
        payload = data[offset + 4 : offset + length]
        if record_type in {8, 12}:
            active = {
                "type": record_type,
                "layer": None,
                "datatype": None,
                "coordinates": [],
                "text": None,
            }
        elif active is not None and record_type == 13:
            active["layer"] = int.from_bytes(payload, "big", signed=True)
        elif active is not None and record_type in {14, 22}:
            active["datatype"] = int.from_bytes(payload, "big", signed=True)
        elif active is not None and record_type == 16:
            values = [
                int.from_bytes(payload[index : index + 4], "big", signed=True)
                for index in range(0, len(payload), 4)
            ]
            active["coordinates"] = list(zip(values[0::2], values[1::2]))
        elif active is not None and record_type == 25:
            text = payload.rstrip(b"\0").decode("ascii", errors="replace")
            active["text"] = re.sub(r"<([0-9]+)>$", r"[\1]", text)
        elif active is not None and record_type == 17:
            if (
                active["type"] == 8
                and active["layer"] == wanted_layer
                and active["datatype"] == wanted_datatype
            ):
                xs = [point[0] for point in active["coordinates"]]
                ys = [point[1] for point in active["coordinates"]]
                rectangles.append((min(xs), min(ys), max(xs), max(ys)))
            elif (
                active["type"] == 12
                and active["layer"] == wanted_layer
                and active["datatype"] == wanted_texttype
            ):
                labels.append((active["text"], active["coordinates"][0]))
            active = None
        offset += length

    result = {}
    for name, (x, y) in labels:
        containing = [
            rect
            for rect in rectangles
            if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]
        ]
        if len(containing) != 1:
            raise ValueError(
                f"GDS label {name} at {(x, y)} maps to {len(containing)} shapes"
            )
        result.setdefault(name, []).append(containing[0])
    return result


def report_pin_difference(
    errors, name, view_name, reference, actual, allow_extra=False
):
    missing = sorted(reference - actual)
    extra = [] if allow_extra else sorted(actual - reference)
    if missing or extra:
        details = []
        if missing:
            details.append(f"missing {missing}")
        if extra:
            details.append(f"extra {extra}")
        errors.append(f"{name} {view_name} pin mismatch: " + "; ".join(details))


errors = []
for header_name in RELEASED_NAMES | {RAW_NAME}:
    legacy_header = ROOT / "verilog" / f"{header_name}.v"
    if legacy_header.exists():
        errors.append(
            f"legacy .v interface file must be moved to verilog/vh/: "
            f"{legacy_header.relative_to(ROOT)}"
        )
manifest_path = ROOT / "ip_manifest.json"
if not manifest_path.is_file():
    errors.append("missing required file: ip_manifest.json")
    manifest = {}
else:
    try:
        manifest = json.loads(manifest_path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        errors.append(f"invalid ip_manifest.json: {error}")
        manifest = {}

cells = manifest.get("cells", {})
if set(cells) != RELEASED_NAMES:
    errors.append(
        "released manifest cells must be exactly "
        f"{', '.join(sorted(RELEASED_NAMES))}"
    )

planned = {cell.get("name") for cell in manifest.get("planned_cells", [])}
if planned != {RAW_NAME}:
    errors.append(f"planned manifest cells must contain only {RAW_NAME}")

raw_entries = [
    cell for cell in manifest.get("planned_cells", []) if cell.get("name") == RAW_NAME
]
if len(raw_entries) == 1:
    raw_entry = raw_entries[0]
    expected_raw_views = {
        "verilog_header": f"verilog/vh/{RAW_NAME}.vh",
        "verilog_behavioral": f"verilog/behavioral/{RAW_NAME}.sv",
        "testbench": f"verilog/behavioral/{RAW_NAME}_tb.sv",
    }
    if raw_entry.get("status") != RAW_STATUS:
        errors.append(f"{RAW_NAME} status must be {RAW_STATUS}")
    if raw_entry.get("interface_ports") != RAW_PORT_COUNT:
        errors.append(f"{RAW_NAME} manifest interface port count must be {RAW_PORT_COUNT}")
    if raw_entry.get("interface_wires") != RAW_WIRE_COUNT:
        errors.append(f"{RAW_NAME} manifest interface wire count must be {RAW_WIRE_COUNT}")
    if raw_entry.get("functional_ports") != RAW_FUNCTIONAL_PORT_COUNT:
        errors.append(
            f"{RAW_NAME} manifest functional port count must be "
            f"{RAW_FUNCTIONAL_PORT_COUNT}"
        )
    if raw_entry.get("functional_wires") != RAW_FUNCTIONAL_WIRE_COUNT:
        errors.append(
            f"{RAW_NAME} manifest functional wire count must be "
            f"{RAW_FUNCTIONAL_WIRE_COUNT}"
        )
    if raw_entry.get("reference_scan_ports") != RAW_SCAN_PORT_COUNT:
        errors.append(f"{RAW_NAME} manifest must record five reference scan ports")
    if raw_entry.get("reference_analog_ports") != RAW_ANALOG_PORT_COUNT:
        errors.append(
            f"{RAW_NAME} manifest must record {RAW_ANALOG_PORT_COUNT} analog ports"
        )
    if raw_entry.get("optional_power_ports") != len(RAW_POWER_PINS):
        errors.append(f"{RAW_NAME} manifest must record five optional power ports")
    if raw_entry.get("physical_routing_constraints") != EXPECTED_RAW_ROUTING_CONSTRAINTS:
        errors.append(f"{RAW_NAME} physical routing constraints are incorrect")
    if raw_entry.get("power_connections") != EXPECTED_POWER_CONNECTIONS:
        errors.append(f"{RAW_NAME} power connections do not match the reference")
    if raw_entry.get("power_voltage_v") != EXPECTED_POWER_VOLTAGE:
        errors.append(f"{RAW_NAME} power voltages do not match the reference")
    if raw_entry.get("simulation_views") != expected_raw_views:
        errors.append(f"{RAW_NAME} simulation view paths do not follow the release layout")

    expected_raw_physical = {
        "gds": f"gds/{RAW_NAME}.gds",
        "lef": f"lef/{RAW_NAME}.lef",
        "liberty": f"lib/{RAW_NAME}.lib",
    }
    if raw_entry.get("provisional_physical_views") != expected_raw_physical:
        errors.append(f"{RAW_NAME} provisional physical view paths are incorrect")

    raw_paths = {key: ROOT / relative for key, relative in expected_raw_views.items()}
    raw_missing = [path for path in raw_paths.values() if not path.is_file()]
    for path in raw_missing:
        errors.append(f"missing required file: {path.relative_to(ROOT)}")

    if not raw_missing:
        raw_header_text = raw_paths["verilog_header"].read_text(errors="replace")
        raw_header_ports = verilog_ports(raw_paths["verilog_header"], RAW_NAME)
        raw_behavioral_ports = verilog_ports(raw_paths["verilog_behavioral"], RAW_NAME)
        raw_header_directions = verilog_port_directions(
            raw_paths["verilog_header"], RAW_NAME
        )
        raw_behavioral_directions = verilog_port_directions(
            raw_paths["verilog_behavioral"], RAW_NAME
        )
        raw_header_declarations = verilog_port_declarations(
            raw_paths["verilog_header"], RAW_NAME
        )
        raw_behavioral_declarations = verilog_port_declarations(
            raw_paths["verilog_behavioral"], RAW_NAME
        )

        if raw_header_ports is None:
            errors.append(f"{RAW_NAME} Verilog header module name mismatch")
        if raw_behavioral_ports is None:
            errors.append(f"{RAW_NAME} behavioral module name mismatch")
        if raw_header_ports is not None and raw_behavioral_ports is not None:
            report_pin_difference(
                errors,
                RAW_NAME,
                "behavioral Verilog",
                raw_header_ports,
                raw_behavioral_ports,
            )
            if len(raw_header_ports) != RAW_WIRE_COUNT:
                errors.append(
                    f"{RAW_NAME} expected {RAW_WIRE_COUNT} signal wires, "
                    f"found {len(raw_header_ports)}"
                )
            if not RAW_SCAN_PINS.issubset(raw_header_ports):
                errors.append(f"{RAW_NAME} is missing reference scan/test pins")
            if not RAW_ANALOG_PINS.issubset(raw_header_ports):
                errors.append(f"{RAW_NAME} is missing reference analog pins")
            raw_wishbone_pins = {
                pin for pin in raw_header_ports if pin.startswith("wbs_")
            }
            raw_stop_pins = {
                pin for pin in raw_header_ports if pin.startswith("stop_bit_i[")
            }
            if len(raw_wishbone_pins) != RAW_WISHBONE_WIRE_COUNT:
                errors.append(
                    f"{RAW_NAME} expected {RAW_WISHBONE_WIRE_COUNT} Wishbone wires, "
                    f"found {len(raw_wishbone_pins)}"
                )
            if raw_stop_pins:
                errors.append(
                    f"{RAW_NAME} must not expose customer-visible stop_bit_i wires"
                )
            for control_pin in (
                "interface_sel", "i_Levelsh_enable", "wb_clk_i", "wb_rst_i",
                "user_clk", "user_rst", "i_cmd_Valid", "i_compute_all_column",
            ):
                if control_pin not in raw_header_ports:
                    errors.append(f"{RAW_NAME} is missing {control_pin}")
            legacy_raw_scan = {"i_scan_si1", "i_scan_se1", "i_TM", "o_TM"}
            if legacy_raw_scan & raw_header_ports:
                errors.append(f"{RAW_NAME} still exposes legacy raw scan names")
        if raw_header_directions is not None and raw_behavioral_directions is not None:
            mismatched_directions = sorted(
                pin
                for pin, direction in raw_header_directions.items()
                if raw_behavioral_directions.get(pin) != direction
            )
            if mismatched_directions:
                errors.append(
                    f"{RAW_NAME} header and behavioral directions differ for "
                    f"{mismatched_directions}"
                )
        for pin in sorted(RAW_ANALOG_PINS | RAW_POWER_PINS):
            if raw_header_directions and raw_header_directions.get(pin) != "inout":
                errors.append(f"{RAW_NAME} header analog pin {pin} must be inout")
            if raw_behavioral_directions and raw_behavioral_directions.get(pin) != "inout":
                errors.append(f"{RAW_NAME} behavioral analog pin {pin} must be inout")
        if re.search(rf"\bmodule\s+{re.escape(RAW_NAME)}\s*#", raw_header_text):
            errors.append(f"{RAW_NAME} Verilog header must not declare parameters")
        obsolete_missing_view_comment = (
            "This file does not imply that matching "
            + "GDS, LEF or Liberty views exist"
        )
        if obsolete_missing_view_comment in raw_header_text:
            errors.append(f"{RAW_NAME} Verilog header contains the obsolete missing-view comment")
        power_index = raw_header_text.find("`ifdef USE_POWER_PINS")
        clock_index = raw_header_text.find("wb_clk_i")
        if power_index < 0 or clock_index < 0 or power_index > clock_index:
            errors.append(f"{RAW_NAME} power-pin section must be first in the header port list")
        scan_order = [
            raw_header_text.find(pin)
            for pin in ("ScanInCC", "ScanInDL", "ScanInDR", "ScanOutCC", "TM")
        ]
        if any(index < 0 for index in scan_order) or scan_order != sorted(scan_order):
            errors.append(f"{RAW_NAME} scan/test pin order is not synchronized")
        for view_name, declarations, expected_count in (
            ("Verilog header", raw_header_declarations, RAW_PORT_COUNT),
            (
                "behavioral model",
                raw_behavioral_declarations,
                RAW_BEHAVIORAL_PORT_COUNT,
            ),
        ):
            if declarations is not None and len(declarations) != expected_count:
                errors.append(
                    f"{RAW_NAME} {view_name} expected {expected_count} declared "
                    f"ports, found {len(declarations)}"
                )

        raw_testbench = raw_paths["testbench"].read_text(errors="replace")
        if not re.search(rf"\bmodule\s+{re.escape(RAW_NAME)}_tb\b", raw_testbench):
            errors.append(f"{RAW_NAME} testbench module name mismatch")

        for path in raw_paths.values():
            text = path.read_text(errors="replace")
            forbidden_pattern = (
                r"\b"
                + "FP"
                + r"GA\b|Neuromorphic_"
                + "X2|compact"
                + "-interface"
            )
            if re.search(forbidden_pattern, text, re.I):
                errors.append(
                    f"project-specific or legacy naming remains in "
                    f"{path.relative_to(ROOT)}"
                )

        provisional_paths = {
            key: ROOT / relative for key, relative in expected_raw_physical.items()
        }
        provisional_missing = [
            path for path in provisional_paths.values() if not path.is_file()
        ]
        for path in provisional_missing:
            errors.append(f"missing required provisional file: {path.relative_to(ROOT)}")

        if not provisional_missing and raw_header_ports is not None:
            raw_lef_text = provisional_paths["lef"].read_text(errors="replace")
            raw_liberty_text = provisional_paths["liberty"].read_text(errors="replace")
            raw_lef_details = lef_pin_details(raw_lef_text)
            raw_liberty_directions = liberty_pin_directions(raw_liberty_text)
            validate_no_cross_net_pin_overlaps(
                errors, f"{RAW_NAME} supplied LEF", raw_lef_details
            )
            if "PROVISIONAL" not in raw_liberty_text:
                errors.append(f"{RAW_NAME} Liberty lacks its provisional warning")
            if not re.search(r"\bdont_use\s*:\s*true\s*;", raw_liberty_text):
                errors.append(f"{RAW_NAME} provisional Liberty must set dont_use")
            if not re.search(rf"^MACRO\s+{re.escape(RAW_NAME)}\s*$", raw_lef_text, re.M):
                errors.append(f"{RAW_NAME} supplied LEF macro name mismatch")
            if not re.search(
                rf"^\s*FOREIGN\s+{re.escape(RAW_NAME)}\b", raw_lef_text, re.M
            ):
                errors.append(f"{RAW_NAME} supplied LEF FOREIGN name mismatch")
            if not re.search(
                rf"^MACRO\s+{re.escape(RAW_NAME)}\s*$\n\s*CLASS\s+BLOCK\s*;",
                raw_lef_text,
                re.M,
            ):
                errors.append(f"{RAW_NAME} supplied LEF must declare CLASS BLOCK")
            raw_macro_position = raw_lef_text.find(f"MACRO {RAW_NAME}")
            raw_lef_prefix = raw_lef_text[:raw_macro_position]
            if re.search(
                r"^(?:LAYER|VIA|VIARULE|UNITS|MANUFACTURINGGRID|PROPERTYDEFINITIONS)\b",
                raw_lef_prefix,
                re.M,
            ):
                errors.append(
                    f"{RAW_NAME} macro LEF must not embed SKY130 technology definitions"
                )
            raw_size = re.search(
                r"^\s*SIZE\s+([0-9.]+)\s+BY\s+([0-9.]+)\s*;",
                raw_lef_text,
                re.M,
            )
            if not raw_size or (
                abs(float(raw_size.group(1)) - WIDTH) > 1e-6
                or abs(float(raw_size.group(2)) - HEIGHT) > 1e-6
            ):
                errors.append(f"{RAW_NAME} supplied LEF boundary is incorrect")
            if not re.search(
                rf"^library\s*\(\s*{re.escape(RAW_NAME)}\s*\)",
                raw_liberty_text,
                re.M,
            ):
                errors.append(f"{RAW_NAME} provisional Liberty library name mismatch")
            if not re.search(
                rf"^\s*cell\s*\(\s*{re.escape(RAW_NAME)}\s*\)",
                raw_liberty_text,
                re.M,
            ):
                errors.append(f"{RAW_NAME} provisional Liberty cell name mismatch")

            if raw_header_directions is not None:
                for pin, direction in raw_header_directions.items():
                    if raw_lef_details.get(pin, {}).get("direction") != direction:
                        errors.append(
                            f"{RAW_NAME} supplied LEF direction mismatch for {pin}"
                        )
                    if raw_liberty_directions.get(pin) != direction:
                        errors.append(
                            f"{RAW_NAME} provisional Liberty direction mismatch for {pin}"
                        )

            # Supplied geometry replaces the generated X1-derived layout.
            # Validate its own shapes and cross-view agreement, not synthetic tracks.
            obstructions = lef_obstructions(raw_lef_text)
            if [layer for layer, _ in obstructions] != EXPECTED_OBSTRUCTION_LAYERS:
                errors.append(f"{RAW_NAME} supplied LEF obstruction layers are incomplete")
            obstruction_map = dict(obstructions)
            if obstruction_map.get("met2") != (0.0, 2.0, WIDTH, HEIGHT):
                errors.append(
                    f"{RAW_NAME} supplied LEF met2 obstruction must start at Y=2 um"
                )
            for pin, detail in raw_lef_details.items():
                expected_use = (
                    "GROUND" if pin == "VSS"
                    else "POWER" if pin in RAW_POWER_PINS
                    else "ANALOG" if pin in RAW_ANALOG_PINS
                    else "SIGNAL"
                )
                if detail["use"] != expected_use:
                    errors.append(
                        f"{RAW_NAME} supplied LEF USE mismatch for {pin}: "
                        f"expected {expected_use}, found {detail['use']}"
                    )
                if not detail["shapes"]:
                    errors.append(f"{RAW_NAME} supplied LEF pin {pin} has no shapes")
                for layer, (x1, y1, x2, y2) in detail["shapes"]:
                    if layer not in {"met2", "met3"}:
                        errors.append(f"{RAW_NAME} pin {pin} uses unexpected layer {layer}")
                    if not (0 <= x1 < x2 <= WIDTH and 0 <= y1 < y2 <= HEIGHT):
                        errors.append(f"{RAW_NAME} pin {pin} has invalid/out-of-bound geometry")
            if len(raw_lef_details) != RAW_WIRE_COUNT:
                errors.append(f"{RAW_NAME} supplied LEF pin count is incorrect")

            try:
                raw_structures, raw_gds_pins = read_gds(provisional_paths["gds"])
            except ValueError as error:
                errors.append(f"{RAW_NAME} supplied GDS parse failed: {error}")
                raw_structures, raw_gds_pins = [], set()
            else:
                if raw_structures != [RAW_NAME]:
                    errors.append(f"{RAW_NAME} GDS structure names are {raw_structures}")
                for layer_name, layer_number in (
                    ("met2", MET2_GDS_LAYER), ("met3", MET3_GDS_LAYER)
                ):
                    expected_rects = {
                        tuple(round(value * 1000) for value in rect)
                        for detail in raw_lef_details.values()
                        for layer, rect in detail["shapes"] if layer == layer_name
                    }
                    actual_rects = gds_rectangles(
                        provisional_paths["gds"], layer_number, RAW_PIN_GDS_DATATYPE
                    )
                    if expected_rects != actual_rects:
                        errors.append(
                            f"{RAW_NAME} {layer_name} pin geometry differs between LEF/GDS: "
                            f"{len(expected_rects - actual_rects)} LEF-only rectangles; "
                            f"{len(actual_rects - expected_rects)} GDS-only rectangles"
                        )
                    try:
                        labeled = gds_labeled_rectangles(
                            provisional_paths["gds"], layer_number,
                            RAW_PIN_GDS_DATATYPE, LABEL_GDS_TEXTTYPE
                        )
                    except ValueError as error:
                        errors.append(f"{RAW_NAME} GDS {layer_name} label mapping: {error}")
                    else:
                        mismatched_pins = []
                        for pin, rectangles in labeled.items():
                            expected = {
                                tuple(round(value * 1000) for value in rect)
                                for layer, rect in raw_lef_details.get(pin, {}).get("shapes", [])
                                if layer == layer_name
                            }
                            if set(rectangles) != expected:
                                mismatched_pins.append(pin)
                        if mismatched_pins:
                            errors.append(
                                f"{RAW_NAME} GDS/LEF {layer_name} labeled pin geometry "
                                f"differs for {sorted(mismatched_pins)}"
                            )
            for view_name, pins in {
                "supplied LEF": lef_pins(raw_lef_text),
                "uncharacterized Liberty": liberty_pins(raw_liberty_text),
                "supplied GDS": raw_gds_pins,
            }.items():
                report_pin_difference(
                    errors, RAW_NAME, view_name, raw_header_ports, pins
                )

for name in sorted(RELEASED_NAMES):
    cell = cells.get(name)
    if not cell:
        continue

    if cell.get("power_connections") != EXPECTED_POWER_CONNECTIONS:
        errors.append(f"{name} power connections do not match the required domains")
    if cell.get("power_voltage_v") != EXPECTED_POWER_VOLTAGE:
        errors.append(f"{name} power voltages do not match the macro specification")
    if abs(float(cell.get("width_um", -1)) - WIDTH) > 1e-6:
        errors.append(f"{name} manifest width is not {WIDTH} um")
    if abs(float(cell.get("height_um", -1)) - HEIGHT) > 1e-6:
        errors.append(f"{name} manifest height is not {HEIGHT} um")

    views = cell.get("views", {})
    expected = expected_views(name)
    if views != expected:
        errors.append(f"{name} manifest view paths do not follow the release layout")

    paths = {key: ROOT / relative for key, relative in expected.items()}
    missing_paths = [path for path in paths.values() if not path.is_file()]
    for path in missing_paths:
        errors.append(f"missing required file: {path.relative_to(ROOT)}")
    if missing_paths:
        continue

    lef_text = paths["lef"].read_text(errors="replace")
    liberty_text = paths["liberty"].read_text(errors="replace")
    header_text = paths["verilog_header"].read_text(errors="replace")
    behavioral_text = paths["verilog_behavioral"].read_text(errors="replace")
    testbench_text = paths["testbench"].read_text(errors="replace")

    if not re.search(rf"^MACRO\s+{re.escape(name)}\s*$", lef_text, re.M):
        errors.append(f"{name} LEF macro name mismatch")
    if not re.search(rf"^\s*FOREIGN\s+{re.escape(name)}\b", lef_text, re.M):
        errors.append(f"{name} LEF FOREIGN name mismatch")
    size = re.search(r"^\s*SIZE\s+([0-9.]+)\s+BY\s+([0-9.]+)\s*;", lef_text, re.M)
    if not size:
        errors.append(f"{name} LEF SIZE statement missing")
    elif (
        abs(float(size.group(1)) - WIDTH) > 1e-6
        or abs(float(size.group(2)) - HEIGHT) > 1e-6
    ):
        errors.append(f"{name} LEF boundary changed: {size.group(1)} x {size.group(2)} um")

    if not re.search(rf"^library\s*\(\s*{re.escape(name)}\s*\)", liberty_text, re.M):
        errors.append(f"{name} Liberty library name mismatch")
    if not re.search(rf"^\s*cell\s*\(\s*{re.escape(name)}\s*\)", liberty_text, re.M):
        errors.append(f"{name} Liberty cell name mismatch")

    header_pin_set = verilog_ports(paths["verilog_header"], name)
    behavioral_pin_set = verilog_ports(paths["verilog_behavioral"], name)
    header_directions = verilog_port_directions(paths["verilog_header"], name)
    behavioral_directions = verilog_port_directions(
        paths["verilog_behavioral"], name
    )
    released_lef_details = lef_pin_details(lef_text)
    released_liberty_directions = liberty_pin_directions(liberty_text)
    if header_pin_set is None:
        errors.append(f"{name} Verilog header module name mismatch")
    if behavioral_pin_set is None:
        errors.append(f"{name} behavioral module name mismatch")
    if not re.search(rf"\bmodule\s+{re.escape(name)}_tb\b", testbench_text):
        errors.append(f"{name} testbench module name mismatch")

    try:
        structures, gds_pin_set = read_gds(paths["gds"])
    except ValueError as error:
        errors.append(f"{name} GDS parse failed: {error}")
        structures, gds_pin_set = [], set()
    if structures != [name]:
        errors.append(f"{name} GDS structure names are {structures}")

    for pin in sorted(REFERENCE_ANALOG_PINS):
        analog_directions = {
            "Verilog header": (header_directions or {}).get(pin),
            "behavioral Verilog": (behavioral_directions or {}).get(pin),
            "LEF": released_lef_details.get(pin, {}).get("direction"),
            "Liberty": released_liberty_directions.get(pin),
        }
        for view_name, direction in analog_directions.items():
            if direction != "inout":
                errors.append(
                    f"{name} {view_name} analog pin {pin} must be inout"
                )

    reference_pins = lef_pins(lef_text)
    if len(reference_pins) != PIN_COUNT:
        errors.append(f"{name} LEF expected {PIN_COUNT} pins, found {len(reference_pins)}")

    exact_pin_views = {
        "Liberty": liberty_pins(liberty_text),
        "GDS": gds_pin_set,
    }
    if header_pin_set is not None:
        exact_pin_views["Verilog header"] = header_pin_set
    for view_name, actual_pins in exact_pin_views.items():
        report_pin_difference(errors, name, view_name, reference_pins, actual_pins)
    if behavioral_pin_set is not None:
        report_pin_difference(
            errors,
            name,
            "behavioral Verilog",
            reference_pins,
            behavioral_pin_set,
            allow_extra=(name == CIM_NAME),
        )

    for path, text in {
        paths["lef"]: lef_text,
        paths["liberty"]: liberty_text,
        paths["verilog_header"]: header_text,
        paths["verilog_behavioral"]: behavioral_text,
        paths["testbench"]: testbench_text,
    }.items():
        for legacy, pattern in LEGACY_NAME_PATTERNS.items():
            if re.search(pattern, text):
                errors.append(
                    f"legacy name {legacy} remains in {path.relative_to(ROOT)}"
                )

if errors:
    print("IP view validation FAILED:")
    for error in errors:
        print(f" - {error}")
    sys.exit(1)

for name in sorted(RELEASED_NAMES):
    print(f"PASS: {name}")
    print(f"PASS: {name} boundary {WIDTH} x {HEIGHT} um")
    print(f"PASS: {name} has {PIN_COUNT} consistent physical-interface pins")
    print(f"PASS: {name} analog pins are inout in Verilog, LEF and Liberty")
print("PASS: separate 1.8 V vccd1/vccd2 digital domains")
print("PASS: separate 3.3 V vdda1/vdda2 analog domains")
print("PASS: digital and analog domains share vssd1 ground")
print(
    f"PASS: {RAW_NAME} simulation interface has "
    f"{RAW_FUNCTIONAL_WIRE_COUNT} non-power wires including "
    f"{RAW_SCAN_PORT_COUNT} reference scan/test and "
    f"{RAW_ANALOG_PORT_COUNT} analog pins, "
    f"{RAW_WISHBONE_WIRE_COUNT} Wishbone wires and an internal TDC-stop "
    "surrogate, plus "
    f"{len(RAW_POWER_PINS)} power pins"
)
print(
    f"PASS: {RAW_NAME} supplied GDS/LEF and uncharacterized Liberty have "
    f"{RAW_WIRE_COUNT} consistent pins; signoff qualification is separate"
)
print(f"PASS: {RAW_NAME} supplied pin geometry matches between LEF and GDS")
print(
    f"PASS: {RAW_NAME} analog and supply pins are inout consistently in "
    "LEF, Verilog and Liberty"
)
