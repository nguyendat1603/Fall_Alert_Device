#!/usr/bin/env python3
"""
FallGuard_C3 KiCad 8 Project Generator
Generates native KiCad 8 files:
  - FallGuard_C3.kicad_pro
  - FallGuard_C3.kicad_sch
  - FallGuard_C3.kicad_pcb

Pinout matches ESP32-C3 SuperMini firmware:
  - I2C Bus (shared): SDA = GPIO 8, SCL = GPIO 9 -> MPU6050 (0x68) & MAX30102 (0x57)
  - Active-Low Buzzer (3-pin PNP module): SIG = GPIO 3
  - False-Alarm Cancel Tactile Button: BTN = GPIO 4 to GND (100nF hardware debounce)
  - Power: LiPo 3.7V 500mAh -> JST-PH 2P -> TP4056 (B+/B-) -> OUT+ -> SW_PWR -> ESP32-C3 5V/VBUS
"""

import json
import os
import uuid

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def uid(seed: str) -> str:
    """Deterministic UUIDv5 so regenerated files are reproducible."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"fallguard.c3.{seed}"))


# =============================================================================
# 1. KiCad 8 Project File (.kicad_pro)
# =============================================================================
def generate_kicad_pro() -> str:
    pro = {
        "board": {
            "3dviewports": [],
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.1,
                    "copper_line_width": 0.25,
                    "copper_text_italic": False,
                    "copper_text_size_h": 1.5,
                    "copper_text_size_v": 1.5,
                    "copper_text_thickness": 0.3,
                    "copper_text_upright": False,
                    "courtyard_line_width": 0.05,
                    "fab_line_width": 0.1,
                    "silk_line_width": 0.12,
                    "silk_text_size_h": 1.0,
                    "silk_text_size_v": 1.0,
                    "silk_text_thickness": 0.15,
                },
                "rules": {
                    "min_clearance": 0.2,
                    "min_copper_edge_clearance": 0.3,
                    "min_hole_clearance": 0.25,
                    "min_through_hole_diameter": 0.3,
                    "min_track_width": 0.2,
                    "min_via_annular_width": 0.15,
                    "min_via_diameter": 0.6,
                },
            },
            "layer_presets": [],
        },
        "meta": {
            "filename": "FallGuard_C3.kicad_pro",
            "version": 1,
        },
        "net_settings": {
            "classes": [
                {
                    "bus_width": 12,
                    "clearance": 0.2,
                    "diff_pair_gap": 0.25,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2,
                    "line_style": 0,
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.1,
                    "name": "Default",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": 0.25,
                    "via_diameter": 0.6,
                    "via_drill": 0.3,
                    "wire_width": 6,
                },
                {
                    "bus_width": 12,
                    "clearance": 0.25,
                    "diff_pair_gap": 0.25,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2,
                    "line_style": 0,
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.1,
                    "name": "Power",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": 0.5,
                    "via_diameter": 0.8,
                    "via_drill": 0.4,
                    "wire_width": 6,
                },
            ],
            "meta": {"version": 3},
            "netclass_assignments": {
                "+3V3": ["Power"],
                "GND": ["Power"],
                "VBAT_RAW": ["Power"],
                "VBAT_PROT": ["Power"],
                "V_SYS": ["Power"],
            },
        },
        "pcbnew": {
            "last_paths": {"gencad": "", "idf": "", "netlist": "", "specctra_dsn": "", "step": "", "vrml": ""},
            "page_layout_descr_file": "",
        },
        "schematic": {
            "legacy_lib_dir": "",
            "legacy_lib_list": [],
            "meta": {"version": 1},
        },
        "sheets": [[uid("root_sheet"), "Root"]],
        "text_variables": {},
    }
    return json.dumps(pro, indent=2) + "\n"


# =============================================================================
# 2. KiCad 8 Schematic File (.kicad_sch)
# =============================================================================
def _sch_pin(ptype: str, x: float, y: float, angle: int, length: float, name: str, num: str) -> str:
    return (
        f'        (pin {ptype} line (at {x:.2f} {y:.2f} {angle}) (length {length:.2f})\n'
        f'          (name "{name}" (effects (font (size 1.27 1.27))))\n'
        f'          (number "{num}" (effects (font (size 1.27 1.27))))\n'
        f'        )'
    )


def _sch_prop(key: str, val: str, x: float, y: float, hide: bool = False) -> str:
    h = " (hide yes)" if hide else ""
    return (
        f'    (property "{key}" "{val}" (at {x:.2f} {y:.2f} 0)\n'
        f'      (effects (font (size 1.27 1.27)){h})\n'
        f'    )'
    )


def _lib_box_symbol(
    lib_id: str,
    ref_prefix: str,
    val_default: str,
    w: float,
    h: float,
    left_pins: list,
    right_pins: list,
) -> str:
    """Create a clean rectangular lib_symbol with left & right pins on 2.54mm grid."""
    hw = w / 2.0
    hh = h / 2.0
    pin_len = 2.54
    lines = [
        f'    (symbol "{lib_id}" (in_bom yes) (on_board yes)',
        f'      (property "Reference" "{ref_prefix}" (at 0 {hh + 1.27:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'      (property "Value" "{val_default}" (at 0 {-hh - 1.27:.2f} 0) (effects (font (size 1.27 1.27))))',
        f'      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        f'      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        f'      (symbol "{lib_id.split(":")[-1]}_0_1"',
        f'        (rectangle (start {-hw:.2f} {hh:.2f}) (end {hw:.2f} {-hh:.2f})',
        f'          (stroke (width 0.254) (type default)) (fill (type background))',
        f'        )',
        f'      )',
        f'      (symbol "{lib_id.split(":")[-1]}_1_1"',
    ]
    for pnum, pname, ptype, py in left_pins:
        lines.append(_sch_pin(ptype, -hw - pin_len, py, 0, pin_len, pname, str(pnum)))
    for pnum, pname, ptype, py in right_pins:
        lines.append(_sch_pin(ptype, hw + pin_len, py, 180, pin_len, pname, str(pnum)))
    lines.append("      )")
    lines.append("    )")
    return "\n".join(lines)


def _lib_passive_symbol(lib_id: str, ref_prefix: str, val_default: str, is_cap: bool = False) -> str:
    short = lib_id.split(":")[-1]
    if is_cap:
        body = (
            f'        (polyline (pts (xy -2.032 0.762) (xy 2.032 0.762)) (stroke (width 0.508) (type default)) (fill (type none)))\n'
            f'        (polyline (pts (xy -2.032 -0.762) (xy 2.032 -0.762)) (stroke (width 0.508) (type default)) (fill (type none)))'
        )
    else:
        body = (
            f'        (rectangle (start -1.016 2.54) (end 1.016 -2.54) (stroke (width 0.254) (type default)) (fill (type none)))'
        )
    return "\n".join([
        f'    (symbol "{lib_id}" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)',
        f'      (property "Reference" "{ref_prefix}" (at 2.032 1.27 0) (effects (font (size 1.27 1.27)) (justify left)))',
        f'      (property "Value" "{val_default}" (at 2.032 -1.27 0) (effects (font (size 1.27 1.27)) (justify left)))',
        f'      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        f'      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        f'      (symbol "{short}_0_1"',
        body,
        f'      )',
        f'      (symbol "{short}_1_1"',
        _sch_pin("passive", 0, 3.81, 270, 1.27, "~", "1"),
        _sch_pin("passive", 0, -3.81, 90, 1.27, "~", "2"),
        f'      )',
        f'    )',
    ])


def _lib_power_symbol(name: str, is_gnd: bool = False) -> str:
    lib_id = f"power:{name}"
    if is_gnd:
        graphic = (
            '        (polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27))\n'
            '          (stroke (width 0) (type default)) (fill (type none)))'
        )
        pin = _sch_pin("power_in", 0, 0, 270, 0, name, "1")
        val_y = -3.81
    else:
        graphic = (
            '        (polyline (pts (xy -0.762 1.27) (xy 0 2.54) (xy 0.762 1.27))\n'
            '          (stroke (width 0) (type default)) (fill (type none)))\n'
            '        (polyline (pts (xy 0 0) (xy 0 2.54))\n'
            '          (stroke (width 0) (type default)) (fill (type none)))'
        )
        pin = _sch_pin("power_in", 0, 0, 90, 0, name, "1")
        val_y = 3.556
    return "\n".join([
        f'    (symbol "{lib_id}" (power) (pin_numbers hide) (pin_names (offset 0) hide) (in_bom yes) (on_board yes)',
        f'      (property "Reference" "#PWR" (at 0 -6.35 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        f'      (property "Value" "{name}" (at 0 {val_y:.3f} 0) (effects (font (size 1.27 1.27))))',
        f'      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        f'      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        f'      (symbol "{name}_0_1"',
        graphic,
        f'      )',
        f'      (symbol "{name}_1_1"',
        pin,
        f'      )',
        f'    )',
    ])


def _lib_pwr_flag() -> str:
    return "\n".join([
        '    (symbol "power:PWR_FLAG" (power) (pin_numbers hide) (pin_names (offset 0) hide) (in_bom yes) (on_board yes)',
        '      (property "Reference" "#FLG" (at 0 1.905 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        '      (property "Value" "PWR_FLAG" (at 0 3.81 0) (effects (font (size 1.27 1.27))))',
        '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        '      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        '      (symbol "PWR_FLAG_0_0"',
        '        (polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27))',
        '          (stroke (width 0) (type default)) (fill (type none)))',
        '      )',
        '      (symbol "PWR_FLAG_0_1"',
        _sch_pin("power_out", 0, 0, 90, 0, "pwr", "1"),
        '      )',
        '    )',
    ])


def _sch_inst(
    lib_id: str,
    ref: str,
    val: str,
    fp: str,
    x: float,
    y: float,
    pins: list,
    angle: int = 0,
    hide_ref: bool = False,
) -> str:
    lines = [
        f'  (symbol (lib_id "{lib_id}") (at {x:.2f} {y:.2f} {angle}) (unit 1)',
        f'    (in_bom yes) (on_board yes) (dnp no)',
        f'    (uuid "{uid("sch_sym_" + ref + "_" + str(x) + "_" + str(y))}")',
        _sch_prop("Reference", ref, x, y - 4.0, hide=hide_ref),
        _sch_prop("Value", val, x, y + 4.0, hide=False),
        _sch_prop("Footprint", fp, x, y, hide=True),
        _sch_prop("Datasheet", "", x, y, hide=True),
    ]
    for p in pins:
        lines.append(f'    (pin "{p}" (uuid "{uid("sch_pin_" + ref + "_" + str(p) + "_" + str(x) + "_" + str(y))}"))')
    lines.append(f'    (instances (project "FallGuard_C3" (path "/{uid("root_sheet")}" (reference "{ref}") (unit 1))))')
    lines.append("  )")
    return "\n".join(lines)


def _sch_wire(x1: float, y1: float, x2: float, y2: float, tag: str) -> str:
    return (
        f'  (wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f}))\n'
        f'    (stroke (width 0) (type default))\n'
        f'    (uuid "{uid("wire_" + tag)}")\n'
        f'  )'
    )


def _sch_label(name: str, x: float, y: float, angle: int = 0) -> str:
    return (
        f'  (label "{name}" (at {x:.2f} {y:.2f} {angle}) (fields_autoplaced yes)\n'
        f'    (effects (font (size 1.27 1.27)) (justify left bottom))\n'
        f'    (uuid "{uid("lbl_" + name + "_" + str(x) + "_" + str(y))}")\n'
        f'  )'
    )


def _sch_text(text: str, x: float, y: float) -> str:
    return (
        f'  (text "{text}" (exclude_from_sim no) (at {x:.2f} {y:.2f} 0)\n'
        f'    (effects (font (size 2.0 2.0) bold) (justify left))\n'
        f'    (uuid "{uid("txt_" + text[:20] + "_" + str(x))}")\n'
        f'  )'
    )


def generate_kicad_sch() -> str:
    # Build lib_symbols
    esp_left = [
        (1, "GPIO5", "bidirectional", 8.89),
        (2, "GPIO6", "bidirectional", 6.35),
        (3, "GPIO7", "bidirectional", 3.81),
        (4, "GPIO8/SDA", "bidirectional", 1.27),
        (5, "GPIO9/SCL", "bidirectional", -1.27),
        (6, "GPIO10", "bidirectional", -3.81),
        (7, "GPIO20/RX", "bidirectional", -6.35),
        (8, "GPIO21/TX", "bidirectional", -8.89),
    ]
    esp_right = [
        (16, "5V/VBUS", "power_in", 8.89),
        (15, "GND", "power_in", 6.35),
        (14, "3V3", "power_out", 3.81),
        (13, "GPIO4/BTN", "bidirectional", 1.27),
        (12, "GPIO3/BUZ", "bidirectional", -1.27),
        (11, "GPIO2", "bidirectional", -3.81),
        (10, "GPIO1", "bidirectional", -6.35),
        (9, "GPIO0", "bidirectional", -8.89),
    ]
    mpu_left = [
        (1, "VCC", "power_in", 8.89),
        (2, "GND", "power_in", 6.35),
        (3, "SCL", "input", 3.81),
        (4, "SDA", "bidirectional", 1.27),
        (5, "XDA", "bidirectional", -1.27),
        (6, "XCL", "output", -3.81),
        (7, "AD0", "input", -6.35),
        (8, "INT", "output", -8.89),
    ]
    max_left = [
        (1, "VIN", "power_in", 5.08),
        (2, "SCL", "input", 2.54),
        (3, "SDA", "bidirectional", 0.0),
        (4, "INT", "output", -2.54),
        (5, "GND", "power_in", -5.08),
    ]
    buz_left = [
        (1, "VCC", "power_in", 2.54),
        (2, "SIG", "input", 0.0),
        (3, "GND", "power_in", -2.54),
    ]
    tp_left = [
        (1, "IN+", "power_in", 2.54),
        (2, "IN-", "power_in", 0.0),
        (3, "B+", "power_in", -2.54),
        (4, "B-", "power_in", -5.08),
    ]
    tp_right = [
        (5, "OUT+", "power_out", 2.54),
        (6, "OUT-", "power_out", -2.54),
    ]
    jst_right = [
        (1, "BAT+", "passive", 1.27),
        (2, "BAT-", "passive", -1.27),
    ]
    sw_pwr_left = [(1, "A", "passive", 0.0)]
    sw_pwr_right = [(2, "COM", "passive", 1.27), (3, "C", "passive", -1.27)]
    sw_btn_left = [(1, "1", "passive", 0.0)]
    sw_btn_right = [(2, "2", "passive", 0.0)]

    lib_symbols = [
        _lib_box_symbol("FallGuard:ESP32-C3-SuperMini", "U", "ESP32-C3_SuperMini", 20.32, 22.86, esp_left, esp_right),
        _lib_box_symbol("FallGuard:MPU6050_GY521", "U", "MPU6050_GY521", 15.24, 22.86, mpu_left, []),
        _lib_box_symbol("FallGuard:MAX30102_Module", "U", "MAX30102_Module", 15.24, 15.24, max_left, []),
        _lib_box_symbol("FallGuard:Buzzer_PNP_3Pin", "BZ", "Buzzer_ActiveLow_PNP", 12.70, 10.16, buz_left, []),
        _lib_box_symbol("FallGuard:TP4056_Module", "U", "TP4056_USB-C_Prot", 15.24, 15.24, tp_left, tp_right),
        _lib_box_symbol("Connector:Conn_01x02_Pin", "J", "JST-PH_2P_LiPo", 7.62, 7.62, [], jst_right),
        _lib_box_symbol("Switch:SW_SPDT", "SW", "SW_PWR_Slide", 7.62, 7.62, sw_pwr_left, sw_pwr_right),
        _lib_box_symbol("Switch:SW_Push", "SW", "SW_CANCEL_6x6", 7.62, 5.08, sw_btn_left, sw_btn_right),
        _lib_passive_symbol("Device:R", "R", "4.7k", is_cap=False),
        _lib_passive_symbol("Device:C", "C", "100nF", is_cap=True),
        _lib_power_symbol("+3V3", is_gnd=False),
        _lib_power_symbol("GND", is_gnd=True),
        _lib_pwr_flag(),
    ]

    # Place symbols and wires cleanly in 4 functional blocks on an A3 sheet (420 x 297 mm)
    # Note: KiCad schematic Y increases downward, while symbol local Y increases upward (inverted Y).
    # So a symbol at (sx, sy) with local pin (px, py) has sheet coordinate (sx + px, sy - py).
    elements = []

    # Title annotations
    elements.append(_sch_text("1. POWER & LIPO CHARGING (3.7V 500mAh -> TP4056 -> SW_PWR -> ESP32-C3)", 25.4, 22.86))
    elements.append(_sch_text("2. ESP32-C3 SUPERMINI MCU", 147.32, 22.86))
    elements.append(_sch_text("3. I2C SENSORS: MPU6050 (0x68) & MAX30102 (0x57)", 254.0, 22.86))
    elements.append(_sch_text("4. ACTIVE-LOW BUZZER (GPIO3) & CANCEL BUTTON (GPIO4)", 25.4, 139.7))

    # --- Block 1: Power ---
    # J1 (JST-PH 2P) at (38.1, 63.5): right pins at x=38.1+6.35=44.45, y=63.5-1.27=62.23 (BAT+), 64.77 (BAT-)
    elements.append(_sch_inst("Connector:Conn_01x02_Pin", "J1", "JST-PH_2P_LiPo_3.7V", "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal", 38.1, 63.5, [1, 2]))
    elements.append(_sch_wire(44.45, 62.23, 55.88, 62.23, "j1_batp"))
    elements.append(_sch_label("VBAT_RAW", 45.72, 62.23))
    elements.append(_sch_wire(44.45, 64.77, 55.88, 64.77, "j1_batm"))
    elements.append(_sch_inst("power:GND", "#PWR01", "GND", "", 55.88, 64.77, [1], hide_ref=True))

    # U4 (TP4056) at (73.66, 58.42): left pins at x=73.66-10.16=63.50, right pins at x=83.82
    # B+ is local y=-2.54 -> sheet y=60.96; B- is local y=-5.08 -> sheet y=63.50
    # OUT+ is local y=+2.54 -> sheet y=55.88; OUT- is local y=-2.54 -> sheet y=60.96
    elements.append(_sch_inst("FallGuard:TP4056_Module", "U4", "TP4056_USB-C_Prot", "FallGuard:TP4056_Module", 73.66, 58.42, [1, 2, 3, 4, 5, 6]))
    elements.append(_sch_wire(55.88, 62.23, 55.88, 60.96, "batp_up"))
    elements.append(_sch_wire(55.88, 60.96, 63.50, 60.96, "batp_to_tp"))
    elements.append(_sch_wire(55.88, 64.77, 55.88, 63.50, "batm_up"))
    elements.append(_sch_wire(55.88, 63.50, 63.50, 63.50, "batm_to_tp"))
    # OUT- to GND
    elements.append(_sch_wire(83.82, 60.96, 88.90, 60.96, "tp_outm"))
    elements.append(_sch_inst("power:GND", "#PWR02", "GND", "", 88.90, 60.96, [1], hide_ref=True))
    elements.append(_sch_inst("power:PWR_FLAG", "#FLG01", "PWR_FLAG", "", 88.90, 60.96, [1], hide_ref=True))

    # SW1 (Slide Power Switch) at (104.14, 55.88): left pin 1 at x=97.79, y=55.88; right pin 2 (COM) at x=110.49, y=54.61
    elements.append(_sch_inst("Switch:SW_SPDT", "SW1", "SW_PWR_Slide", "Button_Switch_THT:SW_Slide_1P2T_CK_OS102011MS2QN1", 104.14, 55.88, [1, 2, 3]))
    elements.append(_sch_wire(83.82, 55.88, 97.79, 55.88, "tp_outp_sw"))
    elements.append(_sch_label("VBAT_PROT", 86.36, 55.88))
    elements.append(_sch_wire(110.49, 54.61, 121.92, 54.61, "sw_to_vsys"))
    elements.append(_sch_label("V_SYS", 114.30, 54.61))
    elements.append(_sch_inst("power:PWR_FLAG", "#FLG02", "PWR_FLAG", "", 121.92, 54.61, [1], hide_ref=True))

    # --- Block 2: ESP32-C3 SuperMini ---
    # U1 at (177.80, 68.58): left pins at x=177.80-12.70=165.10, right pins at x=190.50
    # Left pins: GPIO8/SDA local y=+1.27 -> sheet y=67.31; GPIO9/SCL local y=-1.27 -> sheet y=69.85
    # Right pins: 5V/VBUS local y=+8.89 -> sheet y=59.69; GND local y=+6.35 -> sheet y=62.23;
    #             3V3 local y=+3.81 -> sheet y=64.77; GPIO4/BTN local y=+1.27 -> sheet y=67.31;
    #             GPIO3/BUZ local y=-1.27 -> sheet y=69.85
    elements.append(_sch_inst("FallGuard:ESP32-C3-SuperMini", "U1", "ESP32-C3_SuperMini", "FallGuard:ESP32-C3_SuperMini", 177.80, 68.58, list(range(1, 17))))
    # I2C pins on U1
    elements.append(_sch_wire(154.94, 67.31, 165.10, 67.31, "u1_sda"))
    elements.append(_sch_label("I2C_SDA", 154.94, 67.31))
    elements.append(_sch_wire(154.94, 69.85, 165.10, 69.85, "u1_scl"))
    elements.append(_sch_label("I2C_SCL", 154.94, 69.85))
    # Right pins on U1
    elements.append(_sch_wire(190.50, 59.69, 203.20, 59.69, "u1_5v"))
    elements.append(_sch_label("V_SYS", 195.58, 59.69))
    elements.append(_sch_wire(190.50, 62.23, 200.66, 62.23, "u1_gnd"))
    elements.append(_sch_inst("power:GND", "#PWR03", "GND", "", 200.66, 62.23, [1], hide_ref=True))
    elements.append(_sch_wire(190.50, 64.77, 210.82, 64.77, "u1_3v3"))
    elements.append(_sch_inst("power:+3V3", "#PWR04", "+3V3", "", 210.82, 64.77, [1], hide_ref=True))
    elements.append(_sch_wire(190.50, 67.31, 208.28, 67.31, "u1_btn"))
    elements.append(_sch_label("BTN_CANCEL", 195.58, 67.31))
    elements.append(_sch_wire(190.50, 69.85, 208.28, 69.85, "u1_buz"))
    elements.append(_sch_label("BUZZER_SIG", 195.58, 69.85))

    # C3: 100nF 3V3 decoupling cap for ESP32-C3 at (218.44, 71.12)
    elements.append(_sch_inst("Device:C", "C3", "100nF", "Capacitor_SMD:C_0805_2012Metric", 218.44, 71.12, [1, 2]))
    elements.append(_sch_wire(210.82, 64.77, 218.44, 64.77, "c3_3v3_h"))
    elements.append(_sch_wire(218.44, 64.77, 218.44, 67.31, "c3_3v3_v"))
    elements.append(_sch_inst("power:GND", "#PWR05", "GND", "", 218.44, 74.93, [1], hide_ref=True))

    # --- Block 3: I2C Sensors & Pull-ups ---
    # I2C Pull-up Resistors R1 (SDA, 4.7k) at (259.08, 45.72) and R2 (SCL, 4.7k) at (269.24, 45.72)
    elements.append(_sch_inst("Device:R", "R1", "4.7k", "Resistor_SMD:R_0805_2012Metric", 259.08, 45.72, [1, 2]))
    elements.append(_sch_inst("power:+3V3", "#PWR06", "+3V3", "", 259.08, 41.91, [1], hide_ref=True))
    elements.append(_sch_wire(259.08, 49.53, 259.08, 53.34, "r1_sda"))
    elements.append(_sch_label("I2C_SDA", 259.08, 53.34))

    elements.append(_sch_inst("Device:R", "R2", "4.7k", "Resistor_SMD:R_0805_2012Metric", 274.32, 45.72, [1, 2]))
    elements.append(_sch_inst("power:+3V3", "#PWR07", "+3V3", "", 274.32, 41.91, [1], hide_ref=True))
    elements.append(_sch_wire(274.32, 49.53, 274.32, 53.34, "r2_scl"))
    elements.append(_sch_label("I2C_SCL", 274.32, 53.34))

    # U2 (MPU6050 GY-521, 0x68) at (289.56, 78.74): left pins at x=279.40
    # VCC y=69.85, GND y=72.39, SCL y=74.93, SDA y=77.47, AD0 y=85.09
    elements.append(_sch_inst("FallGuard:MPU6050_GY521", "U2", "MPU6050_GY521", "FallGuard:PinHeader_1x08_P2.54mm", 289.56, 78.74, list(range(1, 9))))
    elements.append(_sch_wire(269.24, 69.85, 279.40, 69.85, "u2_vcc"))
    elements.append(_sch_inst("power:+3V3", "#PWR08", "+3V3", "", 269.24, 69.85, [1], hide_ref=True))
    elements.append(_sch_wire(269.24, 72.39, 279.40, 72.39, "u2_gnd"))
    elements.append(_sch_inst("power:GND", "#PWR09", "GND", "", 269.24, 72.39, [1], hide_ref=True))
    elements.append(_sch_wire(266.70, 74.93, 279.40, 74.93, "u2_scl"))
    elements.append(_sch_label("I2C_SCL", 266.70, 74.93))
    elements.append(_sch_wire(266.70, 77.47, 279.40, 77.47, "u2_sda"))
    elements.append(_sch_label("I2C_SDA", 266.70, 77.47))
    # AD0 -> GND (sets I2C address 0x68)
    elements.append(_sch_wire(271.78, 85.09, 279.40, 85.09, "u2_ad0"))
    elements.append(_sch_inst("power:GND", "#PWR10", "GND", "", 271.78, 85.09, [1], hide_ref=True))
    # C1: 100nF decoupling for MPU6050 at (261.62, 73.66)
    elements.append(_sch_inst("Device:C", "C1", "100nF", "Capacitor_SMD:C_0805_2012Metric", 261.62, 73.66, [1, 2]))
    elements.append(_sch_wire(261.62, 69.85, 269.24, 69.85, "c1_vcc"))
    elements.append(_sch_inst("power:GND", "#PWR11", "GND", "", 261.62, 77.47, [1], hide_ref=True))

    # U3 (MAX30102, 0x57) at (289.56, 121.92): left pins at x=279.40
    # VIN y=116.84, SCL y=119.38, SDA y=121.92, INT y=124.46, GND y=127.00
    elements.append(_sch_inst("FallGuard:MAX30102_Module", "U3", "MAX30102_Module", "FallGuard:PinHeader_1x05_P2.54mm", 289.56, 121.92, [1, 2, 3, 4, 5]))
    elements.append(_sch_wire(269.24, 116.84, 279.40, 116.84, "u3_vin"))
    elements.append(_sch_inst("power:+3V3", "#PWR12", "+3V3", "", 269.24, 116.84, [1], hide_ref=True))
    elements.append(_sch_wire(266.70, 119.38, 279.40, 119.38, "u3_scl"))
    elements.append(_sch_label("I2C_SCL", 266.70, 119.38))
    elements.append(_sch_wire(266.70, 121.92, 279.40, 121.92, "u3_sda"))
    elements.append(_sch_label("I2C_SDA", 266.70, 121.92))
    elements.append(_sch_wire(269.24, 127.00, 279.40, 127.00, "u3_gnd"))
    elements.append(_sch_inst("power:GND", "#PWR13", "GND", "", 269.24, 127.00, [1], hide_ref=True))
    # C2: 100nF decoupling for MAX30102 at (261.62, 120.65)
    elements.append(_sch_inst("Device:C", "C2", "100nF", "Capacitor_SMD:C_0805_2012Metric", 261.62, 120.65, [1, 2]))
    elements.append(_sch_wire(261.62, 116.84, 269.24, 116.84, "c2_vcc"))
    elements.append(_sch_inst("power:GND", "#PWR14", "GND", "", 261.62, 124.46, [1], hide_ref=True))

    # --- Block 4: Active-Low Buzzer (GPIO3) & Cancel Button (GPIO4) ---
    # BZ1 at (58.42, 165.10): left pins at x=58.42-8.89=49.53; VCC y=162.56, SIG y=165.10, GND y=167.64
    elements.append(_sch_inst("FallGuard:Buzzer_PNP_3Pin", "BZ1", "Buzzer_ActiveLow_PNP", "FallGuard:PinHeader_1x03_P2.54mm", 58.42, 165.10, [1, 2, 3]))
    elements.append(_sch_wire(38.10, 162.56, 49.53, 162.56, "bz_vcc"))
    elements.append(_sch_inst("power:+3V3", "#PWR15", "+3V3", "", 38.10, 162.56, [1], hide_ref=True))
    elements.append(_sch_wire(38.10, 165.10, 49.53, 165.10, "bz_sig"))
    elements.append(_sch_label("BUZZER_SIG", 38.10, 165.10))
    elements.append(_sch_wire(38.10, 167.64, 49.53, 167.64, "bz_gnd"))
    elements.append(_sch_inst("power:GND", "#PWR16", "GND", "", 38.10, 167.64, [1], hide_ref=True))

    # SW2 (False-Alarm Cancel Button) at (121.92, 165.10): left pin 1 at x=115.57, y=165.10; right pin 2 at x=128.27, y=165.10
    elements.append(_sch_inst("Switch:SW_Push", "SW2", "SW_CANCEL_6x6", "Button_Switch_THT:SW_PUSH_6mm", 121.92, 165.10, [1, 2]))
    elements.append(_sch_wire(104.14, 165.10, 115.57, 165.10, "sw2_btn"))
    elements.append(_sch_label("BTN_CANCEL", 104.14, 165.10))
    elements.append(_sch_wire(128.27, 165.10, 134.62, 165.10, "sw2_gnd"))
    elements.append(_sch_inst("power:GND", "#PWR17", "GND", "", 134.62, 165.10, [1], hide_ref=True))
    # C4: 100nF hardware debounce capacitor across SW2 (BTN_CANCEL to GND) at (109.22, 171.45)
    elements.append(_sch_inst("Device:C", "C4", "100nF", "Capacitor_SMD:C_0805_2012Metric", 109.22, 171.45, [1, 2]))
    elements.append(_sch_wire(109.22, 165.10, 109.22, 167.64, "c4_btn"))
    elements.append(_sch_inst("power:GND", "#PWR18", "GND", "", 109.22, 175.26, [1], hide_ref=True))

    sch_lines = [
        '(kicad_sch',
        '  (version 20231120)',
        '  (generator "eeschema")',
        '  (generator_version "8.0")',
        f'  (uuid "{uid("root_sheet")}")',
        '  (paper "A3")',
        '  (title_block',
        '    (title "FallGuard C3 - Wrist-Wearable Fall Detection & Health Monitor")',
        '    (date "2026-12-19")',
        '    (rev "1.0")',
        '    (company "FallGuard IoT")',
        '    (comment 1 "MCU: ESP32-C3 SuperMini | I2C: SDA=GPIO8, SCL=GPIO9")',
        '    (comment 2 "Sensors: MPU6050 (0x68), MAX30102 (0x57) | Buzzer: GPIO3 (Active-Low) | Cancel: GPIO4")',
        '    (comment 3 "Power: LiPo 3.7V 500mAh -> JST-PH 2P -> TP4056 -> SW_PWR -> ESP32-C3 5V/VBUS")',
        '  )',
        '  (lib_symbols',
        "\n".join(lib_symbols),
        '  )',
        "\n".join(elements),
        '  (sheet_instances',
        '    (path "/" (page "1"))',
        '  )',
        ')',
    ]
    return "\n".join(sch_lines) + "\n"


# =============================================================================
# 3. KiCad 8 PCB File (.kicad_pcb)
# =============================================================================
NETS = {
    "": 0,
    "GND": 1,
    "+3V3": 2,
    "V_SYS": 3,
    "VBAT_RAW": 4,
    "VBAT_PROT": 5,
    "I2C_SDA": 6,
    "I2C_SCL": 7,
    "BUZZER_SIG": 8,
    "BTN_CANCEL": 9,
}


def _pcb_pad_th(num: str, x: float, y: float, net_name: str, shape: str = "circle", size: float = 1.6, drill: float = 1.0) -> str:
    nid = NETS[net_name]
    net_str = f'(net {nid} "{net_name}")' if net_name else ""
    return (
        f'    (pad "{num}" thru_hole {shape} (at {x:.2f} {y:.2f}) (size {size:.2f} {size:.2f}) '
        f'(drill {drill:.2f}) (layers "*.Cu" "*.Mask") {net_str} (uuid "{uid(f"pad_{num}_{x}_{y}_{net_name}")}"))'
    )


def _pcb_pad_smd(num: str, x: float, y: float, net_name: str, sx: float = 1.0, sy: float = 1.2) -> str:
    nid = NETS[net_name]
    net_str = f'(net {nid} "{net_name}")' if net_name else ""
    return (
        f'    (pad "{num}" smd roundrect (at {x:.2f} {y:.2f}) (size {sx:.2f} {sy:.2f}) '
        f'(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25) {net_str} (uuid "{uid(f"smd_{num}_{x}_{y}_{net_name}")}"))'
    )


def _pcb_fp(fp_id: str, ref: str, val: str, x: float, y: float, angle: float, pads: list, silk_box: tuple = None) -> str:
    lines = [
        f'  (footprint "{fp_id}" (layer "F.Cu") (uuid "{uid("fp_" + ref)}")',
        f'    (at {x:.2f} {y:.2f} {angle:.1f})',
        f'    (property "Reference" "{ref}" (at 0 -2.0 0) (layer "F.SilkS") (uuid "{uid("fpref_" + ref)}") (effects (font (size 0.8 0.8) (thickness 0.15))))',
        f'    (property "Value" "{val}" (at 0 2.0 0) (layer "F.Fab") (uuid "{uid("fpval_" + ref)}") (effects (font (size 0.8 0.8) (thickness 0.15))))',
    ]
    if silk_box:
        x1, y1, x2, y2 = silk_box
        lines.append(
            f'    (fp_rect (start {x1:.2f} {y1:.2f}) (end {x2:.2f} {y2:.2f}) '
            f'(stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid("silk_" + ref)}"))'
        )
    lines.extend(pads)
    lines.append("  )")
    return "\n".join(lines)


def _pcb_seg(x1: float, y1: float, x2: float, y2: float, width: float, layer: str, net_name: str, tag: str) -> str:
    nid = NETS[net_name]
    return (
        f'  (segment (start {x1:.2f} {y1:.2f}) (end {x2:.2f} {y2:.2f}) '
        f'(width {width:.2f}) (layer "{layer}") (net {nid}) (uuid "{uid("seg_" + tag)}"))'
    )


def _pcb_via(x: float, y: float, net_name: str, tag: str) -> str:
    nid = NETS[net_name]
    return (
        f'  (via (at {x:.2f} {y:.2f}) (size 0.6) (drill 0.3) (layers "F.Cu" "B.Cu") '
        f'(net {nid}) (uuid "{uid("via_" + tag)}"))'
    )


def generate_kicad_pcb() -> str:
    # Board outline: 44.0mm x 34.0mm, origin at (100.0, 100.0) -> (144.0, 134.0), 3.0mm corner radius
    bx0, by0, bx1, by1, r = 100.0, 100.0, 144.0, 134.0, 3.0
    # 4 straight edges + 4 rounded corner arcs on Edge.Cuts
    import math
    d = r * (1.0 - math.sqrt(2.0) / 2.0)
    edge_cuts = [
        # Top, Right, Bottom, Left edges
        f'  (gr_line (start {bx0+r:.2f} {by0:.2f}) (end {bx1-r:.2f} {by0:.2f}) (stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{uid("ec_top")}"))',
        f'  (gr_line (start {bx1:.2f} {by0+r:.2f}) (end {bx1:.2f} {by1-r:.2f}) (stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{uid("ec_right")}"))',
        f'  (gr_line (start {bx1-r:.2f} {by1:.2f}) (end {bx0+r:.2f} {by1:.2f}) (stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{uid("ec_bot")}"))',
        f'  (gr_line (start {bx0:.2f} {by1-r:.2f}) (end {bx0:.2f} {by0+r:.2f}) (stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{uid("ec_left")}"))',
        # Rounded corners
        f'  (gr_arc (start {bx0:.2f} {by0+r:.2f}) (mid {bx0+d:.2f} {by0+d:.2f}) (end {bx0+r:.2f} {by0:.2f}) (stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{uid("ec_tl")}"))',
        f'  (gr_arc (start {bx1-r:.2f} {by0:.2f}) (mid {bx1-d:.2f} {by0+d:.2f}) (end {bx1:.2f} {by0+r:.2f}) (stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{uid("ec_tr")}"))',
        f'  (gr_arc (start {bx1:.2f} {by1-r:.2f}) (mid {bx1-d:.2f} {by1-d:.2f}) (end {bx1-r:.2f} {by1:.2f}) (stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{uid("ec_br")}"))',
        f'  (gr_arc (start {bx0+r:.2f} {by1:.2f}) (mid {bx0+d:.2f} {by1-d:.2f}) (end {bx0:.2f} {by1-r:.2f}) (stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{uid("ec_bl")}"))',
    ]

    footprints = []

    # 4x M2 Mounting Holes (inset 3.0mm from edges)
    for idx, (hx, hy) in enumerate([(103.0, 103.0), (141.0, 103.0), (103.0, 131.0), (141.0, 131.0)], start=1):
        pad = f'    (pad "1" np_thru_hole circle (at 0 0) (size 2.2 2.2) (drill 2.2) (layers "*.Cu" "*.Mask") (uuid "{uid(f"mh_{idx}")}"))'
        footprints.append(_pcb_fp("MountingHole:MountingHole_2.2mm_M2", f"H{idx}", "M2_Hole", hx, hy, 0, [pad]))

    # U1: ESP32-C3 SuperMini centered at (122.0, 117.0)
    # Left column at x=-7.62 (board x=114.38), Right column at x=+7.62 (board x=129.62)
    # 8 rows: y = -8.89 to +8.89 step 2.54
    u1_left_nets = ["", "", "", "I2C_SDA", "I2C_SCL", "", "", ""]  # pins 1..8 (pin4=GPIO8/SDA, pin5=GPIO9/SCL)
    u1_right_nets = ["V_SYS", "GND", "+3V3", "BTN_CANCEL", "BUZZER_SIG", "", "", ""]  # pins 16..9
    u1_pads = []
    for i in range(8):
        py = -8.89 + i * 2.54
        u1_pads.append(_pcb_pad_th(str(i + 1), -7.62, py, u1_left_nets[i], shape="rect" if i == 0 else "circle"))
        u1_pads.append(_pcb_pad_th(str(16 - i), 7.62, py, u1_right_nets[i]))
    footprints.append(_pcb_fp("FallGuard:ESP32-C3_SuperMini", "U1", "ESP32-C3_SuperMini", 122.0, 117.0, 0, u1_pads, (-9.0, -11.25, 9.0, 11.25)))

    # U2: MPU6050 GY-521 1x8 header at (107.0, 117.0) (vertical)
    # Pins 1..8: VCC(+3V3), GND, SCL, SDA, XDA, XCL, AD0(GND), INT
    u2_nets = ["+3V3", "GND", "I2C_SCL", "I2C_SDA", "", "", "GND", ""]
    u2_pads = [_pcb_pad_th(str(i + 1), 0, -8.89 + i * 2.54, u2_nets[i], shape="rect" if i == 0 else "circle") for i in range(8)]
    footprints.append(_pcb_fp("FallGuard:PinHeader_1x08_P2.54mm", "U2", "MPU6050_GY521", 107.0, 117.0, 0, u2_pads, (-1.3, -10.2, 1.3, 10.2)))

    # U3: MAX30102 1x5 header at (122.0, 130.5) (horizontal along bottom edge for optical sensor access)
    # Pins 1..5: VIN(+3V3), SCL, SDA, INT, GND
    u3_nets = ["+3V3", "I2C_SCL", "I2C_SDA", "", "GND"]
    u3_pads = [_pcb_pad_th(str(i + 1), -5.08 + i * 2.54, 0, u3_nets[i], shape="rect" if i == 0 else "circle") for i in range(5)]
    footprints.append(_pcb_fp("FallGuard:PinHeader_1x05_P2.54mm", "U3", "MAX30102_Module", 122.0, 130.5, 0, u3_pads, (-6.5, -1.3, 6.5, 1.3)))

    # U4: TP4056 Charger Module header at (137.0, 111.0)
    # Pads: 1=IN+, 2=IN-, 3=B+(VBAT_RAW), 4=B-(GND), 5=OUT+(VBAT_PROT), 6=OUT-(GND)
    u4_pads = [
        _pcb_pad_th("3", -2.54, -2.54, "VBAT_RAW", shape="rect"),
        _pcb_pad_th("4", -2.54, 2.54, "GND"),
        _pcb_pad_th("5", 2.54, -2.54, "VBAT_PROT"),
        _pcb_pad_th("6", 2.54, 2.54, "GND"),
    ]
    footprints.append(_pcb_fp("FallGuard:TP4056_Module", "U4", "TP4056_USB-C", 137.0, 111.0, 0, u4_pads, (-4.0, -4.0, 4.0, 4.0)))

    # J1: JST-PH 2.0mm Battery Connector at (137.0, 103.5)
    j1_pads = [
        _pcb_pad_th("1", -1.0, 0, "VBAT_RAW", shape="rect", size=1.4, drill=0.8),
        _pcb_pad_th("2", 1.0, 0, "GND", size=1.4, drill=0.8),
    ]
    footprints.append(_pcb_fp("Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal", "J1", "JST-PH_2P", 137.0, 103.5, 0, j1_pads, (-2.95, -2.0, 2.95, 2.0)))

    # SW1: Slide Power Switch at (137.0, 119.0)
    sw1_pads = [
        _pcb_pad_th("1", 0, -2.54, "VBAT_PROT", shape="rect", size=1.4, drill=0.8),
        _pcb_pad_th("2", 0, 0, "V_SYS", size=1.4, drill=0.8),
        _pcb_pad_th("3", 0, 2.54, "", size=1.4, drill=0.8),
    ]
    footprints.append(_pcb_fp("Button_Switch_THT:SW_Slide_1P2T_CK_OS102011MS2QN1", "SW1", "SW_PWR", 137.0, 119.0, 0, sw1_pads, (-1.8, -4.0, 1.8, 4.0)))

    # BZ1: Active-Low PNP Buzzer 3-pin header at (137.0, 126.5)
    bz_pads = [
        _pcb_pad_th("1", -2.54, 0, "+3V3", shape="rect"),
        _pcb_pad_th("2", 0, 0, "BUZZER_SIG"),
        _pcb_pad_th("3", 2.54, 0, "GND"),
    ]
    footprints.append(_pcb_fp("FallGuard:PinHeader_1x03_P2.54mm", "BZ1", "Buzzer_PNP", 137.0, 126.5, 0, bz_pads, (-3.8, -1.3, 3.8, 1.3)))

    # SW2: False-Alarm Cancel Tactile Button 6x6mm at (122.0, 103.5)
    sw2_pads = [
        _pcb_pad_th("1", -3.25, 0, "BTN_CANCEL", size=1.6, drill=1.0),
        _pcb_pad_th("2", 3.25, 0, "GND", size=1.6, drill=1.0),
    ]
    footprints.append(_pcb_fp("Button_Switch_THT:SW_PUSH_6mm", "SW2", "SW_CANCEL", 122.0, 103.5, 0, sw2_pads, (-3.0, -3.0, 3.0, 3.0)))

    # SMD 0805 Passives (R1, R2, C1, C2, C3, C4)
    passives = [
        ("R1", "4.7k", 111.0, 113.0, "+3V3", "I2C_SDA", "Resistor_SMD:R_0805_2012Metric"),
        ("R2", "4.7k", 111.0, 116.0, "+3V3", "I2C_SCL", "Resistor_SMD:R_0805_2012Metric"),
        ("C1", "100nF", 111.0, 108.5, "+3V3", "GND", "Capacitor_SMD:C_0805_2012Metric"),
        ("C2", "100nF", 114.5, 130.5, "+3V3", "GND", "Capacitor_SMD:C_0805_2012Metric"),
        ("C3", "100nF", 133.0, 114.5, "+3V3", "GND", "Capacitor_SMD:C_0805_2012Metric"),
        ("C4", "100nF", 116.5, 103.5, "BTN_CANCEL", "GND", "Capacitor_SMD:C_0805_2012Metric"),
    ]
    for ref, val, px, py, n1, n2, fpid in passives:
        pads = [_pcb_pad_smd("1", -0.95, 0, n1), _pcb_pad_smd("2", 0.95, 0, n2)]
        footprints.append(_pcb_fp(fpid, ref, val, px, py, 0, pads, (-1.5, -0.8, 1.5, 0.8)))

    # Routed Copper Tracks (F.Cu & B.Cu) + Vias
    tracks = [
        # VBAT_RAW: J1.1 (136.0, 103.5) -> U4.3 (134.46, 108.46)
        _pcb_seg(136.0, 103.5, 134.46, 103.5, 0.5, "F.Cu", "VBAT_RAW", "vbat1"),
        _pcb_seg(134.46, 103.5, 134.46, 108.46, 0.5, "F.Cu", "VBAT_RAW", "vbat2"),
        # VBAT_PROT: U4.5 (139.54, 108.46) -> SW1.1 (137.0, 116.46)
        _pcb_seg(139.54, 108.46, 139.54, 116.46, 0.5, "F.Cu", "VBAT_PROT", "vprot1"),
        _pcb_seg(139.54, 116.46, 137.0, 116.46, 0.5, "F.Cu", "VBAT_PROT", "vprot2"),
        # V_SYS: SW1.2 (137.0, 119.0) -> U1.16 (129.62, 108.11) via B.Cu
        _pcb_seg(137.0, 119.0, 132.0, 119.0, 0.5, "B.Cu", "V_SYS", "vsys1"),
        _pcb_seg(132.0, 119.0, 132.0, 108.11, 0.5, "B.Cu", "V_SYS", "vsys2"),
        _pcb_seg(132.0, 108.11, 129.62, 108.11, 0.5, "B.Cu", "V_SYS", "vsys3"),
        # +3V3 distribution: U1.14 (129.62, 113.19) -> C3, BZ1, U2, U3, R1, R2, C1, C2
        _pcb_seg(129.62, 113.19, 132.05, 114.5, 0.5, "F.Cu", "+3V3", "3v3_c3"),
        _pcb_seg(132.05, 114.5, 134.46, 126.5, 0.5, "F.Cu", "+3V3", "3v3_bz"),
        _pcb_via(128.0, 113.19, "+3V3", "3v3_v1"),
        _pcb_seg(129.62, 113.19, 128.0, 113.19, 0.5, "F.Cu", "+3V3", "3v3_u1v"),
        _pcb_seg(128.0, 113.19, 107.0, 108.11, 0.5, "B.Cu", "+3V3", "3v3_u2"),
        _pcb_seg(107.0, 108.11, 110.05, 108.5, 0.4, "F.Cu", "+3V3", "3v3_c1"),
        _pcb_seg(110.05, 108.5, 110.05, 113.0, 0.3, "F.Cu", "+3V3", "3v3_r1"),
        _pcb_seg(110.05, 113.0, 110.05, 116.0, 0.3, "F.Cu", "+3V3", "3v3_r2"),
        _pcb_seg(107.0, 108.11, 104.5, 108.11, 0.4, "B.Cu", "+3V3", "3v3_u3a"),
        _pcb_seg(104.5, 108.11, 104.5, 130.5, 0.4, "B.Cu", "+3V3", "3v3_u3b"),
        _pcb_seg(104.5, 130.5, 116.92, 130.5, 0.4, "B.Cu", "+3V3", "3v3_u3c"),
        # I2C_SDA: U1.4 (114.38, 115.73) -> R1.2 (111.95, 113.0), U2.4 (107.0, 115.73), U3.3 (122.0, 130.5)
        _pcb_seg(114.38, 115.73, 111.95, 113.0, 0.25, "F.Cu", "I2C_SDA", "sda_r1"),
        _pcb_seg(114.38, 115.73, 107.0, 115.73, 0.25, "F.Cu", "I2C_SDA", "sda_u2"),
        _pcb_seg(114.38, 115.73, 122.0, 130.5, 0.25, "F.Cu", "I2C_SDA", "sda_u3"),
        # I2C_SCL: U1.5 (114.38, 118.27) -> R2.2 (111.95, 116.0), U2.3 (107.0, 113.19), U3.2 (119.46, 130.5)
        _pcb_seg(114.38, 118.27, 111.95, 116.0, 0.25, "F.Cu", "I2C_SCL", "scl_r2"),
        _pcb_seg(111.95, 116.0, 107.0, 113.19, 0.25, "F.Cu", "I2C_SCL", "scl_u2"),
        _pcb_seg(114.38, 118.27, 119.46, 130.5, 0.25, "F.Cu", "I2C_SCL", "scl_u3"),
        # BUZZER_SIG: U1.12 (129.62, 118.27) -> BZ1.2 (137.0, 126.5)
        _pcb_seg(129.62, 118.27, 137.0, 126.5, 0.25, "F.Cu", "BUZZER_SIG", "buz1"),
        # BTN_CANCEL: U1.13 (129.62, 115.73) -> SW2.1 (118.75, 103.5) -> C4.1 (115.55, 103.5)
        _pcb_seg(129.62, 115.73, 118.75, 103.5, 0.25, "F.Cu", "BTN_CANCEL", "btn1"),
        _pcb_seg(118.75, 103.5, 115.55, 103.5, 0.25, "F.Cu", "BTN_CANCEL", "btn2"),
    ]

    # Silkscreen text
    silk_texts = [
        f'  (gr_text "FallGuard C3 v1.0" (at 122.0 100.8 0) (layer "F.SilkS") (uuid "{uid("st_title")}") (effects (font (size 1.0 1.0) (thickness 0.15))))',
        f'  (gr_text "CANCEL" (at 122.0 106.8 0) (layer "F.SilkS") (uuid "{uid("st_cancel")}") (effects (font (size 0.8 0.8) (thickness 0.12))))',
        f'  (gr_text "PWR" (at 141.5 119.0 90) (layer "F.SilkS") (uuid "{uid("st_pwr")}") (effects (font (size 0.8 0.8) (thickness 0.12))))',
        f'  (gr_text "BAT 3.7V" (at 137.0 101.2 0) (layer "F.SilkS") (uuid "{uid("st_bat")}") (effects (font (size 0.7 0.7) (thickness 0.12))))',
    ]

    # B.Cu GND Copper Pour Zone
    gnd_zone = (
        f'  (zone (net 1) (net_name "GND") (layer "B.Cu") (uuid "{uid("zone_gnd")}")\n'
        f'    (hatch edge 0.5)\n'
        f'    (connect_pads (clearance 0.25))\n'
        f'    (min_thickness 0.25)\n'
        f'    (fill (thermal_gap 0.3) (thermal_bridge_width 0.3))\n'
        f'    (polygon (pts (xy 100.5 100.5) (xy 143.5 100.5) (xy 143.5 133.5) (xy 100.5 133.5)))\n'
        f'  )'
    )

    net_decls = "\n".join([f'  (net {nid} "{name}")' for name, nid in NETS.items()])

    pcb_lines = [
        '(kicad_pcb',
        '  (version 20240108)',
        '  (generator "pcbnew")',
        '  (generator_version "8.0")',
        '  (general (thickness 1.6) (legacy_teardrops no))',
        '  (paper "A4")',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (32 "B.Adhes" user "B.Adhesive")',
        '    (33 "F.Adhes" user "F.Adhesive")',
        '    (34 "B.Paste" user)',
        '    (35 "F.Paste" user)',
        '    (36 "B.SilkS" user "B.Silkscreen")',
        '    (37 "F.SilkS" user "F.Silkscreen")',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (40 "Dwgs.User" user "User.Drawings")',
        '    (44 "Edge.Cuts" user)',
        '    (46 "B.CrtYd" user "B.Courtyard")',
        '    (47 "F.CrtYd" user "F.Courtyard")',
        '    (48 "B.Fab" user)',
        '    (49 "F.Fab" user)',
        '  )',
        '  (setup',
        '    (pad_to_mask_clearance 0.05)',
        '    (allow_soldermask_bridges_in_footprints no)',
        '    (pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000))',
        '  )',
        net_decls,
        "\n".join(edge_cuts),
        "\n".join(silk_texts),
        "\n".join(footprints),
        "\n".join(tracks),
        gnd_zone,
        ')',
    ]
    return "\n".join(pcb_lines) + "\n"


def validate_sexpr(content: str, filename: str) -> None:
    """Verify balanced parentheses and valid S-expression quotes."""
    depth = 0
    in_str = False
    esc = False
    for idx, ch in enumerate(content):
        if esc:
            esc = False
            continue
        if ch == "\\" and in_str:
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if not in_str:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    raise ValueError(f"{filename}: unexpected ')' at char {idx}")
    if in_str:
        raise ValueError(f"{filename}: unclosed string literal")
    if depth != 0:
        raise ValueError(f"{filename}: unbalanced parentheses (depth={depth})")
    print(f"[OK] {filename}: S-expression syntax valid ({len(content)} bytes)")


def main() -> None:
    pro_path = os.path.join(OUT_DIR, "FallGuard_C3.kicad_pro")
    sch_path = os.path.join(OUT_DIR, "FallGuard_C3.kicad_sch")
    pcb_path = os.path.join(OUT_DIR, "FallGuard_C3.kicad_pcb")

    pro_txt = generate_kicad_pro()
    json.loads(pro_txt)  # Validate JSON
    with open(pro_path, "w", encoding="utf-8") as f:
        f.write(pro_txt)
    print(f"[OK] FallGuard_C3.kicad_pro: JSON valid ({len(pro_txt)} bytes)")

    sch_txt = generate_kicad_sch()
    validate_sexpr(sch_txt, "FallGuard_C3.kicad_sch")
    with open(sch_path, "w", encoding="utf-8") as f:
        f.write(sch_txt)

    pcb_txt = generate_kicad_pcb()
    validate_sexpr(pcb_txt, "FallGuard_C3.kicad_pcb")
    with open(pcb_path, "w", encoding="utf-8") as f:
        f.write(pcb_txt)


if __name__ == "__main__":
    main()
