# Nghiên Cứu Thuật Toán Phát Hiện Té Ngã Đeo Cổ Tay (Wrist-Worn Fall Detection) & Nâng Cấp Hệ Thống Hybrid 4 Pha

Tài liệu này tổng hợp kết quả nghiên cứu từ các bộ dữ liệu thực tế và công trình khoa học chuẩn quốc tế về phát hiện té ngã đeo cổ tay sử dụng cảm biến IMU 6 trục (MPU6050: Gia tốc kế + Con quay hồi chuyển), đối chiếu với bộ dữ liệu hiện tại (`wearable_dataset`), và đề xuất kiến trúc **Thuật toán Hybrid 4 Pha** triển khai trên ESP32-C3 SuperMini (`ESP32_Supermini/Esp32_C3_SuperMini/src/main.cpp`).

---

## 1. Tổng Quan Tài Liệu Khoa Học & Ngưỡng Động Học (Kinematics)

Các nghiên cứu nền tảng về phát hiện té ngã dựa trên ngưỡng (threshold-based) và đa pha (multi-phase) chỉ ra rằng một cú ngã thật ở người không chỉ là một đỉnh gia tốc đơn lẻ, mà là một chuỗi động học 4 pha liên tiếp:

### 1.1. Mô hình đa pha của Kangas et al. (Accelerometer-Based)
Maarit Kangas và cộng sự chia quá trình té ngã thành các pha nối tiếp theo thời gian:
1. **Pha Rơi tự do / Mất thăng bằng (Free-Fall / Pre-Impact Dip):**
   - Khi cơ thể mất thăng bằng và bắt đầu rơi, tổng hợp lực gia tốc $SMV = \sqrt{a_x^2 + a_y^2 + a_z^2}$ giảm mạnh xuống dưới mức trọng lực tĩnh ($1g \approx 9.81\text{ m/s}^2$).
   - Ngưỡng kinh điển: **$SMV_{min} < 0.6g\text{ – }0.65g$** ($\approx 5.9\text{ – }6.4\text{ m/s}^2$). Với cổ tay (có chuyển động vung tay trước khi chống), ngưỡng an toàn thường dùng là **$< 7.0\text{ m/s}^2$** ($\approx 0.71g$).
2. **Pha Va chạm (Impact):**
   - Khi cơ thể hoặc cổ tay chạm đất, xuất hiện xung lực gia tốc đột ngột.
   - Ở vùng eo/thân (Kangas et al.): $1.5g\text{ – }2.0g$.
   - Ở cổ tay (do biên độ vung tay lớn hơn): cần ngưỡng cao hơn, chuẩn thực nghiệm là **$> 2.5g$ ($\approx 24.5\text{ m/s}^2$)** cho va chạm tiêu chuẩn và **$> 2.85g\text{ – }3.0g$ ($\approx 28.0\text{ m/s}^2$)** cho va chạm mạnh.
3. **Pha Bất động & Thay đổi Tư thế sau ngã (Post-Fall Stillness & Orientation):**
   - Sau đỉnh va chạm $1\text{ – }2$ giây, gia tốc thẳng đứng (sau lọc thông thấp) giảm xuống $\le 0.5g$ (tư thế nằm ngang) và độ biến thiên vận động/góc quay giảm về mức tĩnh, phân biệt ngã thật với việc vung tay, vỗ tay, hoặc ngã giả rồi đứng dậy ngay.

### 1.2. Ngưỡng Con Quay Hồi Chuyển của Bourke et al. (Gyroscope-Based)
Alan K. Bourke & G.M. Lyons (*Medical Engineering & Physics*, 2008) chứng minh việc kết hợp con quay hồi chuyển giúp loại bỏ phần lớn báo động giả từ gia tốc kế:
- **Vận tốc góc tổng hợp (Resultant Angular Velocity):**
  $$\omega_{mag} = \sqrt{g_x^2 + g_y^2 + g_z^2}$$
  Ngưỡng chuẩn tại thân người: **$> 3.1\text{ rad/s}$** ($\approx 177.6^\circ\text{/s}$).
  Với cảm biến đeo cổ tay, do cổ tay có độ xoay linh hoạt khi mất thăng bằng hoặc đưa tay chống đỡ, ngưỡng kích hoạt thực tế nằm trong khoảng **$> 2.8\text{ rad/s}$** ($\approx 160^\circ\text{/s}$) đến **$> 3.5\text{ rad/s}$** ($\approx 200^\circ\text{/s}$).
