#pragma once

#include <Arduino.h>
#include <mbedtls/md.h>

namespace agv {

class SecurityManager {
public:
    explicit SecurityManager(const char* shared_key_hex)
        : key_len_(strlen(shared_key_hex)) {
        memcpy(secret_key_, shared_key_hex, min(key_len_, sizeof(secret_key_)));
    }

    // Compute HMAC-SHA256 hex digest using ESP32 hardware-accelerated mbedTLS
    String signMessage(const String& payload) const {
        uint8_t hmac_out[32];
        mbedtls_md_context_t ctx;
        mbedtls_md_init(&ctx);
        mbedtls_md_setup(&ctx, mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), 1);
        mbedtls_md_hmac_starts(&ctx, reinterpret_cast<const uint8_t*>(secret_key_), key_len_);
        mbedtls_md_hmac_update(&ctx, reinterpret_cast<const uint8_t*>(payload.c_str()), payload.length());
        mbedtls_md_hmac_finish(&ctx, hmac_out);
        mbedtls_md_free(&ctx);

        char hex[65];
        for (int i = 0; i < 32; ++i) {
            snprintf(hex + i * 2, 3, "%02x", hmac_out[i]);
        }
        hex[64] = '\0';
        return String(hex);
    }

    bool verifyMessage(const String& payload, const String& provided_sig, uint64_t nonce) {
        if (nonce <= last_rx_nonce_) {
            return false;  // Anti-replay rejection
        }
        String expected = signMessage(payload);
        // Constant-time comparison
        if (expected.length() != provided_sig.length()) {
            return false;
        }
        uint8_t diff = 0;
        for (size_t i = 0; i < expected.length(); ++i) {
            diff |= static_cast<uint8_t>(expected[i] ^ provided_sig[i]);
        }
        if (diff == 0) {
            last_rx_nonce_ = nonce;
            return true;
        }
        return false;
    }

    bool authorizeNfcUid(const uint8_t* uid, uint8_t uid_len) const {
        // Authorized courier/recipient NFC UIDs (stored in NVS flash in production)
        static const uint8_t kAllowedUids[2][4] = {
            {0x04, 0xA2, 0x3B, 0x91},
            {0x5A, 0x8F, 0x12, 0xC4}
        };
        if (uid_len != 4) return false;
        for (const auto& allowed : kAllowedUids) {
            if (memcmp(uid, allowed, 4) == 0) return true;
        }
        return false;
    }

private:
    char secret_key_[64]{};
    size_t key_len_ = 0;
    uint64_t last_rx_nonce_ = 0;
};

}  // namespace agv
