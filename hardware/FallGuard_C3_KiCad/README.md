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
| **GPIO 3** | `B