- **Gia tốc góc tổng hợp:** $> 0.05\text{ rad/s}^2$, giúp phân biệt xoay giật cục khi ngã với xoay tay mượt mà khi chơi thể thao.
- **Độ biến thiên góc nghiêng (Orientation Change):** $> 0.59\text{ rad}$ ($\approx 33.8^\circ$) so với tư thế trước khi ngã.

---

## 2. Xử Lý Tín Hiệu Số (Digital Filtering) Cho MPU6050 Đeo Cổ Tay

Dữ liệu thô từ gia tốc kế là tổng hợp của hai thành phần:
$$\vec{A}_{total} = \vec{A}_{dynamic} + \vec{G}$$

Trong đó:
- **$\vec{G}$ (Trọng lực tĩnh, $1g \approx 9.81\text{ m/s}^2$):** Biến thiên chậm theo góc nghiêng của cổ tay.
  - Để tách hướng trọng lực (đánh giá tư thế nằm/đứng sau va chạm), sử dụng **Bộ lọc thông thấp (Low-Pass Filter - LPF)** bậc 1 hoặc Butterworth với tần số cắt **$f_c \approx 0.5\text{ Hz – }2.0\text{ Hz}$**.
- **$\vec{A}_{dynamic}$ (Gia tốc động):** Phản ánh lực quán tính do va chạm và chuyển động nhanh.
  - Thu được bằng cách lấy $\vec{A}_{total} - \vec{G}$ (hoặc qua **Bộ lọc thông cao - HPF**).
- **Chống răng cưa & nhiễu cơ học (Anti-Aliasing):**
  - Trong firmware `main.cpp`, hệ thống lấy mẫu ở tần số **$50\text{ Hz}$** (tần số Nyquist $= 25\text{ Hz}$).
  - Việc cấu hình phần cứng `mpu.setFilterBandwidth(MPU6050_BAND_21_HZ)` (DLPF $21\text{ Hz}$) là hoàn toàn phù hợp về mặt lý thuyết lấy mẫu Nyquist, giúp triệt tiêu nhiễu rung động tần số cao trên breadboard/dây đeo mà không làm méo xung va chạm.
- **Tại sao cổ tay dễ gây Báo động giả (False Positives)?**
  - Các hoạt động hằng ngày (ADLs) như **vỗ tay, đóng sầm cửa xe, vung tay mạnh, ngồi phịch xuống ghế, đập tay xuống bàn** tạo ra đỉnh $SMV > 2.5g$ rất giống va chạm khi ngã.
  - Tuy nhiên, các hoạt động này thường **thiếu pha rơi tự do kéo dài**, **thiếu vận tốc góc xoay toàn thân/cánh tay đồng bộ**, hoặc **không có giai đoạn bất động (stillness) ngay sau va chạm**.

---

## 3. So Sánh Các Bộ Dữ Liệu Thực Tế vs. Dữ Liệu Tổng Hợp Hiện Tại (`wearable_dataset`)

### 3.1. Bảng So Sánh Chi Tiết

| Tiêu chí | **SisFall** | **UP-Fall** | **UMAFall** | **SmartWatch / Notch / Kaggle MPU6050** | **`wearable_dataset` hiện tại (`UPFall_Wrist_100Hz`)** |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Vị trí đeo** | Eo / Thắt lưng (Waist) | Đa điểm (có **Cổ tay trái**) | Đa điểm (có **Cổ tay phải**, ngực, eo, cổ chân) + Điện thoại | **Cổ tay** (Smartwatch Android/Apple, Notch IMU, MPU6050) | Mô phỏng cấu hình **Cổ tay** (`UPFall_Wrist_100Hz`) |
| **Cảm biến** | 2x Accelerometer + 1x Gyroscope | IMU 6 trục (Mbientlab MetaSensor) + Camera + Ambient | 4x Sensor Motes (Acc + Gyro + Mag) + Smartphone | Accelerometer (SmartWatch) / 6-axis IMU (Notch, MPU6050) | Tổng hợp/tăng cường (Augmented/Synthetic) 6 trục |
| **Tần số lấy mẫu gốc** | **200 Hz** (thường downsample về 50 Hz) | **18.4 Hz** (đồng bộ video ~18 Hz) | **20 Hz** (mote cổ tay qua BLE) / 200 Hz (điện thoại) | 30 Hz – 100 Hz | **100 Hz** (400 mẫu/sự kiện) |
| **Đối tượng & Kịch bản** | Người trẻ & người cao tuổi (19 ADLs, 15 loại ngã) | 17 người khỏe mạnh (6 ADLs, 5 loại ngã) | 17 đối tượng (8 ADLs, 3 loại ngã) | Chuyển động cổ tay tự nhiên + ngã mô phỏng | Dữ liệu sinh/tăng cường gắn nhãn rủi ro sức khỏe (`noise`, `drift`, `dropout`) |

