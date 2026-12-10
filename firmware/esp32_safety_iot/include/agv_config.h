#pragma once

#include <Arduino.h>

namespace agv {

// Mechanical & Kinematic Constants (200 kg Payload Platform)
constexpr float kMaxPayloadKg      = 200.0f;
constexpr float kGrossMassKg       = 265.0f;
constexpr float kWheelRadiusM      = 0.10f;   // 200mm PU wheel
constexpr float kWheelBaseM        = 0.64f;   // 640mm track width
constexpr float kMaxLinearMps      = 1.50f;
constexpr float kMaxAngularRps     = 1.20f;
constexpr float kMaxAccelMps2      = 0.50f;   // Inertia-safe ramp for 200kg load
constexpr float kSonarStopDistM    = 0.55f;   // Hard ultrasonic stop threshold
constexpr uint32_t kCmdWatchdogMs  = 500;     // Auto-stop if Jetson link drops

// ESP32-S3 Pin Assignments (Matches hardware/wiring_harness.csv)
constexpr int kPinCanTx          = 4;
constexpr int kPinCanRx          = 5;
constexpr int kPinI2cSda         = 8;
constexpr int kPinI2cScl         = 9;
constexpr int kPinHx711Dout      = 12;
constexpr int kPinHx711Sck       = 13;
constexpr int kPinDoorReed       = 14;      // LOW = Door Closed
constexpr int kPinEstopSense     = 15;      // HIGH = Hardware E-Stop Engaged
constexpr int kPinUartJetsonTx   = 17;
constexpr int kPinUartJetsonRx   = 18;
constexpr int kPinSolenoidGate   = 21;      // IRLZ44N MOSFET Gate
constexpr int kPinLedStrip       = 38;      // WS2812B Data

// 4x JSN-SR04T Ultrasonic Pins
constexpr int kSonarTrigPins[4]  = {39, 41, 45, 47};
constexpr int kSonarEchoPins[4]  = {40, 42, 46, 48};

// CAN Bus Node IDs (1 Mbps TWAI)
constexpr uint32_t kCanIdLeftDriveCmd   = 0x201;
constexpr uint32_t kCanIdRightDriveCmd  = 0x202;
constexpr uint32_t kCanIdLeftDriveStat  = 0x211;
constexpr uint32_t kCanIdRightDriveStat = 0x212;
constexpr uint32_t kCanIdBmsTelemetry   = 0x301;

enum class RobotState : uint8_t {
    IDLE = 0,
    NAVIGATING = 1,
    OBSTACLE_HOLD = 2,
    ARRIVED_LOCKED = 3,
    UNLOCKED_DELIVERY = 4,
    ESTOP_FAULT = 5,
    TAMPER_ALERT = 6
};

}  // namespace agv
