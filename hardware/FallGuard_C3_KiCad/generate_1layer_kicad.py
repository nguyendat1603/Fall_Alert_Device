#!/usr/bin/env python3
"""
FallGuard C3 - 1-Layer (Single-Sided B.Cu) KiCad 8 Schematic & PCB Generator
Matches exact physical modules photographed by the user:
  - U1: ESP32-C3 SuperMini (2x8 2.54mm, 15.24mm row spacing, 22.5x18mm)
  - U2: GY-521 MPU6050 (8-pin 2.54mm: VCC, GND, SCL, SDA, XDA, XCL, AD0, INT)
  - U3: MAX30102 HW-641 V0.0.0 (5-pin 2.54mm: VIN, GND, SCL, SDA, INT - mounted on bottom face for wrist contact)
  - BZ1: MH-FMD Active-Low Buzzer (3-pin 2.54mm: GND, I/O, VCC)
  - SW_CANCEL: 6x6mm 4-pin THT Tactile Switch (GPIO4 -> GND, 30s cancel)
  - U4: TP4056 USB-C Charger/Protection Module (B+, B-, OUT+, OUT-)
  - J_BAT: JST-PH 2.0mm 2-pin for LiPo 3.7V 500mAh (503035)
  - SW_PWR: SPDT Slide Power Switch (2.54mm 3-pin)
  - D1: 1N5819 Schottky Diode (anti-backfeed protection)
  - R1, R2: 4.7k Ohm THT 1/4W I2C pull-ups
  - C1, C2, C3: 100nF THT ceramic decoupling/debounce capacitors
  - JP1: 0 Ohm THT Jumper (single-layer bridge if needed)

Design rules strictly satisfy 1-Layer JLCPCB / PCBWay student settings:
  - 1 Copper Layer: B.Cu ONLY (0 vias, 0 F.Cu tracks)
  - Signal track width: 0.40mm (15.7 mil > 10 mil)
  - Power track width:  0.80mm (31.5 mil > 10 mil)
  - Min drill hole:     0.90mm (> 0.80mm)
  - Board size:         58.0mm x 42.0mm (4x M2 mounting holes)
"""

import os
import uuid
import math

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def uid():
    return str(uuid.uuid4())


