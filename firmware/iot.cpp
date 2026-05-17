#define BLYNK_TEMPLATE_ID "TMPL6VH_GMHuO"
#define BLYNK_TEMPLATE_NAME "Greenhouse Monitoring"
#define BLYNK_AUTH_TOKEN "G1m1XrOsHIo_sJeqkWkGwBE6oIYqliEs"

#define BLYNK_PRINT Serial

#include "DFRobot_AHT20.h"
#include "DFRobot_ENS160.h"
#include "time.h"
#include <BlynkSimpleEsp32.h>
#include <ESP32Servo.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <Wire.h>

// ===== WIFI =====
#define WIFI_SSID "test"
#define WIFI_PASSWORD "12345678"

// ===== FIREBASE =====
#define FIREBASE_URL "https://greenhouse-iot-master-default-rtdb.firebaseio.com"

// ===== SENSOR OBJECT =====
DFRobot_ENS160_I2C ens160(&Wire, 0x53);
DFRobot_AHT20 aht20(Wire);

// ===== PIN SENSOR =====
#define PIR_PIN 18
#define IR_PIN 19

// ===== ACTUATOR =====
#define SERVO_PIN 13
#define FAN_INA 26
#define FAN_INB 25

Servo myServo;

// ===== STATUS =====
bool aht_ok = false;
bool ens_ok = false;

// ===== MODE =====
int autoMode = 1;
int fanStateManual = 0;
bool sprayActive = false;
bool prevSprayActive = false; // tracking transisi spray
bool servoPressed = false;

// ===== TIMER =====
unsigned long lastSendTime = 0;
unsigned long lastSprayTime = 0;
const unsigned long SEND_INTERVAL = 5000; // kirim data tiap 5 detik
const unsigned long SPRAY_PRESS = 500;    // durasi tekan (ms) - 0.5 detik
const unsigned long SPRAY_RELEASE = 500;  // durasi lepas (ms) - 0.5 detik
const int SERVO_PRESS = 120; // sudut tekan penyemprot → sesuaikan!
const int SERVO_RELEASE = 0; // sudut istirahat

// ==================== BLYNK CONTROL ====================

// Dipanggil otomatis setiap kali ESP32 berhasil konek/rekonek ke Blynk
// Paksa sinkronisasi nilai V7, V8, V9 dari server supaya state langsung aktif
BLYNK_CONNECTED() {
  Serial.println("Blynk Connected! Syncing pins...");
  Blynk.syncVirtual(V7, V8, V9);
}

BLYNK_WRITE(V7) {
  // V7 = 1 → aktifkan spray cycle, V7 = 0 → matikan
  int cmd = param.asInt();
  Serial.printf("[V7] Spray command: %d\n", cmd);
  if (!autoMode) {
    sprayActive = (cmd == 1);
    if (!sprayActive) {
      myServo.write(SERVO_RELEASE); // pastikan kembali ke posisi awal
      servoPressed = false;
      Serial.println("[V7] Spray STOP");
    } else {
      Serial.println("[V7] Spray START (cycle)");
    }
  }
}

BLYNK_WRITE(V8) {
  fanStateManual = param.asInt();
  Serial.printf("[V8] Fan command: %d\n", fanStateManual);

  if (!autoMode) {
    if (fanStateManual) {
      digitalWrite(FAN_INA, HIGH);
      digitalWrite(FAN_INB, LOW);
      Serial.println("[V8] Fan ON");
    } else {
      digitalWrite(FAN_INA, LOW);
      digitalWrite(FAN_INB, LOW);
      Serial.println("[V8] Fan OFF");
    }
  }
}

BLYNK_WRITE(V9) {
  autoMode = param.asInt();
  Serial.printf("[V9] Mode: %s\n", autoMode ? "AUTO" : "MANUAL");

  // Saat pindah ke manual: hentikan spray dan fan
  if (!autoMode) {
    sprayActive = false;
    servoPressed = false;
    myServo.write(SERVO_RELEASE);
    if (fanStateManual) {
      digitalWrite(FAN_INA, HIGH);
      digitalWrite(FAN_INB, LOW);
    } else {
      digitalWrite(FAN_INA, LOW);
      digitalWrite(FAN_INB, LOW);
    }
  }
}

// ==================== SETUP ====================

void setup() {
  Serial.begin(115200);
  delay(1500);

  Wire.begin(21, 22);

  pinMode(PIR_PIN, INPUT_PULLDOWN);
  pinMode(IR_PIN, INPUT_PULLUP);

  // Servo
  ESP32PWM::allocateTimer(0);
  myServo.attach(SERVO_PIN);
  myServo.write(0);

  // Fan
  pinMode(FAN_INA, OUTPUT);
  pinMode(FAN_INB, OUTPUT);

  digitalWrite(FAN_INA, LOW);
  digitalWrite(FAN_INB, LOW);

  // WiFi
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting WiFi");

  while (WiFi.status() != WL_CONNECTED) {
    Serial.print(".");
    delay(500);
  }

  Serial.println("\nWiFi Connected");
  Serial.println(WiFi.localIP());

  // Blynk — use config+connect since WiFi is already connected
  Blynk.config(BLYNK_AUTH_TOKEN);
  Blynk.connect();

  // Time
  configTime(7 * 3600, 0, "pool.ntp.org");
  delay(3000);

  // AHT20
  if (aht20.begin() == 0) {
    aht_ok = true;
    Serial.println("AHT20 OK");
  }

  // ENS160
  if (NO_ERR == ens160.begin()) {
    ens_ok = true;
    ens160.setPWRMode(ENS160_STANDARD_MODE);
    Serial.println("ENS160 OK");
  }

  Serial.println("System Ready");
}

// ==================== LOOP ====================

