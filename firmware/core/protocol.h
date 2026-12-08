#ifndef DECK_PROTOCOL_H
#define DECK_PROTOCOL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define DECK_SOF 0xAA
#define DECK_MAX_PAYLOAD 1024
#define DECK_OVERHEAD 7
#define DECK_MAX_FRAME (DECK_MAX_PAYLOAD + DECK_OVERHEAD)
#define DECK_PROTOCOL_VERSION 0
#define DECK_RX_GAP_MS 100

enum {
    DECK_HELLO = 0x01,
    DECK_PING = 0x02,
    DECK_ICON_BEGIN = 0x10,
    DECK_ICON_DATA = 0x11,
    DECK_ICON_END = 0x12,
    DECK_KNOB_VALUE = 0x20,
    DECK_SET_BRIGHTNESS = 0x21,
    DECK_INFO = 0x81,
    DECK_KEY_EVENT = 0x90,
    DECK_KNOB_EVENT = 0x91,
    DECK_ACK = 0xF0,
    DECK_NACK = 0xF1,
};

enum {
    DECK_ERR_UNKNOWN_CMD = 0x01,
    DECK_ERR_FORMAT = 0x02,
    DECK_ERR_RANGE = 0x03,
    DECK_ERR_ICON_ORDER = 0x04,
    DECK_ERR_ICON_CRC = 0x05,
};

enum {
    DECK_KNOB_ROTATE = 0,
    DECK_KNOB_PRESS = 1,
    DECK_KNOB_RELEASE = 2,
    DECK_KNOB_HIDE = 255,
};

typedef struct {
    uint8_t cmd;
    uint8_t seq;
    uint16_t len;
    const uint8_t *payload;
} deck_packet;

typedef struct {
    uint8_t buf[DECK_MAX_FRAME];
    uint16_t len;
    uint16_t handed_out;
    uint32_t last_ms;
} deck_parser;

uint16_t deck_crc16(const uint8_t *data, size_t len);
uint32_t deck_crc32(const uint8_t *data, size_t len);
size_t deck_encode(uint8_t *out, uint8_t cmd, uint8_t seq, const uint8_t *payload, uint16_t len);

size_t deck_parser_write(deck_parser *parser, const uint8_t *data, size_t len, uint32_t now_ms);
bool deck_parser_read(deck_parser *parser, deck_packet *packet);

static inline uint16_t deck_get16(const uint8_t *p)
{
    return (uint16_t)(p[0] | p[1] << 8);
}

static inline uint32_t deck_get32(const uint8_t *p)
{
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

#endif
