#pragma once

#include <Arduino.h>
#include <driver/twai.h>
#include "agv_config.h"

namespace agv {

struct WheelOdometry {
    float left_rpm = 0.0f;
    float right_rpm = 0.0f;
    float left_current_a = 0.0f;
    float right_current_a = 0.0f;
    float motor_temp_c = 28.0f;
};

class MotorCanBus {
public:
    bool begin() {
        twai_general_config_t g_cfg = TWAI_GENERAL_CONFIG_DEFAULT(
            static_cast<gpio_num_t>(kPinCanTx),
            static_cast<gpio_num_t>(kPinCanRx),
            TWAI_MODE_NORMAL
        );
        twai_timing_config_t t_cfg = TWAI_TIMING_CONFIG_1MBITS();
        twai_filter_config_t f_cfg = TWAI_FILTER_CONFIG_ACCEPT_ALL();
        if (twai_driver_install(&g_cfg, &t_cfg, &f_cfg) != ESP_OK) return false;
        return twai_start() == ESP_OK;
    }

    // Convert robot (v, omega) to left/right wheel angular velocity & send over CAN
    bool sendDifferentialVelocity(float linear_mps, float angular_rps) {
        const float v_left = linear_mps - (angular_rps * kWheelBaseM * 0.5f);
        const float v_right = linear_mps + (angular_rps * kWheelBaseM * 0.5f);

        const float rpm_left = (v_left / (2.0f * PI * kWheelRadiusM)) * 60.0f;
        const float rpm_right = (v_right / (2.0f * PI * kWheelRadiusM)) * 60.0f;

        return sendRpmFrame(kCanIdLeftDriveCmd, rpm_left) &&
               sendRpmFrame(kCanIdRightDriveCmd, rpm_right);
    }

    void emergencyBrake() {
        sendRpmFrame(kCanIdLeftDriveCmd, 0.0f);
        sendRpmFrame(kCanIdRightDriveCmd, 0.0f);
    }

    void pollFeedback(WheelOdometry& odom) {
        twai_message_t msg;
        while (twai_receive(&msg, 0) == ESP_OK) {
            if (msg.identifier == kCanIdLeftDriveStat && msg.data_length_code >= 8) {
                memcpy(&odom.left_rpm, &msg.data[0], 4);
                memcpy(&odom.left_current_a, &msg.data[4], 4);
            } else if (msg.identifier == kCanIdRightDriveStat && msg.data_length_code >= 8) {
                memcpy(&odom.right_rpm, &msg.data[0], 4);
                memcpy(&odom.right_current_a, &msg.data[4], 4);
            }
        }
    }

private:
    bool sendRpmFrame(uint32_t can_id, float target_rpm) {
        twai_message_t msg{};
        msg.identifier = can_id;
        msg.data_length_code = 4;
        memcpy(msg.data, &target_rpm, sizeof(float));
        return twai_transmit(&msg, pdMS_TO_TICKS(5)) == ESP_OK;
    }
};

}  // namespace agv
