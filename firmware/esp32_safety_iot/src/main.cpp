#include <Arduino.h>
#include <Wire.h>
#include <HX711.h>
#include <Adafruit_PN532.h>
#include <Adafruit_NeoPixel.h>
#include <ArduinoJson.h>

#include "agv_config.h"
#include "motor_can.h"
#include "security.h"

using namespace agv;

static HX711 loadScale;
static Adafruit_PN532 nfc(kPinI2cSda, kPinI2cScl);
static Adafruit_NeoPixel statusRing(24, kPinLedStrip, NEO_GRB + NEO_KHZ800);
static MotorCanBus canBus;
static SecurityManager secMgr("agv200-dev-hmac-secret-key-2026");

static RobotState currentState = RobotState::IDLE;
static WheelOdometry wheelOdom{};
static float cmdLinearMps = 0.0f;
static float cmdAngularRps = 0.0f;
static float actualLinearMps = 0.0f;
static float payloadKg = 0.0f;
static bool lockEngaged = true;
static uint32_t lastCmdMs = 0;
static uint64_t txSeq = 0;

static float readUltrasonicM(int idx) {
    digitalWrite(kSonarTrigPins[idx], LOW);
    delayMicroseconds(2);
    digitalWrite(kSonarTrigPins[idx], HIGH);
    delayMicroseconds(10);
    digitalWrite(kSonarTrigPins[idx], LOW);
    long duration = pulseIn(kSonarEchoPins[idx], HIGH, 20000);
    if (duration <= 0) return 4.5f;
    return (duration * 0.000343f) * 0.5f;
}

static void setRingColor(uint8_t r, uint8_t g, uint8_t b) {
    for (int i = 0; i < statusRing.numPixels(); ++i) {
        statusRing.setPixelColor(i, statusRing.Color(r, g, b));
    }
    statusRing.show();
}

static void setSolenoidUnlocked(bool unlock) {
    lockEngaged = !unlock;
    digitalWrite(kPinSolenoidGate, unlock ? HIGH : LOW);
}

static void processJetsonCommand(const String& line) {
    JsonDocument doc;
    if (deserializeJson(doc, line) != DeserializationError::Ok) return;

    const char* payload = doc["payload"] | "";
    const char* sig     = doc["hmac"]    | "";
    uint64_t nonce      = doc["nonce"]   | 0ULL;
    if (!secMgr.verifyMessage(String(payload), String(sig), nonce)) {
        return;  // Reject unsigned or replayed commands
    }

    JsonDocument cmd;
    if (deserializeJson(cmd, payload) != DeserializationError::Ok) return;

    const char* action = cmd["action"] | "vel";
    if (strcmp(action, "vel") == 0) {
        cmdLinearMps = constrain(cmd["v"] | 0.0f, -kMaxLinearMps, kMaxLinearMps);
        cmdAngularRps = constrain(cmd["w"] | 0.0f, -kMaxAngularRps, kMaxAngularRps);
        lastCmdMs = millis();
    } else if (strcmp(action, "unlock") == 0) {
        setSolenoidUnlocked(true);
        currentState = RobotState::UNLOCKED_DELIVERY;
    } else if (strcmp(action, "lock") == 0) {
        setSolenoidUnlocked(false);
        currentState = RobotState::IDLE;
    } else if (strcmp(action, "estop") == 0) {
        cmdLinearMps = 0.0f;
        cmdAngularRps = 0.0f;
        canBus.emergencyBrake();
        currentState = RobotState::ESTOP_FAULT;
    }
}

void setup() {
    Serial.begin(921600);
    Wire.begin(kPinI2cSda, kPinI2cScl);

    pinMode(kPinDoorReed, INPUT_PULLUP);
    pinMode(kPinEstopSense, INPUT);
    pinMode(kPinSolenoidGate, OUTPUT);
    setSolenoidUnlocked(false);

    for (int i = 0; i < 4; ++i) {
        pinMode(kSonarTrigPins[i], OUTPUT);
        pinMode(kSonarEchoPins[i], INPUT);
    }

    statusRing.begin();
    statusRing.setBrightness(64);
    setRingColor(0, 180, 255);

    loadScale.begin(kPinHx711Dout, kPinHx711Sck);
    loadScale.set_scale(2280.0f);  // Calibrated factor for 4x100kg combiner
    loadScale.tare();

    nfc.begin();
    nfc.SAMConfig();
    canBus.begin();
    lastCmdMs = millis();
}

