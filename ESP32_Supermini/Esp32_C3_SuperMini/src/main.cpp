#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>
#include "MAX30105.h"
#include "heartRate.h"

// 1. Khai báo thư viện Edge Impulse đã export cho ESP32-C3
#include <FallGuard_C3_Wrist_v2_inferencing.h>

// ==========================================
// CẤU HÌNH WI-FI & MQTT (NON-BLOCKING)
// ==========================================
#define WIFI_SSID       "PP"
#define WIFI_PASS       "password"
#define MQTT_BROKER     "broker.emqx.io"
#define MQTT_PORT       1883
#define DEVICE_ID       "esp32_c3_wrist_01"

#define TOPIC_TELEMETRY "fall_alert/c3_wrist/telemetry"
#define TOPIC_ALERT     "fall_alert/c3_wrist/alert"
#define TOPIC_CMD       "fall_alert/c3_wrist/cmd"

// ==========================================
// CẤU HÌNH CHÂN CHO ESP32-C3 SUPERMINI
// ==========================================
#define I2C_SDA_PIN       8       // Chân SDA chung cho cả MPU6050 (0x68) và MAX30102 (0x57)
#define I2C_SCL_PIN       9       // Chân SCL chung cho cả MPU6050 (0x68) và MAX30102 (0x57)
#define BUZZER_PIN        3       // Chân điều khiển Buzzer (GPIO 3)
#define CANCEL_BTN_PIN    4       // Nút nhấn hủy báo động giả (GPIO 4, INPUT_PULLUP, Active-LOW)

#define FALL_COUNTDOWN_MS 30000UL // Thời gian đếm ngược 30 giây trước khi gửi cảnh báo về điện thoại
#define BTN_DEBOUNCE_MS   50UL    // Thời gian chống dội nút nhấn (50ms)

#define FREQUENCY_HZ      EI_CLASSIFIER_FREQUENCY   // Mặc định là 50Hz (20ms/mẫu)
#define INTERVAL_MS       (1000 / FREQUENCY_HZ)

Adafruit_MPU6050 mpu;
MAX30105 particleSensor;
bool max30102_ready = false;

// Mảng đệm chứa 2 giây dữ liệu (100 mẫu x 6 trục = 600 phần tử float)
static float features[EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE];

// ==========================================
// BIẾN ĐO NHỊP TIM (BPM) & NỒNG ĐỘ OXY (SpO2)
// ==========================================
const byte RATE_SIZE = 4;        // Trung bình trượt 4 nhịp tim gần nhất
byte rates[RATE_SIZE];
byte rateSpot = 0;
long lastBeat = 0;
float beatsPerMinute = 0.0;
int beatAvg = 0;
int spo2Value = 0;
bool fingerDetected = false;

// Biến tính tỷ lệ AC/DC của Red và IR để ước lượng SpO2
double irDC = 0.0, redDC = 0.0;
double irAC_SqSum = 0.0, redAC_SqSum = 0.0;
uint32_t ppgSampleCount = 0;

// Module Buzzer 3 chân kích mức THẤP (Active-LOW PNP):
// - Bật còi: Kéo chân I/O xuống LOW (0V)
// - Tắt còi: Đưa chân I/O về HIGH và đưa về ngõ vào INPUT (High-Z) để ngắt hoàn toàn dòng rò
void buzzerOn() {
    pinMode(BUZZER_PIN, OUTPUT);
    digitalWrite(BUZZER_PIN, LOW);
}

void buzzerOff() {
    digitalWrite(BUZZER_PIN, HIGH);
    pinMode(BUZZER_PIN, INPUT);
}

// ==========================================
// TRẠNG THÁI ĐẾM NGƯỢC 30 GIÂY & NÚT HỦY BÁO ĐỘNG GIẢ (GPIO 4)
// ==========================================
enum AlertState {
    NORMAL_MONITORING,
    FALL_PENDING,
    FALL_CONFIRMED
};