void loop() {
  Blynk.run();

  float temp = 0;
  float hum = 0;

  int AQI = 0;
  int TVOC = 0;
  int eCO2 = 0;

  // Read AHT20
  if (aht_ok && aht20.startMeasurementReady()) {
    temp = aht20.getTemperature_C();
    hum = aht20.getHumidity_RH();

    if (ens_ok) {
      ens160.setTempAndHum(temp, hum);
    }
  }

  // Read ENS160
  if (ens_ok) {
    AQI = ens160.getAQI();
    TVOC = ens160.getTVOC();
    eCO2 = ens160.getECO2();
  }

  int pirState = digitalRead(PIR_PIN);
  int irDetected = digitalRead(IR_PIN) == LOW ? 1 : 0;

  int fanStatus = 0;
  int servoPos = 0;

  // AUTO MODE
  if (autoMode) {

    // Sinkron dengan threshold di Python: temp>25, hum<70, eCO2>2000
    bool needAction = (temp > 25 || hum < 70 || eCO2 > 2000);

    if (needAction) {
      // Nyalakan kipas
      digitalWrite(FAN_INA, HIGH);
      digitalWrite(FAN_INB, LOW);
      fanStatus = 1;
      sprayActive = true; // aktifkan spray cycle
    } else {
      // Matikan kipas
      digitalWrite(FAN_INA, LOW);
      digitalWrite(FAN_INB, LOW);
      fanStatus = 0;
      sprayActive = false; // hentikan spray cycle
    }

  } else {
    // MANUAL MODE — kipas dikendalikan dari Blynk (V8)
    fanStatus = fanStateManual;
    if (fanStateManual) {
      digitalWrite(FAN_INA, HIGH);
      digitalWrite(FAN_INB, LOW);
    } else {
      digitalWrite(FAN_INA, LOW);
      digitalWrite(FAN_INB, LOW);
    }
    // sprayActive dikendalikan dari Blynk (V7) via BLYNK_WRITE
  }

  // ===== SPRAY CYCLE (non-blocking, berlaku untuk AUTO & MANUAL) =====
  // Pola: tekan 1 detik → lepas 2 detik → ulangi
  unsigned long now = millis();

  // Reset timer tepat saat spray baru diaktifkan → servo langsung tekan di awal
  if (sprayActive && !prevSprayActive) {
    lastSprayTime = now;
    Serial.println("[SPRAY] Aktivasi baru, reset timer");
  }
  prevSprayActive = sprayActive;

  if (sprayActive) {
    unsigned long elapsed =
        (now - lastSprayTime) % (SPRAY_PRESS + SPRAY_RELEASE);
    if (elapsed < SPRAY_PRESS) {
      if (!servoPressed) {
        myServo.write(SERVO_PRESS);
        servoPressed = true;
        Serial.println("[SPRAY] Tekan");
      }
    } else {
      if (servoPressed) {
        myServo.write(SERVO_RELEASE);
        servoPressed = false;
        Serial.println("[SPRAY] Lepas");
      }
    }
  } else {
    // Pastikan servo kembali ke posisi awal jika spray tidak aktif
    if (servoPressed) {
      myServo.write(SERVO_RELEASE);
      servoPressed = false;
      Serial.println("[SPRAY] Berhenti, servo kembali");
    }
  }

  servoPos = servoPressed ? SERVO_PRESS : SERVO_RELEASE;

  // Serial Monitor
  Serial.println("===== DATA =====");
  Serial.printf("Temp: %.2f C\n", temp);
  Serial.printf("Hum : %.2f %%\n", hum);
  Serial.printf("AQI : %d\n", AQI);
  Serial.printf("TVOC: %d\n", TVOC);
  Serial.printf("eCO2: %d\n", eCO2);

  // Kirim data ke Blynk & Firebase tiap 5 detik (non-blocking)
  now = millis();
  if (now - lastSendTime >= SEND_INTERVAL) {
    lastSendTime = now;

    // Send to Blynk
    Blynk.virtualWrite(V0, temp);
    Blynk.virtualWrite(V1, hum);
    Blynk.virtualWrite(V2, AQI);
    Blynk.virtualWrite(V3, TVOC);
    Blynk.virtualWrite(V4, eCO2);
    Blynk.virtualWrite(V5, pirState);
    Blynk.virtualWrite(V6, irDetected);
    Blynk.virtualWrite(V10, fanStatus);

    // Firebase
    if (WiFi.status() == WL_CONNECTED) {

      Blynk.run(); // Keep heartbeat alive before slow HTTP

      String url = String(FIREBASE_URL) + "/sensor_data.json";

      String jsonData = "{";
      time_t now_epoch;
      time(&now_epoch);
      jsonData += "\"time\":" + String((long)now_epoch) + ",";
      jsonData += "\"temperature\":" + String(temp) + ",";
      jsonData += "\"humidity\":" + String(hum) + ",";
      jsonData += "\"AQI\":" + String(AQI) + ",";
      jsonData += "\"TVOC\":" + String(TVOC) + ",";
      jsonData += "\"eCO2\":" + String(eCO2) + ",";
      jsonData += "\"pir\":" + String(pirState) + ",";
      jsonData += "\"ir\":" + String(irDetected) + ",";
      jsonData += "\"fan\":" + String(fanStatus) + ",";
      jsonData += "\"servo\":" + String(servoPos);
      jsonData += "}";

      WiFiClientSecure client;
      client.setInsecure();

      HTTPClient http;
      http.begin(client, url);
      http.addHeader("Content-Type", "application/json");
      http.setTimeout(3000); // 3s max to prevent Blynk heartbeat timeout

      int code = http.POST(jsonData);

      Serial.print("Firebase Code: ");
      Serial.println(code);

      http.end();

      Blynk.run(); // Restore heartbeat after slow HTTP
    }
  }
}