### 3.2. Hạn Chế Của Dữ Liệu Tổng Hợp (`wearable_dataset`)
Qua kiểm tra `wearable_dataset/wrist_event_metadata.csv` (`UPFall_Wrist_100Hz`, tham chiếu DOI `10.1016/j.dib.2026.112641`), dữ liệu hiện tại có các hạn chế lớn khi triển khai thực tế trên phần cứng MPU6050:
1. **Thiếu sự đa dạng cử chỉ cổ tay tự nhiên của con người:** Các chuyển động vi mô như gõ bàn phím, rửa tay, vung tay khi đi bộ nhanh, chống tay khi đứng dậy, hay cầm nắm đồ vật không được tái hiện chân thực bằng dữ liệu tổng hợp/nhiễu nhân tạo (`noise`, `drift`, `quantized`).
2. **Độ lệch phân phối (Domain Shift):** Mô hình TinyML huấn luyện trên dữ liệu tổng hợp dễ bị tự tin thái quá (`fall_score` cao) khi gặp rung động cơ học đột ngột trên cổ tay thật, hoặc ngược lại bỏ sót các cú ngã có pha trượt/chống tay phức tạp.
3. **Chênh lệch tần số:** Dữ liệu gốc `100 Hz` trong khi firmware ESP32-C3 chạy cửa sổ TinyML ở `50 Hz` (`EI_CLASSIFIER_FREQUENCY = 50`).

### 3.3. Khuyến Nghị Bộ Dữ Liệu Tốt Nhất Để Retrain Edge Impulse
Để tối ưu hóa mô hình TinyML cho thiết bị đeo cổ tay ESP32-C3 + MPU6050 (chạy ở **50 Hz**, cửa sổ **2 giây = 100 mẫu**):
1. **Lựa chọn tốt nhất cho Cổ tay (Real-world):** Kết hợp dữ liệu nút cổ tay từ **UMAFall (Right Wrist)** và **UP-Fall (Left Wrist)** (nội suy/resample chuẩn hóa về **50 Hz**), bổ sung thêm các mẫu **Hard-Negative ADLs** (vỗ tay, vung tay mạnh, ngồi nhanh, chạy bộ) từ các bộ dữ liệu **SmartWatch / Kaggle MPU6050**.
2. **Quy trình khuyến nghị cao nhất:** Thu thập trực tiếp **100–200 mẫu thật ở 50 Hz** ngay trên chính bo mạch **ESP32-C3 + MPU6050** (gồm ngã về trước, ngã ngang, ngã ngửa trên nệm + các động tác giả ở cổ tay) để fine-tune/retrain trên Edge Impulse, giúp triệt tiêu hoàn toàn sai số trục tọa độ và đặc tính nhiễu của cảm biến thực tế.

---

## 4. Kiến Trúc Thuật Toán Hybrid 4 Pha Đề Xuất (Triển Khai Trong `main.cpp`)

Để khắc phục hạn chế của cả ngưỡng đơn lẻ lẫn AI thuần túy, thuật toán nâng cấp trong `ESP32_Supermini/Esp32_C3_SuperMini/src/main.cpp` kết hợp **4 Pha Động Học Vật Lý** với **TinyML Edge Impulse**:

### 4.1. Trích xuất đặc trưng trong vòng lặp 2 giây (50 Hz = 100 mẫu)
Trong mỗi cửa sổ 100 mẫu (`ix = 0 .. 594`, bước nhảy 6):
- **Tính $SMV$ và tìm đỉnh va chạm + pha rơi tự do:**
  - $SMV = \sqrt{a_x^2 + a_y^2 + a_z^2}$ ($\text{m/s}^2$)
  - Cập nhật `max_smv` và lưu lại **`impact_idx`** (chỉ số mẫu $0..99$ tại thời điểm đạt đỉnh `max_smv`).
  - Cập nhật `min_smv` (giá trị nhỏ nhất của $SMV$ trong cửa sổ — đại diện cho pha rơi tự do / mất trọng lượng trước va chạm).
- **Tính vận tốc góc tổng hợp:**
  - $\omega_{mag} = \sqrt{g_x^2 + g_y^2 + g_z^2}$ ($\text{rad/s}$)
  - Cập nhật `max_gyro`.