AlertState alertState = NORMAL_MONITORING;
unsigned long fallDetectedMs = 0;
unsigned long fallConfirmedMs = 0;
unsigned long lastCountdownLogSec = 0;
float pendingFallScore = 0.0f;
float pendingMaxSmv = 0.0f;

WiFiClient espClient;
PubSubClient mqttClient(espClient);
unsigned long lastWifiAttemptMs = 0;
unsigned long lastMqttAttemptMs = 0;
char mqttClientId[40];

static bool lastBtnReading = HIGH;
static bool stableBtnState = HIGH;
static unsigned long lastBtnDebounceMs = 0;

void resetCancelButtonState() {
    bool current = digitalRead(CANCEL_BTN_PIN);
    lastBtnReading = current;
    stableBtnState = current;
    lastBtnDebounceMs = millis();
}

// Kiểm tra nút nhấn hủy báo động giả (Active-LOW, có chống dội 50ms)
bool isCancelButtonPressed() {
    bool reading = digitalRead(CANCEL_BTN_PIN);
    unsigned long now = millis();

    if (reading != lastBtnReading) {
        lastBtnDebounceMs = now;
        lastBtnReading = reading;
    }

    if ((now - lastBtnDebounceMs) >= BTN_DEBOUNCE_MS) {
        if (reading != stableBtnState) {
            stableBtnState = reading;
            if (stableBtnState == LOW) {
                return true;
            }
        }
    }
    return false;
}

// Hàm đọc nhanh FIFO của MAX30102 (không làm trễ nhịp 50Hz của MPU6050)
void updateHeartRateAndSpO2() {
    if (!max30102_ready) return;

    particleSensor.check(); // Kiểm tra dữ liệu mới trong bộ đệm FIFO của MAX30102

    while (particleSensor.available()) {
        uint32_t irValue = particleSensor.getFIFOIR();
        uint32_t redValue = particleSensor.getFIFORed();
        particleSensor.nextSample();

        // Kiểm tra xem ngón tay / cổ tay có tiếp xúc cảm biến không (ngưỡng hồng ngoại > 50,000)
        if (irValue < 50000) {
            fingerDetected = false;
            beatAvg = 0;
            spo2Value = 0;
            beatsPerMinute = 0;
            ppgSampleCount = 0;
            irAC_SqSum = 0;
            redAC_SqSum = 0;
            continue;
        }

        fingerDetected = true;

        // 1. Phát hiện đỉnh nhịp tim (PPG Peak Detection)
        if (checkForBeat(irValue) == true) {
            long delta = millis() - lastBeat;
            lastBeat = millis();

            beatsPerMinute = 60.0 / (delta / 1000.0);

            if (beatsPerMinute < 190 && beatsPerMinute > 40) {
                rates[rateSpot++] = (byte)beatsPerMinute;
                rateSpot %= RATE_SIZE;

                int sum = 0;
                int validCount = 0;
                for (byte x = 0; x < RATE_SIZE; x++) {
                    if (rates[x] > 0) {
                        sum += rates[x];
                        validCount++;
                    }
                }
                if (validCount > 0) {
                    beatAvg = sum / validCount;
                }
            }
        }

        // 2. Tính toán thành phần DC & AC của kênh Red và IR để suy ra SpO2 (%)
        if (ppgSampleCount == 0) {
            irDC = irValue;
            redDC = redValue;
        } else {
            irDC = 0.95 * irDC + 0.05 * irValue;
            redDC = 0.95 * redDC + 0.05 * redValue;
        }

        double irAC = irValue - irDC;
        double redAC = redValue - redDC;
        irAC_SqSum += irAC * irAC;
        redAC_SqSum += redAC * redAC;
        ppgSampleCount++;

        // Mỗi 50 mẫu quang học (~1 giây) cập nhật lại giá trị SpO2 một lần
        if (ppgSampleCount >= 50) {
            if (irDC > 1000 && redDC > 1000 && irAC_SqSum > 100) {
                double irRMS = sqrt(irAC_SqSum / ppgSampleCount);
                double redRMS = sqrt(redAC_SqSum / ppgSampleCount);
                double R = (redRMS / redDC) / (irRMS / irDC);

                // Công thức hiệu chuẩn SpO2 tiêu chuẩn từ tỷ số R
                int calcSpO2 = (int)(110.0 - 25.0 * R);
                if (calcSpO2 > 100) calcSpO2 = 99;
                if (calcSpO2 < 80)  calcSpO2 = 80;

                if (spo2Value == 0) {
                    spo2Value = calcSpO2;
                } else {
                    spo2Value = (int)(0.7 * spo2Value + 0.3 * calcSpO2);
                }
            }
            irAC_SqSum = 0;
            redAC_SqSum = 0;
            ppgSampleCount = 0;
        }
    }
}

