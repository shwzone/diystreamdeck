#include "protocol.h"

#include <string.h>

uint16_t deck_crc16(const uint8_t *data, size_t len)
{
    uint16_t crc = 0xFFFF;
    while (len--) {
        crc ^= (uint16_t)(*data++ << 8);
        for (int bit = 0; bit < 8; bit++)
            crc = (crc & 0x8000) ? (uint16_t)(crc << 1 ^ 0x1021) : (uint16_t)(crc << 1);
    }
    return crc;
}

uint32_t deck_crc32(const uint8_t *data, size_t len)
{
    // ponytail: 표 없이 비트마다 계산한다. 아이콘 수신이 느리면 256칸 표나 esp_rom_crc32_le로 바꾼다.
    uint32_t crc = 0xFFFFFFFF;
    while (len--) {
        crc ^= *data++;
        for (int bit = 0; bit < 8; bit++)
            crc = (crc & 1) ? crc >> 1 ^ 0xEDB88320 : crc >> 1;
    }
    return ~crc;
}

size_t deck_encode(uint8_t *out, uint8_t cmd, uint8_t seq, const uint8_t *payload, uint16_t len)
{
    out[0] = DECK_SOF;
    out[1] = (uint8_t)len;
    out[2] = (uint8_t)(len >> 8);
    out[3] = cmd;
    out[4] = seq;
    if (len)
        memcpy(out + 5, payload, len);
    uint16_t crc = deck_crc16(out + 1, (size_t)len + 4);
    out[5 + len] = (uint8_t)crc;
    out[6 + len] = (uint8_t)(crc >> 8);
    return (size_t)len + DECK_OVERHEAD;
}

static void drop(deck_parser *parser, uint16_t count)
{
    parser->len -= count;
    memmove(parser->buf, parser->buf + count, parser->len);
}

static void scan(deck_parser *parser, deck_packet_fn on_packet, void *ctx)
{
    for (;;) {
        const uint8_t *start = memchr(parser->buf, DECK_SOF, parser->len);
        if (!start) {
            parser->len = 0;
            return;
        }
        drop(parser, (uint16_t)(start - parser->buf));
        if (parser->len < 3)
            return;
        uint16_t length = deck_get16(parser->buf + 1);
        if (length > DECK_MAX_PAYLOAD) {
            drop(parser, 1);
            continue;
        }
        uint16_t total = length + DECK_OVERHEAD;
        if (parser->len < total)
            return;
        if (deck_crc16(parser->buf + 1, (size_t)length + 4) != deck_get16(parser->buf + total - 2)) {
            drop(parser, 1);
            continue;
        }
        deck_packet packet = {parser->buf[3], parser->buf[4], length, parser->buf + 5};
        on_packet(ctx, &packet);
        drop(parser, total);
    }
}

void deck_parser_feed(deck_parser *parser, const uint8_t *data, size_t len, uint32_t now_ms, deck_packet_fn on_packet, void *ctx)
{
    if (parser->len && now_ms - parser->last_ms > DECK_RX_GAP_MS)
        parser->len = 0;
    parser->last_ms = now_ms;
    while (len--) {
        parser->buf[parser->len++] = *data++;
        scan(parser, on_packet, ctx);
    }
}