def generate_schematic():
    # Clean, well-spaced KiCad 8 schematic with exact datasheet pinouts
    lines = []
    w = lines.append

    w('(kicad_sch')
    w('  (version 20231120)')
    w('  (generator "fallguard_1layer_gen")')
    w('  (generator_version "2.0")')
    w(f'  (uuid "{uid()}")')
    w('  (paper "A4")')
    w('  (title_block')
    w('    (title "FallGuard C3 - Vong Tay Chong Nga (1-Layer PCB)")')
    w('    (date "2026-12-22")')
    w('    (rev "2.0")')
    w('    (company "HUST IT4735 - IoT & Applications")')
    w('    (comment 1 "ESP32-C3 SuperMini + GY-521 MPU6050 + MAX30102 HW-641 + MH-FMD Buzzer")')
    w('    (comment 2 "30s False-Alarm Cancel Button (GPIO4) + LiPo 3.7V 500mAh + TP4056")')
    w('    (comment 3 "1-Layer Single-Sided FR-4 (B.Cu only, >=10mil, >=0.9mm drill) for JLCPCB")')
    w('  )')

    # Minimal embedded lib_symbols for clean rendering in KiCad 8 & GemCAD Viewer
    w('  (lib_symbols')

    def add_box_sym(name, ref_prefix, pins_left, pins_right, box_w=20.32):
        n_rows = max(len(pins_left), len(pins_right))
        half_h = max(3.81, (n_rows * 2.54) / 2.0 + 1.27)
        half_w = box_w / 2.0
        w(f'    (symbol "{name}" (in_bom yes) (on_board yes)')
        w(f'      (property "Reference" "{ref_prefix}" (at 0 {half_h + 1.905:.3f} 0) (effects (font (size 1.27 1.27))))')
        w(f'      (property "Value" "{name}" (at 0 {-half_h - 1.905:.3f} 0) (effects (font (size 1.27 1.27))))')
        w(f'      (symbol "{name}_0_1"')
        w(f'        (rectangle (start {-half_w:.3f} {half_h:.3f}) (end {half_w:.3f} {-half_h:.3f}) (stroke (width 0.254) (type default)) (fill (type background)))')
        w('      )')
        w(f'      (symbol "{name}_1_1"')
        for i, (pnum, pname) in enumerate(pins_left):
            py = half_h - 2.54 - i * 2.54
            w(f'        (pin bidirectional line (at {-half_w - 2.54:.3f} {py:.3f} 0) (length 2.54) (name "{pname}" (effects (font (size 1.0 1.0)))) (number "{pnum}" (effects (font (size 1.0 1.0)))))')
        for i, (pnum, pname) in enumerate(pins_right):
            py = half_h - 2.54 - i * 2.54
            w(f'        (pin bidirectional line (at {half_w + 2.54:.3f} {py:.3f} 180) (length 2.54) (name "{pname}" (effects (font (size 1.0 1.0)))) (number "{pnum}" (effects (font (size 1.0 1.0)))))')
        w('      )')
        w('    )')

    add_box_sym(
        "ESP32_C3_SuperMini", "U",
        [("1", "GPIO5"), ("2", "GPIO6"), ("3", "GPIO7"), ("4", "GPIO8_SDA"),
         ("5", "GPIO9_SCL"), ("6", "GPIO10"), ("7", "GPIO20_RX"), ("8", "GPIO21_TX")],
        [("9", "5V"), ("10", "GND"), ("11", "3V3"), ("12", "GPIO4_BTN"),
         ("13", "GPIO3_BZ"), ("14", "GPIO2"), ("15", "GPIO1"), ("16", "GPIO0")],
        box_w=25.4
    )
    add_box_sym(
        "GY521_MPU6050", "U",
        [("1", "VCC"), ("2", "GND"), ("3", "SCL"), ("4", "SDA"),
         ("5", "XDA"), ("6", "XCL"), ("7", "AD0"), ("8", "INT")],
        [],
        box_w=17.78
    )
    add_box_sym(
        "MAX30102_HW641", "U",
        [("1", "VIN"), ("2", "GND"), ("3", "SCL"), ("4", "SDA"), ("5", "INT")],
        [],
        box_w=17.78
    )
    add_box_sym(
        "MH_FMD_Buzzer", "BZ",
        [("1", "GND"), ("2", "I/O"), ("3", "VCC")],
        [],
        box_w=15.24
    )
    add_box_sym(
        "TP4056_Module", "U",
        [("1", "B+"), ("2", "B-")],
        [("3", "OUT+"), ("4", "OUT-")],
        box_w=17.78
    )
    add_box_sym("JST_PH_2P", "J", [("1", "VBAT+"), ("2", "GND")], [], box_w=12.7)
    add_box_sym("SW_SPDT", "SW", [("1", "IN")], [("2", "COM"), ("3", "NC")], box_w=10.16)
    add_box_sym("SW_Tactile_6x6", "SW", [("1", "A1"), ("2", "A2")], [("3", "B1"), ("4", "B2")], box_w=10.16)
    add_box_sym("Diode_1N5819", "D", [("1", "A")], [("2", "K")], box_w=10.16)
    add_box_sym("R_THT", "R", [("1", "1")], [("2", "2")], box_w=7.62)
    add_box_sym("C_THT", "C", [("1", "1")], [("2", "2")], box_w=7.62)
    w('  )')

    # Helper to place symbol instance
    def place_sym(lib_id, ref, val, x, y, fp):
        w(f'  (symbol (lib_id "{lib_id}") (at {x:.2f} {y:.2f} 0) (unit 1) (in_bom yes) (on_board yes) (uuid "{uid()}")')
        w(f'    (property "Reference" "{ref}" (at {x:.2f} {y - 12.0:.2f} 0) (effects (font (size 1.27 1.27))))')
        w(f'    (property "Value" "{val}" (at {x:.2f} {y + 12.0:.2f} 0) (effects (font (size 1.27 1.27))))')
        w(f'    (property "Footprint" "{fp}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))')
        w('  )')

    def wire(x1, y1, x2, y2):
        w(f'  (wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) (stroke (width 0.254) (type default)) (uuid "{uid()}"))')

    def label(text, x, y, ang=0):
        w(f'  (label "{text}" (at {x:.2f} {y:.2f} {ang}) (effects (font (size 1.27 1.27))))')

    # Place schematic blocks cleanly on A4 (297 x 210 mm)
    # 1. Power Block (Left: x=30..105, y=55)
    place_sym("JST_PH_2P", "J_BAT", "LiPo_3.7V_500mAh", 30.48, 55.88, "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical")
    place_sym("TP4056_Module", "U4", "TP4056_USB-C", 63.50, 55.88, "Module:TP4056_4Pin_THT")
    place_sym("SW_SPDT", "SW_PWR", "Slide_Switch", 93.98, 53.34, "Button_Switch_THT:SW_Slide_SPDT_Straight_2.54mm")
    place_sym("Diode_1N5819", "D1", "1N5819", 114.30, 53.34, "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal")

    # 2. MCU Core (Center: x=145, y=105)
    place_sym("ESP32_C3_SuperMini", "U1", "ESP32-C3_SuperMini", 147.32, 106.68, "Module:ESP32_C3_SuperMini_2x8_P2.54mm")

    # 3. Sensors (Right-Top: MPU6050 & MAX30102)
    place_sym("GY521_MPU6050", "U2", "GY-521_MPU6050", 223.52, 60.96, "Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical")
    place_sym("MAX30102_HW641", "U3", "MAX30102_HW641_Bottom", 223.52, 114.30, "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical")

    # 4. Buzzer & 30s Cancel Button (Right-Bottom)
    place_sym("MH_FMD_Buzzer", "BZ1", "MH-FMD_ActiveLow", 223.52, 152.40, "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical")
    place_sym("SW_Tactile_6x6", "SW_CANCEL", "Cancel_30s_6x6mm", 190.50, 165.10, "Button_Switch_THT:SW_PUSH_6mm")

    # 5. Pull-ups & Decoupling Caps (Bottom-Left)
    place_sym("R_THT", "R1", "4.7k", 45.72, 127.00, "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal")
    place_sym("R_THT", "R2", "4.7k", 45.72, 142.24, "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal")
    place_sym("C_THT", "C1", "100nF", 86.36, 127.00, "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm")
    place_sym("C_THT", "C2", "100nF", 86.36, 142.24, "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm")
    place_sym("C_THT", "C3", "100nF_Debounce", 86.36, 157.48, "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm")

    # Net Labels & Short Connecting Wires for clean schematic readability
    # Power chain
    wire(39.37, 54.61, 52.07, 54.61); label("VBAT+", 45.72, 54.61)
    wire(39.37, 57.15, 52.07, 57.15); label("GND", 45.72, 57.15)
    wire(74.93, 54.61, 86.36, 54.61); label("VOUT_BAT", 80.01, 54.61)
    wire(74.93, 57.15, 81.28, 57.15); label("GND", 78.74, 57.15)
    wire(101.60, 52.07, 106.68, 52.07); label("VSW_BAT", 104.14, 52.07)
    wire(121.92, 52.07, 129.54, 52.07); label("+5V_IN", 125.73, 52.07)

    # MCU U1 Labels (Left side: GPIO8_SDA, GPIO9_SCL; Right side: +5V_IN, GND, +3V3, BTN_CANCEL, BUZZER_IO)
    label("I2C_SDA", 127.00, 105.41)
    label("I2C_SCL", 127.00, 107.95)
    label("+5V_IN", 165.10, 97.79)
    label("GND", 165.10, 100.33)
    label("+3V3", 165.10, 102.87)
    label("BTN_CANCEL", 165.10, 105.41)
    label("BUZZER_IO", 165.10, 107.95)

    # MPU6050 U2 Labels
    label("+3V3", 208.28, 52.07)
    label("GND", 208.28, 54.61)
    label("I2C_SCL", 208.28, 57.15)
    label("I2C_SDA", 208.28, 59.69)

    # MAX30102 U3 Labels
    label("+3V3", 208.28, 109.22)
    label("GND", 208.28, 111.76)
    label("I2C_SCL", 208.28, 114.30)
    label("I2C_SDA", 208.28, 116.84)

    # Buzzer BZ1 Labels
    label("GND", 209.55, 149.86)
    label("BUZZER_IO", 209.55, 152.40)
    label("+3V3", 209.55, 154.94)

    # Cancel Button SW_CANCEL Labels
    label("BTN_CANCEL", 180.34, 163.83)
    label("GND", 198.12, 163.83)

    # Pull-ups & Caps Labels
    label("+3V3", 38.10, 127.00); label("I2C_SDA", 53.34, 127.00)
    label("+3V3", 38.10, 142.24); label("I2C_SCL", 53.34, 142.24)
    label("+3V3", 78.74, 127.00); label("GND", 93.98, 127.00)
    label("+3V3", 78.74, 142.24); label("GND", 93.98, 142.24)
    label("BTN_CANCEL", 78.74, 157.48); label("GND", 93.98, 157.48)

    w(')')
    return "\n".join(lines) + "\n"