void mqttCallback(char* topic, byte* payload, unsigned int length);

void setup() {
    Serial.begin(115200);
    buzzerOff(); // Tắt còi ngay lập tức khi cấp nguồn
    pinMode(CANCEL_BTN_PIN, INPUT_PULLUP); // Nút nhấn hủy báo động giả trên GPIO 4 (Active-LOW)
    resetCancelButtonState();

    // Đợi kết nối USB CDC trên ESP32-C3 (tối đa 2.5 giây nếu không cắm Serial Monitor)
    unsigned long start_wait = millis();
    while (!Serial && (millis() - start_wait < 2500)) {
        delay(10);
    }
    delay(500);

    Serial.println("\n\n========================================================");
    Serial.println("  ESP32-C3 SUPERMINI - FALL DETECTION & HEART MONITOR  ");
    Serial.println("========================================================");

    // Test nhanh còi Buzzer 200ms khi khởi động để kiểm tra phần cứng GPIO 3
    Serial.println("🔔 Kiểm tra còi Buzzer trên GPIO 3...");
    buzzerOn();
    delay(200);
    buzzerOff();

    // Khởi tạo bus I2C chung trên chân GPIO 8 (SDA) và GPIO 9 (SCL)
    Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN);
    Wire.setClock(100000); // Bắt đầu ở 100kHz cho ổn định trên breadboard dây dài

    // Quét địa chỉ I2C để chẩn đoán phần cứng (MPU6050 = 0x68, MAX30102 = 0x57)
    Serial.print("🔍 Đang quét bus I2C (SDA=8, SCL=9): ");
    byte foundCount = 0;
    for (byte addr = 1; addr < 127; addr++) {
        Wire.beginTransmission(addr);
        if (Wire.endTransmission() == 0) {
            Serial.printf("[0x%02X] ", addr);
            foundCount++;
        }
    }
    if (foundCount == 0) Serial.print("Không thấy thiết bị nào!");
    Serial.println();

    // 1. Khởi tạo cảm biến gia tốc & con quay MPU6050 (Địa chỉ I2C: 0x68)
    if (!mpu.begin(0x68, &Wire)) {
        Serial.println("❌ LỖI: Không tìm thấy cảm biến MPU6050 trên I2C (SDA=8, SCL=9)!");
        Serial.println("Vui lòng kiểm tra lại dây nối VCC, GND, SDA, SCL.");
        while (1) {
            delay(1000);
        }
    }
    mpu.setAccelerometerRange(MPU6050_RANGE_8_G);
    mpu.setGyroRange(MPU6050_RANGE_500_DEG);
    mpu.setFilterBandwidth(MPU6050_BAND_21_HZ);
    Serial.println("✅ 1. MPU6050 (0x68) đã kết nối thành công!");

    // 2. Khởi tạo cảm biến nhịp tim & SpO2 MAX30102 (Địa chỉ I2C: 0x57) - thử 400kHz trước, rớt về 100kHz nếu dây dài
    if (!particleSensor.begin(Wire, I2C_SPEED_FAST) && !particleSensor.begin(Wire, I2C_SPEED_STANDARD)) {
        Serial.println("⚠️ CẢNH BÁO: Không tìm thấy MAX30102 (0x57)! Vui lòng kiểm tra dây nối.");
        Serial.println("   -> Hệ thống vẫn tiếp tục chạy tính năng phát hiện té ngã.");
        max30102_ready = false;
    } else {
        Wire.setClock(100000); // Giữ 100kHz ổn định cho cả MPU6050 & MAX30102 trên breadboard
        // Cấu hình MAX30102 tối ưu cho đo nhịp tim & SpO2 đồng thời với đọc IMU
        byte ledBrightness = 60;  // Cường độ LED (0-255, 60 ~ 12mA giúp đỡ nóng và chống bão hòa)
        byte sampleAverage = 4;   // Trung bình 4 mẫu phần cứng
        byte ledMode = 2;         // 2 = Red + IR (đo cả nhịp tim và SpO2)
        int sampleRate = 200;     // 200 mẫu/giây (sau chia 4 còn 50 mẫu FIFO/giây)
        int pulseWidth = 411;     // Độ rộng xung 411us (18-bit ADC)
        int adcRange = 4096;      // Dải đo ADC 4096 nA

        particleSensor.setup(ledBrightness, sampleAverage, ledMode, sampleRate, pulseWidth, adcRange);
        max30102_ready = true;
        Serial.println("✅ 2. MAX30102 (0x57) đã kết nối thành công! Hãy đặt ngón tay/cổ tay lên mắt đọc.");
    }

    Serial.printf("Kích thước cửa sổ TinyML: %d phần tử (Tần số: %d Hz)\n", 
                  EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE, FREQUENCY_HZ);

    // 3. Khởi tạo Wi-Fi & MQTT (Non-blocking, không làm gián đoạn cảm biến nếu mất mạng)
    snprintf(mqttClientId, sizeof(mqttClientId), "%s_%06lx",
             DEVICE_ID, (unsigned long)(ESP.getEfuseMac() & 0xFFFFFF));
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    lastWifiAttemptMs = millis();

    mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
    mqttClient.setCallback(mqttCallback);
    mqttClient.setBufferSize(512);
    Serial.printf("🌐 Wi-Fi STA đang kết nối SSID '%s' -> MQTT %s:%d\n",
                  WIFI_SSID, MQTT_BROKER, MQTT_PORT);
    Serial.println("========================================================\n");
}

