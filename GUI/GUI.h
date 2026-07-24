#ifndef __GUI_H
#define __GUI_H

#include "Adafruit_GFX.h"

typedef enum {
    MODE_PICTURE = 0,
    MODE_CALENDAR = 1,
    MODE_CLOCK = 2,
    MODE_CODEX = 3,
} display_mode_t;

typedef struct {
    uint8_t used_percent;    // 0-100, 0xFF when the provider did not report this window
    uint16_t window_minutes;
    uint32_t resets_at;      // local wall-clock timestamp, 0 when unavailable
} codex_limit_t;

typedef struct {
    codex_limit_t primary;
    codex_limit_t secondary;
    uint32_t synced_at;      // local wall-clock timestamp of the last bridge update
} codex_usage_t;

typedef struct {
    display_mode_t mode;
    uint16_t color;
    uint16_t width;
    uint16_t height;
    uint32_t timestamp;
    uint8_t week_start;  // 0: Sunday, 1: Monday
    int8_t temperature;
    uint16_t voltage;
    char ssid[20];
    codex_usage_t codex;
} gui_data_t;

void DrawGUI(gui_data_t* data, buffer_callback callback, void* callback_data);

#endif