def generate_1layer_pcb():
    """
    Generate a 100% genuine 1-LAYER (Single-Sided B.Cu) KiCad 8 PCB:
      - Board size: 58.0mm x 42.0mm (origin at x=100, y=100 -> x: 100..158, y: 100..142)
      - Copper layers: B.Cu ONLY (0 vias, 0 F.Cu traces!)
      - Min track width: 0.40mm (signal), 0.80mm (power)
      - Min drill: 0.90mm (all THT pads), 2.20mm (M2 mounting holes)
      - MAX30102 HW-641 placed on B.Cu side (optical window facing wrist)
    """
    lines = []
    w = lines.append

    OX, OY = 100.0, 100.0
    BW, BH = 58.0, 42.0
    R_CORNER = 3.0

    nets = [
        (0, ""),
        (1, "GND"),
        (2, "+3V3"),
        (3, "+5V_IN"),
        (4, "VBAT+"),
        (5, "VOUT_BAT"),
        (6, "VSW_BAT"),
        (7, "I2C_SDA"),
        (8, "I2C_SCL"),
        (9, "BUZZER_IO"),
        (10, "BTN_CANCEL"),
    ]
    net_map = {name: num for num, name in nets}

    w('(kicad_pcb')
    w('  (version 20240108)')
    w('  (generator "fallguard_1layer_pcb_gen")')
    w('  (generator_version "2.0")')
    w('  (general (thickness 1.6) (legacy_teardrops no))')
    w('  (paper "A4")')
    w('  (title_block')
    w('    (title "FallGuard C3 - 1-Layer Wearable PCB (58x42mm)")')
    w('    (date "2026-12-22")')
    w('    (rev "2.0-1L")')
    w('    (company "HUST IT4735 - Student Project")')
    w('  )')

    # Layers: KiCad requires both F.Cu (0) and B.Cu (31) declared in stackup (minimum 2 copper layers).
    # For 1-layer manufacturing, F.Cu is kept 100% empty and all tracks/zones live strictly on B.Cu.
    w('  (layers')
    w('    (0 "F.Cu" signal)')
    w('    (31 "B.Cu" signal)')
    w('    (36 "B.SilkS" user "B.Silkscreen")')
    w('    (37 "F.SilkS" user "F.Silkscreen")')
    w('    (38 "B.Mask" user)')
    w('    (39 "F.Mask" user)')
    w('    (44 "Edge.Cuts" user)')
    w('    (46 "B.CrtYd" user "B.Courtyard")')
    w('    (47 "F.CrtYd" user "F.Courtyard")')
    w('    (48 "B.Fab" user)')
    w('    (49 "F.Fab" user)')
    w('  )')

    w('  (setup')
    w('    (pad_to_mask_clearance 0.05)')
    w('    (allow_soldermask_bridges_in_footprints no)')
    w('    (pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000))')
    w('  )')

    for num, name in nets:
        w(f'  (net {num} "{name}")')

    # Board outline with 3mm rounded corners on Edge.Cuts
    x0, y0, x1, y1, r = OX, OY, OX + BW, OY + BH, R_CORNER
    w(f'  (gr_line (start {x0 + r:.2f} {y0:.2f}) (end {x1 - r:.2f} {y0:.2f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))')
    w(f'  (gr_line (start {x1:.2f} {y0 + r:.2f}) (end {x1:.2f} {y1 - r:.2f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))')
    w(f'  (gr_line (start {x1 - r:.2f} {y1:.2f}) (end {x0 + r:.2f} {y1:.2f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))')
    w(f'  (gr_line (start {x0:.2f} {y1 - r:.2f}) (end {x0:.2f} {y0 + r:.2f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))')
    # Corner arcs
    d = r * (1.0 - 1.0 / math.sqrt(2.0))
    w(f'  (gr_arc (start {x0:.2f} {y0 + r:.2f}) (mid {x0 + d:.2f} {y0 + d:.2f}) (end {x0 + r:.2f} {y0:.2f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))')
    w(f'  (gr_arc (start {x1 - r:.2f} {y0:.2f}) (mid {x1 - d:.2f} {y0 + d:.2f}) (end {x1:.2f} {y0 + r:.2f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))')
    w(f'  (gr_arc (start {x1:.2f} {y1 - r:.2f}) (mid {x1 - d:.2f} {y1 - d:.2f}) (end {x1 - r:.2f} {y1:.2f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))')
    w(f'  (gr_arc (start {x0 + r:.2f} {y1:.2f}) (mid {x0 + d:.2f} {y1 - d:.2f}) (end {x0:.2f} {y1 - r:.2f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))')

    # Silkscreen Board Title (cleanly centered between top M2 holes)
    w(f'  (gr_text "FallGuard C3 v2.0 (1-Layer)" (at {OX + 29.0:.2f} {OY + 2.6:.2f} 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 1.1 1.1) (thickness 0.18))))')
    w(f'  (gr_text "MAX30102 WRIST SIDE" (at {OX + 29.0:.2f} {OY + 39.8:.2f} 0) (layer "B.SilkS") (uuid "{uid()}") (effects (font (size 1.0 1.0) (thickness 0.16)) (justify mirror)))')

    # Helper to add THT footprint with explicit, tidy silkscreen Reference placement
    pad_coords = {}  # (ref, pin) -> (abs_x, abs_y)

    def add_footprint(ref, val, fp_name, fx, fy, pads, outline_rect=None, silk_layer="F.SilkS", ref_pos=(0.0, -2.4, 0), extra_text=None):
        rx, ry, rang = ref_pos
        is_bot = (silk_layer == "B.SilkS")
        mirror_str = " (justify mirror)" if is_bot else ""
        w(f'  (footprint "{fp_name}" (layer "B.Cu") (uuid "{uid()}")')
        w(f'    (at {fx:.3f} {fy:.3f})')
        w(f'    (property "Reference" "{ref}" (at {rx:.2f} {ry:.2f} {rang}) (layer "{silk_layer}") (uuid "{uid()}") (effects (font (size 0.95 0.95) (thickness 0.16)){mirror_str}))')
        w(f'    (property "Value" "{val}" (at {rx:.2f} {ry + 1.8:.2f} {rang}) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.8 0.8) (thickness 0.14)) hide))')
        if outline_rect:
            rx0, ry0, rx1, ry1 = outline_rect
            w(f'    (fp_rect (start {rx0:.2f} {ry0:.2f}) (end {rx1:.2f} {ry1:.2f}) (stroke (width 0.15) (type solid)) (fill none) (layer "{silk_layer}") (uuid "{uid()}"))')
        if extra_text:
            for item in extra_text:
                txt, tx, ty = item[0], item[1], item[2]
                tang = item[3] if len(item) > 3 else 0
                w(f'    (fp_text user "{txt}" (at {tx:.2f} {ty:.2f} {tang}) (layer "{silk_layer}") (uuid "{uid()}") (effects (font (size 0.85 0.85) (thickness 0.15)){mirror_str}))')
        for pnum, px, py, drill, size, net_name in pads:
            n_id = net_map.get(net_name, 0)
            shape = "rect" if pnum == "1" else "circle"
            w(f'    (pad "{pnum}" thru_hole {shape} (at {px:.3f} {py:.3f}) (size {size:.2f} {size:.2f}) (drill {drill:.2f}) (layers "*.Cu" "*.Mask") (net {n_id} "{net_name}") (uuid "{uid()}"))')
            pad_coords[(ref, pnum)] = (fx + px, fy + py)
        w('  )')

    # 4x M2 Mounting Holes (2.2mm drill)
    for idx, (mx, my) in enumerate([(OX + 3.5, OY + 3.5), (OX + BW - 3.5, OY + 3.5), (OX + 3.5, OY + BH - 3.5), (OX + BW - 3.5, OY + BH - 3.5)], 1):
        w(f'  (footprint "MountingHole:MountingHole_2.2mm_M2" (layer "B.Cu") (uuid "{uid()}") (at {mx:.2f} {my:.2f})')
        w(f'    (pad "" np_thru_hole circle (at 0 0) (size 2.2 2.2) (drill 2.2) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))')
        w('  )')

    # 1. U1: ESP32-C3 SuperMini (Center-Left, x=OX+20, y=OY+10, 2x8 pins, 15.24mm row spacing)
    u1_x, u1_y = OX + 19.0, OY + 9.0
    u1_pads = [
        # Left column (x=0): GPIO5, 6, 7, 8(SDA), 9(SCL), 10, 20, 21
        ("1",  0.0, 0 * 2.54, 1.0, 1.8, ""),
        ("2",  0.0, 1 * 2.54, 1.0, 1.8, ""),
        ("3",  0.0, 2 * 2.54, 1.0, 1.8, ""),
        ("4",  0.0, 3 * 2.54, 1.0, 1.8, "I2C_SDA"),
        ("5",  0.0, 4 * 2.54, 1.0, 1.8, "I2C_SCL"),
        ("6",  0.0, 5 * 2.54, 1.0, 1.8, ""),
        ("7",  0.0, 6 * 2.54, 1.0, 1.8, ""),
        ("8",  0.0, 7 * 2.54, 1.0, 1.8, ""),
        # Right column (x=15.24): 5V, GND, 3V3, GPIO4(BTN), GPIO3(BZ), GPIO2, GPIO1, GPIO0
        ("9",  15.24, 0 * 2.54, 1.0, 1.8, "+5V_IN"),
        ("10", 15.24, 1 * 2.54, 1.0, 1.8, "GND"),
        ("11", 15.24, 2 * 2.54, 1.0, 1.8, "+3V3"),
        ("12", 15.24, 3 * 2.54, 1.0, 1.8, "BTN_CANCEL"),
        ("13", 15.24, 4 * 2.54, 1.0, 1.8, "BUZZER_IO"),
        ("14", 15.24, 5 * 2.54, 1.0, 1.8, ""),
        ("15", 15.24, 6 * 2.54, 1.0, 1.8, ""),
        ("16", 15.24, 7 * 2.54, 1.0, 1.8, ""),
    ]
    add_footprint(
        "U1", "ESP32-C3_SuperMini", "Module:ESP32_C3_SuperMini_2x8_P2.54mm",
        u1_x, u1_y, u1_pads,
        outline_rect=(-1.4, -2.4, 16.64, 20.18),
        ref_pos=(7.62, 7.0, 0),
        extra_text=[("ESP32-C3", 7.62, 9.6, 0), ("USB-C", 7.62, -1.2, 0), ("ANT", 7.62, 18.8, 0)]
    )

    # 2. U2: GY-521 MPU6050 (Left of U1, 8-pin vertical header at x=OX+11.5, y=OY+9.0)
    # Pin order matches user's photo: VCC, GND, SCL, SDA, XDA, XCL, AD0, INT
    u2_x, u2_y = OX + 12.0, OY + 9.0
    u2_pads = [
        ("1", 0.0, 0 * 2.54, 1.0, 1.8, "+3V3"),
        ("2", 0.0, 1 * 2.54, 1.0, 1.8, "GND"),
        ("3", 0.0, 2 * 2.54, 1.0, 1.8, "I2C_SCL"),
        ("4", 0.0, 3 * 2.54, 1.0, 1.8, "I2C_SDA"),
        ("5", 0.0, 4 * 2.54, 1.0, 1.8, ""),
        ("6", 0.0, 5 * 2.54, 1.0, 1.8, ""),
        ("7", 0.0, 6 * 2.54, 1.0, 1.8, ""),
        ("8", 0.0, 7 * 2.54, 1.0, 1.8, ""),
    ]
    add_footprint(
        "U2", "GY-521_MPU6050", "Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical",
        u2_x, u2_y, u2_pads,
        outline_rect=(-8.0, -1.5, 1.5, 19.3),
        ref_pos=(-5.2, 4.5, 90),
        extra_text=[("MPU6050", -5.2, 12.0, 90)]
    )

    # 3. U3: MAX30102 HW-641 V0.0.0 (Bottom side of PCB, optical sensor facing wrist!)
    # 5-pin header matches user's photo: VIN, GND, SCL, SDA, INT
    u3_x, u3_y = OX + 43.0, OY + 22.0
    u3_pads = [
        ("1", 0.0, 0 * 2.54, 1.0, 1.8, "+3V3"),
        ("2", 0.0, 1 * 2.54, 1.0, 1.8, "GND"),
        ("3", 0.0, 2 * 2.54, 1.0, 1.8, "I2C_SCL"),
        ("4", 0.0, 3 * 2.54, 1.0, 1.8, "I2C_SDA"),
        ("5", 0.0, 4 * 2.54, 1.0, 1.8, ""),
    ]
    add_footprint(
        "U3", "MAX30102_HW641", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical",
        u3_x, u3_y, u3_pads,
        outline_rect=(-1.5, -1.8, 12.5, 12.0),
        silk_layer="B.SilkS",
        ref_pos=(6.5, 3.8, 0),
        extra_text=[("MAX30102", 6.5, 6.4, 0)]
    )

    # 4. BZ1: MH-FMD Active-Low Buzzer (3-pin: GND, I/O, VCC)
    bz_x, bz_y = OX + 43.0, OY + 11.5
    bz_pads = [
        ("1", 0.0, 0 * 2.54, 1.0, 1.8, "GND"),
        ("2", 0.0, 1 * 2.54, 1.0, 1.8, "BUZZER_IO"),
        ("3", 0.0, 2 * 2.54, 1.0, 1.8, "+3V3"),
    ]
    add_footprint(
        "BZ1", "MH-FMD_Buzzer", "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
        bz_x, bz_y, bz_pads,
        outline_rect=(-1.5, -1.5, 11.5, 6.6),
        ref_pos=(6.2, 1.4, 0),
        extra_text=[("BUZZER", 6.2, 3.8, 0)]
    )

    # 5. SW_CANCEL: 6x6mm 4-pin THT Tactile Button (GPIO4 -> GND)
    sw_c_x, sw_c_y = OX + 49.5, OY + 28.0
    sw_c_pads = [
        ("1", 0.0, 0.0, 1.0, 1.8, "BTN_CANCEL"),
        ("2", 6.5, 0.0, 1.0, 1.8, "BTN_CANCEL"),
        ("3", 0.0, 4.5, 1.0, 1.8, "GND"),
        ("4", 6.5, 4.5, 1.0, 1.8, "GND"),
    ]
    add_footprint(
        "SW_CANCEL", "Cancel_30s", "Button_Switch_THT:SW_PUSH_6mm",
        sw_c_x - 3.25, sw_c_y - 2.25, sw_c_pads,
        outline_rect=(0.25, -0.75, 6.25, 5.25),
        ref_pos=(3.25, 7.0, 0),
        extra_text=[("CANCEL", 3.25, 2.25, 0)]
    )

    # 6. Power Section (Bottom-Left): J_BAT, U4 (TP4056), SW_PWR, D1 (1N5819)
    jbat_x, jbat_y = OX + 7.5, OY + 35.0
    add_footprint(
        "J_BAT", "LiPo_3.7V", "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical",
        jbat_x, jbat_y,
        [("1", 0.0, 0.0, 0.9, 1.7, "VBAT+"), ("2", 2.0, 0.0, 0.9, 1.7, "GND")],
        outline_rect=(-1.5, -2.0, 3.5, 2.5),
        ref_pos=(1.0, -3.2, 0)
    )

    u4_x, u4_y = OX + 15.0, OY + 35.0
    add_footprint(
        "U4", "TP4056_Module", "Module:TP4056_4Pin_THT",
        u4_x, u4_y,
        [
            ("1", 0.0, 0.0, 1.0, 1.8, "VBAT+"),
            ("2", 2.54, 0.0, 1.0, 1.8, "GND"),
            ("3", 5.08, 0.0, 1.0, 1.8, "VOUT_BAT"),
            ("4", 7.62, 0.0, 1.0, 1.8, "GND"),
        ],
        outline_rect=(-1.5, -2.0, 9.2, 2.5),
        ref_pos=(3.81, 3.8, 0),
        extra_text=[("TP4056", 3.81, -3.0, 0)]
    )

    sw_p_x, sw_p_y = OX + 27.5, OY + 35.0
    add_footprint(
        "SW_PWR", "PWR_SW", "Button_Switch_THT:SW_Slide_SPDT_Straight_2.54mm",
        sw_p_x, sw_p_y,
        [
            ("1", 0.0, 0.0, 0.9, 1.7, "VOUT_BAT"),
            ("2", 2.54, 0.0, 0.9, 1.7, "VSW_BAT"),
            ("3", 5.08, 0.0, 0.9, 1.7, ""),
        ],
        outline_rect=(-1.2, -1.8, 6.3, 1.8),
        ref_pos=(2.54, 3.8, 0)
    )

    d1_x, d1_y = OX + 36.5, OY + 35.0
    add_footprint(
        "D1", "1N5819", "Diode_THT:D_DO-41_SOD81_P7.62mm_Horizontal",
        d1_x, d1_y,
        [("1", 0.0, 0.0, 0.9, 1.8, "VSW_BAT"), ("2", 7.62, 0.0, 0.9, 1.8, "+5V_IN")],
        outline_rect=(1.2, -1.3, 6.4, 1.3),
        ref_pos=(3.81, 3.8, 0)
    )

    # 7. Passive THT Components: R1, R2 (4.7k I2C pull-ups), C1 (100nF 3V3), C3 (100nF BTN debounce)
    add_footprint(
        "R1", "4.7k", "Resistor_THT:R_Axial_DIN0207_P7.62mm",
        OX + 18.0, OY + 30.5,
        [("1", 0.0, 0.0, 0.9, 1.7, "+3V3"), ("2", 7.62, 0.0, 0.9, 1.7, "I2C_SDA")],
        outline_rect=(1.2, -1.0, 6.4, 1.0),
        ref_pos=(3.81, -2.0, 0)
    )
    add_footprint(
        "R2", "4.7k", "Resistor_THT:R_Axial_DIN0207_P7.62mm",
        OX + 29.0, OY + 30.5,
        [("1", 0.0, 0.0, 0.9, 1.7, "+3V3"), ("2", 7.62, 0.0, 0.9, 1.7, "I2C_SCL")],
        outline_rect=(1.2, -1.0, 6.4, 1.0),
        ref_pos=(3.81, -2.0, 0)
    )
    add_footprint(
        "C1", "100nF", "Capacitor_THT:C_Disc_P2.50mm",
        OX + 38.0, OY + 14.0,
        [("1", 0.0, 0.0, 0.9, 1.7, "+3V3"), ("2", 0.0, 2.54, 0.9, 1.7, "GND")],
        outline_rect=(-1.2, -1.0, 1.2, 3.5),
        ref_pos=(0.0, -2.2, 0)
    )
    add_footprint(
        "C3", "100nF", "Capacitor_THT:C_Disc_P2.50mm",
        OX + 52.0, OY + 19.0,
        [("1", 0.0, 0.0, 0.9, 1.7, "BTN_CANCEL"), ("2", 0.0, 2.54, 0.9, 1.7, "GND")],
        outline_rect=(-1.2, -1.0, 1.2, 3.5),
        ref_pos=(0.0, -2.2, 0)
    )

    # Helper to chamfer 90-degree bends into clean 45-degree diagonal corners
    def chamfer_45(pts, chamfer_mm=1.2):
        if len(pts) < 3:
            return pts
        out = [pts[0]]
        for i in range(1, len(pts) - 1):
            p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
            dx1, dy1 = p1[0] - p0[0], p1[1] - p0[1]
            dx2, dy2 = p2[0] - p1[0], p2[1] - p1[1]
            l1 = math.hypot(dx1, dy1)
            l2 = math.hypot(dx2, dy2)
            if l1 < 1e-4 or l2 < 1e-4:
                continue
            ux1, uy1 = dx1 / l1, dy1 / l1
            ux2, uy2 = dx2 / l2, dy2 / l2
            # Skip collinear segments
            if abs(ux1 * uy2 - uy1 * ux2) < 1e-3:
                continue
            c = min(chamfer_mm, l1 * 0.35, l2 * 0.35)
            out.append((p1[0] - ux1 * c, p1[1] - uy1 * c))
            out.append((p1[0] + ux2 * c, p1[1] + uy2 * c))
        out.append(pts[-1])
        return out

    # Helper to route 100% single-layer B.Cu copper segments with 45-deg corners (ZERO vias, ZERO F.Cu!)
    def route_bcu(net_name, width, pts, chamfer_mm=1.2):
        nid = net_map[net_name]
        c_pts = chamfer_45(pts, chamfer_mm=chamfer_mm)
        for i in range(len(c_pts) - 1):
            (ax, ay), (bx, by) = c_pts[i], c_pts[i + 1]
            if abs(ax - bx) < 1e-4 and abs(ay - by) < 1e-4:
                continue
            w(f'  (segment (start {ax:.3f} {ay:.3f}) (end {bx:.3f} {by:.3f}) (width {width:.2f}) (layer "B.Cu") (net {nid}) (uuid "{uid()}"))')

    # --- POWER TRACKS (0.80mm on B.Cu) ---
    # VBAT+: J_BAT.1 -> U4.1
    route_bcu("VBAT+", 0.80, [pad_coords[("J_BAT", "1")], (OX + 7.5, OY + 37.8), (OX + 15.0, OY + 37.8), pad_coords[("U4", "1")]])
    # VOUT_BAT: U4.3 -> SW_PWR.1
    route_bcu("VOUT_BAT", 0.80, [pad_coords[("U4", "3")], (OX + 20.08, OY + 37.8), (OX + 27.5, OY + 37.8), pad_coords[("SW_PWR", "1")]])
    # VSW_BAT: SW_PWR.2 -> D1.1
    route_bcu("VSW_BAT", 0.80, [pad_coords[("SW_PWR", "2")], (OX + 30.04, OY + 37.8), (OX + 36.5, OY + 37.8), pad_coords[("D1", "1")]])
    # +5V_IN: D1.2 -> U1.9 (5V) routed cleanly around right/top perimeter
    route_bcu("+5V_IN", 0.80, [pad_coords[("D1", "2")], (OX + 55.2, OY + 35.0), (OX + 55.2, OY + 6.0), (u1_x + 15.24, OY + 6.0), pad_coords[("U1", "9")]])

    # +3V3 Bus: U1.11 -> C1.1 -> BZ1.3 -> U3.1, and branch up to U2.1, and down to R1.1/R2.1
    route_bcu("+3V3", 0.80, [pad_coords[("U1", "11")], pad_coords[("C1", "1")], (OX + 40.5, OY + 14.0), (OX + 40.5, OY + 16.58), pad_coords[("BZ1", "3")]])
    route_bcu("+3V3", 0.80, [pad_coords[("BZ1", "3")], (OX + 43.0, OY + 19.5), pad_coords[("U3", "1")]])
    route_bcu("+3V3", 0.80, [pad_coords[("U1", "11")], (u1_x + 13.0, OY + 14.08), (u1_x + 13.0, OY + 6.5), (u2_x, OY + 6.5), pad_coords[("U2", "1")]])
    route_bcu("+3V3", 0.80, [pad_coords[("R1", "1")], (OX + 18.0, OY + 32.5), (OX + 29.0, OY + 32.5), pad_coords[("R2", "1")]])

    # --- SIGNAL TRACKS (0.40mm on B.Cu) ---
    # I2C_SDA: U1.4 -> U2.4 & R1.2 & U3.4
    route_bcu("I2C_SDA", 0.40, [pad_coords[("U1", "4")], pad_coords[("U2", "4")]])
    route_bcu("I2C_SDA", 0.40, [pad_coords[("U1", "4")], (u1_x + 3.0, OY + 16.62), (u1_x + 3.0, OY + 28.5), (OX + 25.62, OY + 28.5), pad_coords[("R1", "2")]])
    route_bcu("I2C_SDA", 0.40, [pad_coords[("R1", "2")], (OX + 25.62, OY + 29.62), (OX + 43.0, OY + 29.62), pad_coords[("U3", "4")]])

    # I2C_SCL: U1.5 -> U2.3 & R2.2 & U3.3
    route_bcu("I2C_SCL", 0.40, [pad_coords[("U1", "5")], (u1_x - 3.5, OY + 19.16), (u1_x - 3.5, OY + 14.08), pad_coords[("U2", "3")]])
    route_bcu("I2C_SCL", 0.40, [pad_coords[("U1", "5")], (u1_x + 6.0, OY + 19.16), (u1_x + 6.0, OY + 27.0), (OX + 36.62, OY + 27.0), pad_coords[("R2", "2")]])
    route_bcu("I2C_SCL", 0.40, [pad_coords[("R2", "2")], (OX + 39.5, OY + 27.08), pad_coords[("U3", "3")]])

    # BUZZER_IO: U1.13 -> BZ1.2
    route_bcu("BUZZER_IO", 0.40, [pad_coords[("U1", "13")], (OX + 39.2, OY + 19.16), (OX + 39.2, OY + 14.04), pad_coords[("BZ1", "2")]])

    # BTN_CANCEL: U1.12 -> SW_CANCEL.1 & C3.1
    route_bcu("BTN_CANCEL", 0.40, [pad_coords[("U1", "12")], (OX + 36.8, OY + 16.62), (OX + 36.8, OY + 23.0), (OX + 46.25, OY + 23.0), pad_coords[("SW_CANCEL", "1")]])
    route_bcu("BTN_CANCEL", 0.40, [pad_coords[("SW_CANCEL", "2")], pad_coords[("C3", "1")]])

    # GND Copper Pour Zone on B.Cu (connects all GND pads cleanly on 1-layer board)
    w(f'  (zone (net 1) (net_name "GND") (layer "B.Cu") (uuid "{uid()}")')
    w('    (hatch edge 0.5)')
    w('    (connect_pads (clearance 0.35))')
    w('    (min_thickness 0.25)')
    w('    (fill yes (thermal_gap 0.35) (thermal_bridge_width 0.5))')
    w(f'    (polygon (pts (xy {x0 + 1.0:.2f} {y0 + 1.0:.2f}) (xy {x1 - 1.0:.2f} {y0 + 1.0:.2f}) (xy {x1 - 1.0:.2f} {y1 - 1.0:.2f}) (xy {x0 + 1.0:.2f} {y1 - 1.0:.2f})))')
    w('  )')

    w(')')
    return "\n".join(lines) + "\n"


def main():
    sch = generate_schematic()
    pcb = generate_1layer_pcb()

    # Validate balanced parentheses
    assert sch.count("(") == sch.count(")"), "Unbalanced parens in schematic!"
    assert pcb.count("(") == pcb.count(")"), "Unbalanced parens in PCB!"
    assert "(via " not in pcb, "1-layer PCB must have ZERO vias!"
    assert '(segment ' in pcb and '(layer "F.Cu")' not in pcb, "1-layer PCB must have ZERO F.Cu tracks!"

    sch_path = os.path.join(OUT_DIR, "FallGuard_C3.kicad_sch")
    pcb_path = os.path.join(OUT_DIR, "FallGuard_C3.kicad_pcb")
    with open(sch_path, "w", encoding="utf-8") as f:
        f.write(sch)
    with open(pcb_path, "w", encoding="utf-8") as f:
        f.write(pcb)

    print(f"Generated 1-Layer KiCad 8 Schematic: {sch_path} ({len(sch)} bytes)")
    print(f"Generated 1-Layer KiCad 8 PCB:       {pcb_path} ({len(pcb)} bytes)")
    print("Verification: 0 vias, 0 F.Cu tracks, balanced S-expressions PASS!")


if __name__ == "__main__":
    main()