// USB CDC protocol. Report the active settings with each inference window.
static int aiPercent = 80;
static float impactLimit = 24.5f; // Ngưỡng va chạm chuẩn người thật (~2.5g = 24.5 m/s^2, theo Bourke/Kangas & UP-Fall Wrist)
static bool buzzerEnabled = true;
static bool testRequested = false;

static void readCommands() {
    static char command[48];
    static size_t length = 0;
    while (Serial.available()) {
        int next = Serial.read();
        if (next < 0) break;
        if (next == '\r') continue;
        if (next != '\n') {
            if (length < sizeof(command)) command[length++] = (char)next;
            continue;
        }
        if (length < sizeof(command)) {
            command[length] = 0;
            int value;
            char extra;
            if (strcmp(command, "FG TEST") == 0) testRequested = true;
            else if (strcmp(command, "FG BUZZER 0") == 0) buzzerEnabled = false;
            else if (strcmp(command, "FG BUZZER 1") == 0) buzzerEnabled = true;
            else if (sscanf(command, "FG AI %d %c", &value, &extra) == 1 && value >= 50 && value <= 100)
                aiPercent = value;
            else if (sscanf(command, "FG SMV %d %c", &value, &extra) == 1 && value >= 120 && value <= 350)
                impactLimit = value / 10.0f;
        }
        length = 0;
    }
}


