#ifndef DECK_DEVICE_H
#define DECK_DEVICE_H

#include <stdbool.h>

#include "protocol.h"

#define DECK_KEYS 8
#define DECK_KNOBS 2
#define DECK_ICON_WIDTH 120
#define DECK_ICON_HEIGHT 120
#define DECK_ICON_BYTES (DECK_ICON_WIDTH * DECK_ICON_HEIGHT * 2)
#define DECK_IDLE_TIMEOUT_MS 3000
#define DECK_FIRMWARE_MAJOR 0
#define DECK_FIRMWARE_MINOR 1
#define DECK_FIRMWARE_PATCH 0
#define DECK_INFO_BYTES 10

typedef struct {
    void *ctx;
    void (*write)(void *ctx, const uint8_t *data, size_t len);
    void (*reset)(void *ctx);
    void (*draw_icon)(void *ctx, uint8_t key, const uint8_t *rgb565);
    void (*knob_value)(void *ctx, uint8_t knob, uint8_t value);
    void (*brightness)(void *ctx, uint8_t percent);
    void (*waiting)(void *ctx, bool waiting);
} deck_port;

typedef struct {
    deck_port port;
    deck_parser parser;
    uint32_t now_ms;
    uint32_t last_rx_ms;
    bool waiting;
    uint8_t seq;

    bool has_last;
    uint8_t last_cmd;
    uint8_t last_seq;
    uint8_t last_frame[DECK_OVERHEAD + DECK_INFO_BYTES];
    uint8_t last_len;

    bool receiving;
    uint8_t icon_key;
    uint32_t icon_crc;
    uint32_t icon_received;
    uint8_t icon[DECK_ICON_BYTES];
} deck_device;

void deck_device_init(deck_device *device, const deck_port *port);
void deck_device_rx(deck_device *device, const uint8_t *data, size_t len, uint32_t now_ms);
void deck_device_tick(deck_device *device, uint32_t now_ms);
void deck_device_key(deck_device *device, uint8_t key, bool down);
void deck_device_knob(deck_device *device, uint8_t knob, uint8_t kind, int8_t delta);

#endif
