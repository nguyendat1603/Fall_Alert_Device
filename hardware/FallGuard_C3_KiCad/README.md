# FallGuard C3 — Thiết kế Phần cứng KiCad 8 (Đeo cổ tay)

Thư mục này chứa toàn bộ thiết kế phần cứng chuẩn **KiCad 8** (Project, Schematic, PCB 2 lớp) cho thiết bị đeo cổ tay phát hiện té ngã và giám sát sức khỏe **FallGuard C3** sử dụng **ESP32-C3 SuperMini**.

## 1. Danh sách file trong thư mục

| File | Mô tả |
| :--- | :--- |
| `FallGuard_C3.kicad_pro` | File dự án KiCad 8 (bao gồm Net Classes: `Default` 0.25mm & `Power` 0.5mm). |
| `FallGuard_C3.kicad_sch` | Sơ đồ nguyên lý (Schematic) đầy đủ ký hiệu, dây nối, nhãn net (`I2C_SDA`, `I2C_SCL`, `BUZZER_SIG`, `BTN_CANCEL`, `VBAT_RAW`, `VBAT_PROT`, `V_SYS`, `+3V3`, `GND`) và `PWR_FLAG`. |
| `FallGuard_C3.kicad_pcb` | Mạch in PCB 2 lớp (`F.Cu` / `B.Cu`), kích thước gọn **44mm × 34mm**, bo góc 3mm, 4 lỗ bắt vít M2, đã đi dây đồng, via, phủ đồng `GND` lớp đáy và in lụa (`F.SilkS`). |
| `generate_kicad.py` | Script Python 3 sinh tự động và kiểm tra cú pháp S-expression/JSON cho các file KiCad 8. |

---

## 2. Đề xuất Pin & Kiến trúc Nguồn (Đeo cổ tay)

- **Pin LiPo khuyến nghị**: **LiPo 3.7V 500mAh – 600mAh** mã kích thước **503035** (5×30×35mm) hoặc **602535** (6×25×35mm), lắp vừa gọn mặt dưới bo mạch 44×34mm, cho thời gian hoạt động liên tục từ 12–24 giờ tùy chu kỳ gửi Wi-Fi/MQTT.
- **Mạch sạc & bảo vệ**: Module **TP4056 USB-C có mạch bảo vệ** (IC DW01A + MOSFET FS8205A, chống sạc quá áp 4.2V, xả cạn < 2.5V và quá dòng).
- **Đầu nối pin**: Jack **JST-PH 2.0mm 2 chân (`J1`)** giúp tháo lắp pin an toàn, tránh ngược cực.
- **Công tắc nguồn**: Công tắc gạt **SPDT (`SW1` — `SW_PWR`)** đặt trên đường `OUT+` từ TP4056 sang chân `5V/VBUS` của ESP32-C3 SuperMini.
- **Ổn áp 3.3V**: IC LDO **ME6211** tích hợp sẵn trên ESP32-C3 SuperMini có điện áp rơi thấp (LDO dropout ~100–200mV), hạ áp trực tiếp từ 3.7V–4.2V (pin LiPo) hoặc 5V (USB) xuống **3.3V ổn định** tại chân `3V3` để cấp cho MPU6050, MAX30102 và còi báo động.

```
[LiPo 3.7V 500mAh] -> (J1: JST-PH 2P) -> [TP4056 B+/B-] -> [TP4056 OUT+/OUT-]
                                                                 │
                                                          (SW1: SW_PWR)
                                                                 │
                                                [ESP32-C3 SuperMini 5V/VBUS]
                                                                 │ (ME6211 LDO)
                                             +3V3 -> MPU6050, MAX30102, Buzzer
```

---

## 3. Bảng nối chân đầy đủ (Full Pinout — Khớp 100% Firmware)

| Chân ESP32-C3 SuperMini | Tên Net | Linh kiện kết nối | Chân linh kiện | Ghi chú kỹ thuật |
| :--- | :--- | :--- | :--- | :--- |
| **GPIO 8** | `I2C_SDA` | `U2` (MPU6050), `U3` (MAX30102), `R1` | `SDA` (U2.4, U3.3), `R1.2` | Bus I2C dùng chung, điện trở kéo lên `R1` = 4.7kΩ lên `+3V3`. |
| **GPIO 9** | `I2C_SCL` | `U2` (MPU6050), `U3` (MAX30102), `R2` | `SCL` (U2.3, U3.2), `R2.2` | Bus I2C dùng chung, điện trở kéo lên `R2` = 4.7kΩ lên `+3V3`. |
| **GPIO 3** | `BUZZER_SIG` | `BZ1` (Module còi 3 chân PNP) | `SIG / I/O` (BZ1.2) | **Active-Low** (mức LOW kích còi kêu). |
| **GPIO 4** | `BTN_CANCEL` | `SW2` (Nút hủy cảnh báo giả), `C4` | `SW2.1`, `C4.1` | Kéo về `GND` khi nhấn (dùng nội trở kéo lên `INPUT_PULLUP` + tụ chống dội `C4` = 100nF). Cửa sổ hủy 30 giây. |
| **5V / VBUS** | `V_SYS` | `SW1` (Công tắc gạt nguồn) | `COM` (SW1.2) | Nhận nguồn từ `TP4056 OUT+` qua công tắc `SW1`. |
| **3V3** | `+3V3` | `U2`, `U3`, `BZ1`, `R1`, `R2`, `C1`, `C2`, `C3` | `VCC / VIN` | Nguồn 3.3V từ LDO ME6211 trên ESP32-C3 SuperMini. |
| **GND** | `GND` | Tất cả module, `U2.AD0`, `SW2.2`, `C1–C4` | `GND` | Nối chung mass (phủ đồng `B.Cu`). Chân `AD0` của MPU6050 nối `GND` để cố định địa chỉ I2C **`0x68`**. |