void mqttCallback(char* topic, byte* payload, unsigned int length) {
    if (strcmp(topic, TOPIC_CMD) != 0) return;

    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, payload, length);
    if (err) {
        Serial.printf("[MQTT] Lỗi parse JSON lệnh (%s)\n", err.c_str());
        return;
    }

    const char* cmd = doc["cmd"] | "";
    if (strcmp(cmd, "MUTE_BUZZER") == 0) {
        buzzerOff();
        if (alertState == FALL_CONFIRMED || alertState == FALL_PENDING) {
            alertState = NORMAL_MONITORING;
        }
        Serial.println("[MQTT] Nhận lệnh MUTE_BUZZER -> Đã tắt còi và trở về NORMAL_MONITORING");
    } else if (strcmp(cmd, "TEST_BUZZER") == 0) {
        Serial.println("[MQTT] Nhận lệnh TEST_BUZZER -> Bíp kiểm tra 3 lần");
        for (int i = 0; i < 3; i++) {
            buzzerOn();
            delay(100);
            buzzerOff();
            delay(100);
        }
    } else if (strcmp(cmd, "SET_CONFIG") == 0) {
        if (doc["smv_threshold"].is<float>() || doc["smv_threshold"].is<int>()) {
            float newThreshold = doc["smv_threshold"].as<float>();
            if (newThreshold >= 5.0f && newThreshold <= 50.0f) {
                impactLimit = newThreshold;
                Serial.printf("[MQTT] Nhận lệnh SET_CONFIG -> Cập nhật smv_threshold = %.2f m/s2\n", impactLimit);
            }
        }
    }
}

void ensureWifiAndMqtt() {
    unsigned long now = millis();

    if (WiFi.status() != WL_CONNECTED) {
        if (now - lastWifiAttemptMs >= 10000UL) {
            lastWifiAttemptMs = now;
            WiFi.begin(WIFI_SSID, WIFI_PASS);
        }
        return;
    }

    if (!mqttClient.connected()) {
        if (now - lastMqttAttemptMs >= 5000UL) {
            lastMqttAttemptMs = now;
            if (mqttClient.connect(mqttClientId)) {
                mqttClient.subscribe(TOPIC_CMD);
                Serial.printf("✅ [MQTT] Đã kết nối %s:%d (Client: %s)\n",
                              MQTT_BROKER, MQTT_PORT, mqttClientId);
            }
        }
        return;
    }

    mqttClient.loop();
}

void publishPayloadJson(const char* topic,
                        bool fallDetected,
                        float fallScore,
                        float maxSmv,
                        bool buzzerActive,
                        bool elderlyMuted,
                        const char* statusStr) {
    bool worn = max30102_ready && fingerDetected;
    int hr = worn ? beatAvg : 0;
    int spo2 = worn ? spo2Value : 0;

    JsonDocument doc;
    doc["device_id"] = DEVICE_ID;
    doc["fall_detected"] = fallDetected;
    doc["fall_score_pct"] = roundf(fallScore * 1000.0f) / 10.0f;
    doc["max_smv_ms2"] = roundf(maxSmv * 100.0f) / 100.0f;
    doc["heart_rate_bpm"] = hr;
    doc["spo2_pct"] = spo2;
    doc["worn"] = worn;
    doc["buzzer_active"] = buzzerActive;
    doc["elderly_muted"] = elderlyMuted;
    doc["status"] = statusStr;

    char jsonPayload[320];
    size_t len = serializeJson(doc, jsonPayload, sizeof(jsonPayload));

    if (mqttClient.connected() && len > 0) {
        bool ok = mqttClient.publish(topic, (const uint8_t*)jsonPayload, len, false);
        Serial.printf("[MQTT %s] %s -> %s\n", ok ? "OK" : "FAIL", topic, jsonPayload);
    }
}

void sendFallAlertToPhone(float fallScore, float maxSmv) {
    Serial.println("\n!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!");
    Serial.println(">>> HẾT 30 GIÂY - XÁC NHẬN TÉ NGÃ! GỬI CẢNH BÁO VỀ ĐIỆN THOẠI <<<");
    Serial.println("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!\n");

    publishPayloadJson(TOPIC_ALERT, true, fallScore, maxSmv, buzzerEnabled, false, "FALL_CONFIRMED");
    publishPayloadJson(TOPIC_TELEMETRY, true, fallScore, maxSmv, buzzerEnabled, false, "FALL_CONFIRMED");
}

