# FallGuard Wrist R2 • Hướng dẫn lắp mẫu

Bản 53 × 40 mm, bo góc R3, FR4 1,6 mm, hai lớp, đồng 1 oz. Mở FallGuard.kicad_pro trong KiCad 10, mở PCB Editor rồi nhấn Alt + 3. Giữ models, FG.pretty, FG.kicad_sym và hai bảng thư viện cạnh project. Mô hình WRL tự dựng theo ảnh và kích thước giả định, dùng để xem bố trí. Thư mục này độc lập với FallGuard_2L. build.py là mã sinh thiết kế, chạy lại sẽ ghi đè bản vẽ và thay UUID. Muốn chạy thử hãy dùng thư mục trống và xuất lại báo cáo, PDF, Gerber sau khi sửa.

## Trước khi đặt mẫu

1. In Fit-Top.pdf và Fit-Bottom.pdf ở 100%, bỏ Fit to page. Đo lại hai cạnh 53 và 40 mm. Mặt dưới đã lật gương. Đặt linh kiện đúng mặt, thử hàng chân, hướng USB, nút bấm và khoảng hở. Ảnh không cho biết chính xác kích thước hay chiều cao chân.
2. Xác minh các kích thước giả định bên dưới, nhất là khoảng cách hàng chân ESP32, bề ngang còi và kích thước C1. Vùng hẹp nhất gần C1 chỉ còn khoảng 0,45 mm với MPU6050. Dùng chân thẳng bước 2,54 mm. Còi MH-FMD cần thay chân chữ L. Nếu MAX30102 có chân nhô ra phía mắt đo, hàn lại để chân đi về phía bo chính.
3. Chỉ tải Wrist-R2-Gerber.zip lên xưởng khi thử chân đạt. Kiểm tra đường bao và mặt cắt lỗ trên bản xem trước. File đã tách 44 lỗ mạ và 4 lỗ không mạ. Kiểm tra DRC có vùng bao linh kiện chính theo kích thước giả định. ERC dùng chân thụ động cho module, không kiểm nghiệm dòng nguồn, mức logic, quang học hay RF.

## Linh kiện và hướng lắp

Nhìn từ trên, USB ở cạnh trên bên trái. Tọa độ mm tính từ góc trên trái của khung bo, x sang phải và y xuống dưới. Không dùng vị trí chân của bản R1.

| Mã | Lắp đặt | Kích thước thân dự kiến |
|---|---|---|
| U1 | Tenstar ESP32-C3 SuperMini mặt trên, USB ra mép, 5V góc phải trên | 18,1 × 22,5, hai hàng 8 chân cách 15,24 |
| J1 | GY-521 MPU6050 mặt trên, hàng chân bên trái, VCC trên cùng rồi GND, SCL, SDA, XDA, XCL, AD0, INT | 15,8 × 20,8 |
| J2 | HW641 MAX30102 mặt dưới, mắt hướng ra da. Nhìn từ mặt dưới với USB ở trên, đọc từ trái sang phải VIN, GND, SCL, SDA, INT | 13,6 × 14 |
| J3 | MH-FMD mặt trên, GND, IO, VCC từ trái qua phải, còi ở cuối bo | 14 × 33,5 |
| SW1 | Nút nhấn thường hở 6 × 6, hai chân cùng hàng ngang thông nhau khi thả. Đo trước khi hàn | Khoảng chân 6,5 × 4,5 |
| C1, C3 | Hai tụ gốm 100 nF, chân 2,54 mm | Thân 1,9 × 4,1 |
| D1 | 1N5819 vạch cathode về K bên trái | Bước 7,62 |
| J4 | Hai lỗ hàn dây ra của module pin 5 V tích hợp sạc và bật tắt. Bên trái +5 V, bên phải GND | Bước 2,54, khoan 1,2 |

## Lắp và thử

- Hàn D1, tụ và SW1 trước. Hàn J2 phía dưới trước J1, kiểm tra mối hàn, cắt gọn chân dư. Dùng cữ cách bo khoảng 2,6 mm như mô hình. Hàn U1, J1, J3 thẳng và song song bo. Bố trí gối đỡ cách điện cho mép tự do của các module một hàng chân, đặc biệt J2 để lực tì không dồn vào mối hàn.
- Thử thông mạch khi ngắt điện. Cấp USB riêng, kiểm tra đường 3V3 và hai cảm biến. SDA GPIO8, SCL GPIO9, còi GPIO3, nút GPIO4. XDA, XCL, AD0 và INT của J1 cùng INT của J2 không nối trên bo. Xác nhận AD0 mặc định thấp trên module, điện trở kéo lên I2C có sẵn và mức cao tương thích 3,3 V. R2 không có vị trí điện trở kéo lên phụ. Kiểm tra còi hoạt động ở 3,3 V và nút hủy bằng firmware.
- Chỉ dùng nguồn 5 V ổn áp có bảo vệ, không nối cell LiPo trực tiếp. Kiểm tra cực tính và điện áp sau D1 dưới tải, khả năng tự ngắt khi dòng nhỏ và khi Wi-Fi hoặc còi hoạt động. Ngắt nguồn J4 trước khi cắm USB ESP32. Hai dây J4 cần cố định chống kéo trong vỏ. Công tắc và sạc nằm trên module nguồn bên ngoài.
- Mắt đo dự kiến tại (29,68; 19,2), nút tại (26,25; 33,75). Lỗ bắt M2 Ø2,3 tại (24; 2,5), (35; 2,5), (3; 37), (35; 37). Đo lại trước khi làm vỏ. Chiều dày cụm theo mô hình khoảng 21,4 mm gồm còi và cảm biến, chưa kể pin, vỏ và dây đeo. Không đặt pin hay kim loại che anten. Vỏ phải che kín chân hàn, chừa cửa sổ mắt đo, cổng USB, nút và lỗ thoát âm. Không đeo trực tiếp bo trần.