> **Địa chỉ I2C cố định**:
> - **MPU6050 (GY-521)**: `0x68` (`AD0` nối `GND`)
> - **MAX30102**: `0x57`

---

## 4. Bảng linh kiện (BOM — Bill of Materials)

| Ký hiệu (Ref) | Tên linh kiện / Module | Giá trị / Quy cách | Footprint / Kiểu chân | SL | Ghi chú |
| :--- | :--- | :--- | :--- | :---: | :--- |
| `U1` | Vi điều khiển ESP32-C3 SuperMini | ESP32-C3 (Wi-Fi + BLE) | Header 2×8 pin, 2.54mm | 1 | Tích hợp LDO ME6211 & USB-C |
| `U2` | Cảm biến gia tốc / con quay MPU6050 | Module GY-521 (I2C 0x68) | Header 1×8 pin, 2.54mm | 1 | Phát hiện té ngã |
| `U3` | Cảm biến nhịp tim & SpO2 MAX30102 | Module MAX30102 (I2C 0x57) | Header 1×5 pin, 2.54mm | 1 | Đặt sát cạnh dưới để áp sát da/ngón tay |
| `U4` | Mạch sạc pin LiPo TP4056 USB-C | TP4056 + DW01A + FS8205A | Module 6 pad (IN/B/OUT) | 1 | Loại có mạch bảo vệ pin |
| `BZ1` | Module còi chíp 3 chân PNP | Active-Low 3.3V–5V | Header 1×3 pin, 2.54mm | 1 | Kích mức LOW từ GPIO 3 |
| `J1` | Jack cắm pin LiPo JST-PH 2P | 2.0mm pitch, 2 chân | `JST_PH_S2B-PH-K_1x02` | 1 | Kết nối pin LiPo 3.7V 500mAh–600mAh |
| `SW1` | Công tắc gạt nguồn (Slide Switch) | SPDT 3 chân, 2.54mm | `SW_Slide_1P2T` | 1 | Bật/tắt nguồn toàn hệ thống |
| `SW2` | Nút nhấn hủy cảnh báo giả | Tactile Push Button 6×6mm | `SW_PUSH_6mm` | 1 | Nối GPIO 4 xuống GND |
| `R1, R2` | Điện trở kéo lên I2C | 4.7kΩ ±5% | SMD 0805 | 2 | Kéo lên `+3V3` cho SDA & SCL |
| `C1, C2, C3` | Tụ lọc nguồn (Decoupling) | 100nF (0.1µF) 16V X7R | SMD 0805 | 3 | Lọc nhiễu sát nguồn MPU6050, MAX30102, ESP32 |
| `C4` | Tụ chống dội phần cứng (Debounce) | 100nF (0.1µF) 16V X7R | SMD 0805 | 1 | Mắc song song nút nhấn `SW2` |
| `BAT1` | Pin LiPo 3.7V (rời) | 500mAh–600mAh (503035 / 602535) | Đầu cắm JST-PH 2.0mm | 1 | Có sẵn mạch bảo vệ PCM càng tốt |
| `H1–H4` | Lỗ bắt vít vỏ đồng hồ | M2 (lỗ khoan 2.2mm) | `MountingHole_2.2mm_M2` | 4 | Tại 4 góc bo mạch |

---

## 5. Hướng dẫn sử dụng

1. Cài đặt **KiCad 8.x** và mở trực tiếp file `FallGuard_C3.kicad_pro`.
2. Trong PCB Editor (`FallGuard_C3.kicad_pcb`), nhấn phím **`B`** để tự động đổ lớp đồng `GND` (`B.Cu` zone fill) trước khi xuất Gerber.
3. Nếu cần tái tạo lại toàn bộ file từ mã nguồn Python:
   ```bash
   python generate_kicad.py
   ```