void loop() {
    // PHA 1: Xử lý trạng thái đếm ngược 30 giây chờ người dùng hủy báo động giả
    if (alertState == FALL_PENDING) {
        readCommands();
        ensureWifiAndMqtt();
        updateHeartRateAndSpO2();

        // 1. Nếu người dùng nhấn nút GPIO 4 -> Hủy báo động giả ngay lập tức
        if (isCancelButtonPressed()) {
            buzzerOff();
            alertState = NORMAL_MONITORING;
            Serial.println("Hủy báo động giả - Không gửi về điện thoại");
            return;
        }

        unsigned long elapsed = millis() - fallDetectedMs;

        // 2. Hết 30 giây mà không nhấn nút -> Chuyển sang Pha 2 (FALL_CONFIRMED) và gửi cảnh báo
        if (elapsed >= FALL_COUNTDOWN_MS) {
            alertState = FALL_CONFIRMED;
            fallConfirmedMs = millis();
            resetCancelButtonState();
            sendFallAlertToPhone(pendingFallScore, pendingMaxSmv);
            return;
        }

        // 3. Kêu còi bíp ngắt quãng tại chỗ (150ms kêu / 850ms nghỉ mỗi giây)
        unsigned long phaseMs = elapsed % 1000UL;
        if (buzzerEnabled && phaseMs < 150UL) {
            buzzerOn();
        } else {
            buzzerOff();
        }

        // 4. In đếm ngược mỗi giây ra Serial
        unsigned long remainingSec = (FALL_COUNTDOWN_MS - elapsed + 999UL) / 1000UL;
        if (remainingSec != lastCountdownLogSec) {
            lastCountdownLogSec = remainingSec;
            Serial.printf("[FALL_PENDING] Đếm ngược gửi cảnh báo: %lu giây (Nhấn nút GPIO %d để hủy)...\n",
                          remainingSec, CANCEL_BTN_PIN);
        }

        delay(5);
        return;
    }

    // PHA 2: Đã xác nhận té ngã - Kêu còi khẩn cấp liên tục & chờ tắt từ App hoặc nút GPIO 4
    if (alertState == FALL_CONFIRMED) {
        readCommands();
        ensureWifiAndMqtt();
        updateHeartRateAndSpO2();

        // Nếu người già tự nhấn nút GPIO 4 trong lúc còi đang hú -> Tắt còi nhưng vẫn báo xác nhận té ngã
        if (isCancelButtonPressed()) {
            buzzerOff();
            publishPayloadJson(TOPIC_ALERT, true, pendingFallScore, pendingMaxSmv,
                               false, true, "ELDERLY_MUTED_AFTER_FALL");
            Serial.println("Người già đã tự bấm ngắt còi nhưng vẫn xác nhận té ngã!");
            alertState = NORMAL_MONITORING;
            return;
        }

        // Kêu còi khẩn cấp liên tục (250ms ON / 250ms OFF)
        unsigned long alarmPhase = (millis() - fallConfirmedMs) % 500UL;
        if (buzzerEnabled && alarmPhase < 250UL) {
            buzzerOn();
        } else {
            buzzerOff();
        }

        delay(5);
        return;
    }

    float max_smv = 0.0f;    // Đỉnh gia tốc va chạm lớn nhất (SMV) trong 2 giây
    float min_smv = 999.0f;  // Đáy gia tốc nhỏ nhất (Pha rơi tự do / mất trọng lượng)
    float max_gyro = 0.0f;   // Đỉnh vận tốc góc tổng hợp (rad/s) trong 2 giây
    size_t impact_idx = 0;   // Chỉ số mẫu (0..99) tại thời điểm đạt đỉnh va chạm max_smv

    // 1. Thu thập đủ 1 cửa sổ 2 giây dữ liệu 6 trục từ MPU6050 (50Hz = 20ms/mẫu)
    //    Đồng thời đọc liên tục bộ đệm FIFO của MAX30102 trong thời gian rảnh mỗi chu kỳ 20ms
    for (size_t ix = 0; ix < EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE; ix += 6) {
        uint64_t next_tick = millis() + INTERVAL_MS;

        sensors_event_t a, g, temp;
        mpu.getEvent(&a, &g, &temp);

        float ax = a.acceleration.x;
        float ay = a.acceleration.y;
        float az = a.acceleration.z;
        float gx = g.gyro.x;
        float gy = g.gyro.y;
        float gz = g.gyro.z;

        // Tính tổng hợp lực gia tốc SMV = sqrt(ax^2 + ay^2 + az^2)
        float smv = sqrtf(ax * ax + ay * ay + az * az);
        if (smv > max_smv) {
            max_smv = smv;
            impact_idx = ix / 6;
        }
        if (smv < min_smv) {
            min_smv = smv;
        }

        // Tính vận tốc góc tổng hợp Gyro = sqrt(gx^2 + gy^2 + gz^2) (rad/s)
        float gyro_mag = sqrtf(gx * gx + gy * gy + gz * gz);
        if (gyro_mag > max_gyro) {
            max_gyro = gyro_mag;
        }

        // Lưu theo đúng thứ tự 6 trục: accX, accY, accZ, gyroX, gyroY, gyroZ
        features[ix + 0] = ax;
        features[ix + 1] = ay;
        features[ix + 2] = az;
        features[ix + 3] = gx;
        features[ix + 4] = gy;
        features[ix + 5] = gz;

        // Đọc dữ liệu nhịp tim & SpO2 từ FIFO của MAX30102
        updateHeartRateAndSpO2();

        // Giữ nhịp lấy mẫu chuẩn 50Hz (trong lúc đợi cũng tranh thủ quét FIFO MAX30102 & MQTT loop)
        while (millis() < next_tick) {
            updateHeartRateAndSpO2();
            if (mqttClient.connected()) {
                mqttClient.loop();
            }
            delay(1);
        }
    }

    // 2. Đóng gói buffer đưa vào mô hình TinyML
    signal_t signal;
    int err = numpy::signal_from_buffer(features, EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE, &signal);
    if (err != 0) {
        Serial.printf("Lỗi tạo signal buffer (%d)\n", err);
        return;
    }

    // 3. Chạy suy luận mạng nơ-ron Edge Impulse (Inference)
    ei_impulse_result_t result = { 0 };
    EI_IMPULSE_ERROR r = run_classifier(&signal, &result, false);
    if (r != EI_IMPULSE_OK) {
        Serial.printf("Lỗi chạy mô hình (%d)\n", r);
        return;
    }

    // 4. Trích xuất xác suất mô hình dự đoán
    float fall_score = 0.0;
    float adl_score = 0.0;

    for (size_t ix = 0; ix < EI_CLASSIFIER_LABEL_COUNT; ix++) {
        if (strcmp(result.classification[ix].label, "fall") == 0) {
            fall_score = result.classification[ix].value;
        } else if (strcmp(result.classification[ix].label, "adl") == 0) {
            adl_score = result.classification[ix].value;
        }
    }

    // 5. THUẬT TOÁN HYBRID 4 PHA (Free-Fall + Impact + Gyro Rotation + Post-Fall Stillness + TinyML)
    readCommands();
    const size_t total_samples = EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE / 6;
    float post_gyro_avg = 0.0f;
    size_t post_count = 0;
    for (size_t s = impact_idx + 5; s < total_samples; s++) {
        size_t base = s * 6;
        float pg = sqrtf(features[base + 3] * features[base + 3] +
                         features[base + 4] * features[base + 4] +
                         features[base + 5] * features[base + 5]);
        post_gyro_avg += pg;
        post_count++;
    }
    if (post_count > 0) {
        post_gyro_avg /= (float)post_count;
    }
    // Nếu đỉnh va chạm ở cuối cửa sổ (<10 mẫu sau va chạm), bỏ qua kiểm tra bất động để tránh bỏ sót ngã
    bool post_still_ok = (post_count < 10) || (post_gyro_avg < 2.0f);

    bool is_real_fall = (max_smv > impactLimit) && (max_gyro > 2.8f) && post_still_ok &&
                        ((fall_score >= aiPercent / 100.0f) || (min_smv < 7.0f && max_smv > 28.0f));
    bool worn = max30102_ready && fingerDetected;
    Serial.printf("FG1,%.3f,%.3f,%d,%d,%d,%d,%.1f,%d,%d,%d\n",
                  fall_score * 100.0f, max_smv, worn ? beatAvg : 0, worn ? spo2Value : 0,
                  is_real_fall, aiPercent, impactLimit, buzzerEnabled, worn, testRequested);
    if (testRequested) {
        testRequested = false;
        buzzerOn();
        delay(150);
        buzzerOff();
    }

    // 6. Hiển thị đồng thời 4 chỉ số 4-Pha + Trạng thái Té Ngã + Nhịp Tim + SpO2 lên Serial Monitor
    if (!max30102_ready) {
        Serial.printf("[4-PHA] min_smv: %4.1f | max_smv: %4.1f m/s2 | max_gyro: %4.2f rad/s | post_gyro: %4.2f | fall_score: %5.1f%% (ADL: %5.1f%%) | [MAX30102: Chưa kết nối] -> %s\n",
                      min_smv, max_smv, max_gyro, post_gyro_avg, fall_score * 100.0f, adl_score * 100.0f,
                      is_real_fall ? "🚨 TÉ NGÃ THẬT!" : "Bình thường");
    } else if (!fingerDetected) {
        Serial.printf("[4-PHA] min_smv: %4.1f | max_smv: %4.1f m/s2 | max_gyro: %4.2f rad/s | post_gyro: %4.2f | fall_score: %5.1f%% (ADL: %5.1f%%) | ❤️ Chưa đặt tay lên cảm biến -> %s\n",
                      min_smv, max_smv, max_gyro, post_gyro_avg, fall_score * 100.0f, adl_score * 100.0f,
                      is_real_fall ? "🚨 TÉ NGÃ THẬT!" : "Bình thường");
    } else {
        Serial.printf("[4-PHA] min_smv: %4.1f | max_smv: %4.1f m/s2 | max_gyro: %4.2f rad/s | post_gyro: %4.2f | fall_score: %5.1f%% (ADL: %5.1f%%) | ❤️ HR: %3d BPM | 🩸 SpO2: %2d%% -> %s\n",
                      min_smv, max_smv, max_gyro, post_gyro_avg, fall_score * 100.0f, adl_score * 100.0f,
                      beatAvg, spo2Value,
                      is_real_fall ? "🚨 TÉ NGÃ THẬT!" : "Bình thường");
    }

    ensureWifiAndMqtt();

    // 7. KÍCH HOẠT ĐẾM NGƯỢC 30 GIÂY (FALL_PENDING) hoặc gửi Telemetry định kỳ mỗi 2 giây
    if (is_real_fall) {
        Serial.println("\n***************************************************");
        Serial.println(">>> CẢNH BÁO: PHÁT HIỆN VA CHẠM & TÉ NGÃ ĐEO TAY! <<<");
        if (fingerDetected) {
            Serial.printf(">>> CHỈ SỐ SINH TỒN LÚC NGÃ: Nhịp tim = %d BPM | SpO2 = %d%% <<<\n", beatAvg, spo2Value);
        }
        Serial.printf(">>> BẮT ĐẦU ĐẾM NGƯỢC 30 GIÂY - NHẤN NÚT GPIO %d ĐỂ HỦY BÁO ĐỘNG GIẢ <<<\n", CANCEL_BTN_PIN);
        Serial.println("***************************************************\n");

        alertState = FALL_PENDING;
        fallDetectedMs = millis();
        lastCountdownLogSec = 0;
        pendingFallScore = fall_score;
        pendingMaxSmv = max_smv;
        resetCancelButtonState();
    } else {
        bool vitalWarning = worn && ((beatAvg > 0 && (beatAvg > 120 || beatAvg < 55)) ||
                                     (spo2Value > 0 && spo2Value < 93));
        publishPayloadJson(TOPIC_TELEMETRY, false, fall_score, max_smv,
                           false, false, vitalWarning ? "VITAL_WARNING" : "SAFE");
    }
}