void loop() {
    static uint32_t lastControlMs = 0;
    static uint32_t lastTelemMs = 0;
    const uint32_t now = millis();

    while (Serial.available()) {
        String line = Serial.readStringUntil('\n');
        line.trim();
        if (line.length() > 0) processJetsonCommand(line);
    }

    // 50 Hz Deterministic Control & Safety Loop
    if (now - lastControlMs >= 20) {
        const float dt = (now - lastControlMs) * 0.001f;
        lastControlMs = now;

        const bool hwEstop = (digitalRead(kPinEstopSense) == HIGH);
        const bool doorOpen = (digitalRead(kPinDoorReed) == HIGH);
        const bool linkTimeout = (now - lastCmdMs > kCmdWatchdogMs);

        float minSonarM = 4.5f;
        for (int i = 0; i < 4; ++i) {
            minSonarM = min(minSonarM, readUltrasonicM(i));
        }

        if (hwEstop) {
            currentState = RobotState::ESTOP_FAULT;
            actualLinearMps = 0.0f;
            canBus.emergencyBrake();
            setRingColor(255, 20, 20);
        } else if (lockEngaged && doorOpen) {
            currentState = RobotState::TAMPER_ALERT;
            actualLinearMps = 0.0f;
            canBus.emergencyBrake();
            setRingColor(255, 0, 180);
        } else if (minSonarM < kSonarStopDistM && cmdLinearMps > 0.0f) {
            currentState = RobotState::OBSTACLE_HOLD;
            actualLinearMps = 0.0f;
            canBus.emergencyBrake();
            setRingColor(255, 160, 0);
        } else {
            const float targetV = linkTimeout ? 0.0f : cmdLinearMps;
            const float targetW = linkTimeout ? 0.0f : cmdAngularRps;
            // Inertia-aware acceleration limiter for 200 kg payload
            const float maxDelta = kMaxAccelMps2 * dt;
            actualLinearMps += constrain(targetV - actualLinearMps, -maxDelta, maxDelta);
            canBus.sendDifferentialVelocity(actualLinearMps, targetW);
            currentState = (fabsf(actualLinearMps) > 0.02f) ? RobotState::NAVIGATING :
                           (lockEngaged ? RobotState::IDLE : RobotState::UNLOCKED_DELIVERY);
            setRingColor(lockEngaged ? 0 : 40, lockEngaged ? 190 : 255, lockEngaged ? 255 : 70);
        }

        canBus.pollFeedback(wheelOdom);

        // Non-blocking NFC scan when stationary & locked
        uint8_t uid[7]{};
        uint8_t uidLen = 0;
        if (lockEngaged && fabsf(actualLinearMps) < 0.02f &&
            nfc.readPassiveTargetID(PN532_MIFARE_ISO14443A, uid, &uidLen, 15)) {
            if (secMgr.authorizeNfcUid(uid, uidLen)) {
                setSolenoidUnlocked(true);
                currentState = RobotState::UNLOCKED_DELIVERY;
            }
        }
    }

    // 10 Hz Signed Telemetry Stream to Jetson Orin Nano
    if (now - lastTelemMs >= 100) {
        lastTelemMs = now;
        if (loadScale.is_ready()) {
            payloadKg = constrain(loadScale.get_units(1), 0.0f, 400.0f);
        }

        JsonDocument tdoc;
        tdoc["seq"] = ++txSeq;
        tdoc["state"] = static_cast<uint8_t>(currentState);
        tdoc["v_mps"] = actualLinearMps;
        tdoc["left_rpm"] = wheelOdom.left_rpm;
        tdoc["right_rpm"] = wheelOdom.right_rpm;
        tdoc["payload_kg"] = payloadKg;
        tdoc["locked"] = lockEngaged;
        tdoc["estop"] = (digitalRead(kPinEstopSense) == HIGH);

        String body;
        serializeJson(tdoc, body);
        JsonDocument envelope;
        envelope["payload"] = body;
        envelope["hmac"] = secMgr.signMessage(body);
        serializeJson(envelope, Serial);
        Serial.println();
    }
}