### 4.2. Kiểm tra Pha 4: Độ ổn định / Bất động sau va chạm (Post-Impact Stillness)
Sau khi kết thúc vòng lặp 100 mẫu, nếu có đủ mẫu phía sau đỉnh va chạm (`impact_idx < 90`, tức còn ít nhất $0.2\text{ s}$ sau va chạm trong cửa sổ):
- Duyệt các mẫu từ `impact_idx + 5` (bỏ qua $100\text{ ms}$ rung chấn ngay tại điểm chạm) đến mẫu cuối `99`.
- Tính độ biến thiên gia tốc (hoặc vận tốc góc trung bình) sau va chạm:
  - `post_gyro_avg`: trung bình $\omega_{mag}$ sau va chạm.
  - `post_acc_var`: độ lệch trung bình của $|SMV - 9.81|$ sau va chạm.
- Điều kiện bất động / ổn định sau va chạm (`post_still`): `post_gyro_avg < 1.5 rad/s` (tay không còn vung mạnh như khi đi bộ/chạy/đập tay liên tục). Lưu ý nếu đỉnh va chạm nằm ở cuối cửa sổ (`impact_idx >= 90`), không loại bỏ ngay mà để logic xác nhận kết hợp xử lý nhằm tránh bỏ sót cú ngã xảy ra ở giây thứ 1.9.

### 4.3. Điều Kiện Quyết Định Hybrid 4 Pha
Kết hợp xác suất TinyML (`fall_score`) với xác thực vật lý đa tầng:

```cpp
bool has_impact      = (max_smv > impactLimit);                   // Mặc định impactLimit = 24.5 m/s^2 (~2.5g)
bool has_rotation    = (max_gyro > 2.8f);                         // Xoay cổ tay/thân > 2.8 rad/s (~160 deg/s)
bool ai_confirmed    = (fall_score >= aiPercent / 100.0f);        // Điểm TinyML đạt ngưỡng (mặc định 80%)
bool severe_kinematic = (min_smv < 7.0f && max_smv > 28.0f);      // Rơi tự do rõ rệt (<0.71g) + va chạm rất mạnh (>2.85g)
bool post_still_ok   = (impact_idx >= 85) || (post_gyro_avg < 2.0f); // Cổ tay ổn định sau va chạm (nếu đủ mẫu hậu va chạm)

bool is_real_fall = has_impact && has_rotation && post_still_ok && (ai_confirmed || severe_kinematic);
```

### 4.4. Bảng Ngưỡng Tóm Tắt Triển Khai Trên MPU6050

| Pha | Thông số | Ngưỡng vật lý | Đơn vị | Ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| **Pha 1: Free-Fall** | `min_smv` | $< 7.0$ (chuẩn $< 6.4$) | $\text{m/s}^2$ | Tương đương $< 0.71g$ (chuẩn $< 0.65g$) |
| **Pha 2: Impact** | `max_smv` | $> 24.5$ (`impactLimit`) / $> 28.0$ (mạnh) | $\text{m/s}^2$ | Tương đương $> 2.5g$ / $> 2.85g$ |
| **Pha 3: Rotation** | `max_gyro` | $> 2.8$ (tham chiếu Bourke $3.1\text{ – }3.5$) | $\text{rad/s}$ | Tương đương $> 160^\circ\text{/s}$ |
| **Pha 4: Post-Fall** | `post_gyro_avg` | $< 2.0$ (sau `impact_idx + 5`) | $\text{rad/s}$ | Xác nhận cổ tay không tiếp tục vung mạnh |
| **TinyML Hybrid** | `fall_score` | $\ge 0.80$ (`aiPercent / 100.0f`) | Xác suất | Kết hợp song song với `severe_kinematic` |

---

## 5. Kết Luận
Việc nâng cấp từ điều kiện 2 biến (`fall_score && max_smv`) sang **Thuật toán Hybrid 4 Pha** giúp:
1. **Giảm mạnh báo động giả** từ các động tác cổ tay hằng ngày (vỗ tay, gõ mạnh, vung tay) nhờ bắt buộc phải có đồng thời **xoay góc (`max_gyro > 2.8 rad/s`)** và **ổn định sau va chạm (`post_still_ok`)**.
2. **Giảm bỏ sót ngã thật** khi mô hình TinyML bị ảnh hưởng bởi domain shift nhờ nhánh dự phòng động học nghiêm ngặt (`min_smv < 7.0f && max_smv > 28.0f`).
3. **Log đầy đủ 4 chỉ số** (`min_smv`, `max_smv`, `max_gyro`, `fall_score`) ra Serial giúp dễ dàng hiệu chỉnh ngưỡng thực địa.
