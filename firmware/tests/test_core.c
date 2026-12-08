#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "buttons.h"
#include "device.h"
#include "encoder.h"

typedef struct {
    uint8_t tx[64];
    size_t tx_len;
    int writes;
    int resets;
    int draws;
    uint8_t drawn_key;
    uint8_t first_pixel;
    int knob;
    int knob_value;
    int brightness;
    int brightness_calls;
    bool waiting;
} mock;

static void mock_write(void *ctx, const uint8_t *data, size_t len)
{
    mock *m = ctx;
    assert(len <= sizeof m->tx);
    memcpy(m->tx, data, len);
    m->tx_len = len;
    m->writes++;
}

static void mock_reset(void *ctx)
{
    ((mock *)ctx)->resets++;
}

static void mock_draw(void *ctx, uint8_t key, const uint8_t *rgb565)
{
    mock *m = ctx;
    m->draws++;
    m->drawn_key = key;
    m->first_pixel = rgb565[0];
}

static void mock_knob(void *ctx, uint8_t knob, uint8_t value)
{
    mock *m = ctx;
    m->knob = knob;
    m->knob_value = value;
}

static void mock_brightness(void *ctx, uint8_t percent)
{
    mock *m = ctx;
    m->brightness = percent;
    m->brightness_calls++;
}

static void mock_waiting(void *ctx, bool waiting)
{
    ((mock *)ctx)->waiting = waiting;
}

static mock m;
static deck_device dev;
static uint8_t icon[DECK_ICON_BYTES];

static void start(void)
{
    memset(&m, 0, sizeof m);
    m.waiting = true;
    deck_port port = {&m, mock_write, mock_reset, mock_draw, mock_knob, mock_brightness, mock_waiting};
    deck_device_init(&dev, &port);
}

static void send(uint8_t cmd, uint8_t seq, const void *payload, uint16_t len)
{
    uint8_t frame[DECK_MAX_FRAME];
    size_t size = deck_encode(frame, cmd, seq, payload, len);
    deck_device_rx(&dev, frame, size, 0);
}

static void expect_tx(const uint8_t *bytes, size_t len)
{
    assert(m.tx_len == len && memcmp(m.tx, bytes, len) == 0);
}

#define EXPECT_TX(...) expect_tx((const uint8_t[]){__VA_ARGS__}, sizeof((const uint8_t[]){__VA_ARGS__}))

static void expect_reply(uint8_t cmd, uint8_t seq)
{
    assert(m.tx[3] == cmd && m.tx[4] == seq);
}

static void expect_nack(uint8_t seq, uint8_t code)
{
    expect_reply(DECK_NACK, seq);
    assert(m.tx[5] == code);
}

static void test_crc(void)
{
    const uint8_t check[] = "123456789";
    assert(deck_crc16(check, 9) == 0x29B1);
    assert(deck_crc32(check, 9) == 0xCBF43926);
}

static void test_encode_matches_document(void)
{
    uint8_t out[16];
    const uint8_t hello[] = {0xAA, 0x00, 0x00, 0x01, 0x01, 0xD0, 0xA7};
    const uint8_t brightness[] = {0xAA, 0x01, 0x00, 0x21, 0x05, 0x50, 0xAB, 0xAF};
    assert(deck_encode(out, DECK_HELLO, 1, NULL, 0) == sizeof hello && memcmp(out, hello, sizeof hello) == 0);
    assert(deck_encode(out, DECK_SET_BRIGHTNESS, 5, (const uint8_t[]){80}, 1) == sizeof brightness);
    assert(memcmp(out, brightness, sizeof brightness) == 0);
}

static int seen;
static deck_packet last;
static uint8_t last_payload[8];

static void collect(void *ctx, const deck_packet *packet)
{
    (void)ctx;
    seen++;
    last = *packet;
    memcpy(last_payload, packet->payload, packet->len);
}

static void test_parser_resyncs(void)
{
    static deck_parser parser;
    const uint8_t key[] = {0xAA, 0x02, 0x00, 0x90, 0x07, 0x03, 0x01, 0x2D, 0x83};
    const uint8_t noise[] = {0x00, 0xAA, 0xFF, 0xFF, 0x13, 0xAA, 0x02, 0x00};
    uint8_t broken[sizeof key];
    memcpy(broken, key, sizeof key);
    broken[5] ^= 0x01;

    seen = 0;
    deck_parser_feed(&parser, noise, sizeof noise, 0, collect, NULL);
    deck_parser_feed(&parser, broken, sizeof broken, 0, collect, NULL);
    assert(seen == 0);
    deck_parser_feed(&parser, key, 4, 0, collect, NULL);
    deck_parser_feed(&parser, key + 4, sizeof key - 4, 50, collect, NULL);
    assert(seen == 1 && last.cmd == DECK_KEY_EVENT && last.seq == 7 && last.len == 2);
    assert(last_payload[0] == 3 && last_payload[1] == 1);

    deck_parser_feed(&parser, key, sizeof key, 60, collect, NULL);
    deck_parser_feed(&parser, key, sizeof key, 60, collect, NULL);
    assert(seen == 3);
}

static void test_parser_drops_stalled_packet(void)
{
    static deck_parser parser;
    const uint8_t key[] = {0xAA, 0x02, 0x00, 0x90, 0x07, 0x03, 0x01, 0x2D, 0x83};
    seen = 0;
    deck_parser_feed(&parser, key, 4, 0, collect, NULL);
    deck_parser_feed(&parser, key + 4, sizeof key - 4, 101, collect, NULL);
    assert(seen == 0);
    deck_parser_feed(&parser, key, sizeof key, 102, collect, NULL);
    assert(seen == 1);
}

static void test_hello_returns_info(void)
{
    start();
    send(DECK_HELLO, 1, NULL, 0);
    expect_reply(DECK_INFO, 1);
    assert(m.tx_len == DECK_OVERHEAD + DECK_INFO_BYTES);
    const uint8_t info[] = {0, 0, 1, 0, 8, 2, 120, 0, 120, 0};
    assert(memcmp(m.tx + 5, info, sizeof info) == 0);
    assert(m.resets == 1 && !m.waiting);
}

static void test_duplicate_is_answered_without_running_again(void)
{
    start();
    send(DECK_SET_BRIGHTNESS, 5, (const uint8_t[]){80}, 1);
    send(DECK_SET_BRIGHTNESS, 5, (const uint8_t[]){80}, 1);
    assert(m.brightness == 80 && m.brightness_calls == 1 && m.writes == 2);
    expect_reply(DECK_ACK, 5);
    send(DECK_SET_BRIGHTNESS, 6, (const uint8_t[]){40}, 1);
    assert(m.brightness == 40 && m.brightness_calls == 2);
}

static void test_hello_is_never_a_duplicate(void)
{
    start();
    send(DECK_PING, 1, NULL, 0);
    send(DECK_HELLO, 1, NULL, 0);
    expect_reply(DECK_INFO, 1);
    send(DECK_HELLO, 1, NULL, 0);
    assert(m.resets == 2);
    send(DECK_PING, 1, NULL, 0);
    expect_reply(DECK_ACK, 1);
}

static uint8_t send_icon(uint8_t key, uint32_t crc, uint8_t seq)
{
    uint8_t begin[9] = {key, DECK_ICON_BYTES & 0xFF, DECK_ICON_BYTES >> 8, 0, 0, (uint8_t)crc, (uint8_t)(crc >> 8), (uint8_t)(crc >> 16), (uint8_t)(crc >> 24)};
    send(DECK_ICON_BEGIN, seq++, begin, sizeof begin);
    expect_reply(DECK_ACK, (uint8_t)(seq - 1));
    for (uint32_t offset = 0; offset < DECK_ICON_BYTES; offset += 1016) {
        uint8_t chunk[DECK_MAX_PAYLOAD] = {(uint8_t)offset, (uint8_t)(offset >> 8), (uint8_t)(offset >> 16), 0};
        uint16_t count = DECK_ICON_BYTES - offset < 1016 ? (uint16_t)(DECK_ICON_BYTES - offset) : 1016;
        memcpy(chunk + 4, icon + offset, count);
        send(DECK_ICON_DATA, seq++, chunk, (uint16_t)(count + 4));
        expect_reply(DECK_ACK, (uint8_t)(seq - 1));
    }
    send(DECK_ICON_END, seq, &key, 1);
    return seq;
}

static void test_icon_transfer(void)
{
    start();
    for (size_t i = 0; i < sizeof icon; i++)
        icon[i] = (uint8_t)(i * 7 + 3);
    uint32_t crc = deck_crc32(icon, sizeof icon);

    uint8_t seq = send_icon(5, crc, 10);
    expect_reply(DECK_ACK, seq);
    assert(m.draws == 1 && m.drawn_key == 5 && m.first_pixel == 3);

    seq = send_icon(2, crc ^ 1, 100);
    expect_nack(seq, DECK_ERR_ICON_CRC);
    assert(m.draws == 1);
}

static void test_errors(void)
{
    start();
    send(0x7F, 1, NULL, 0);
    expect_nack(1, DECK_ERR_UNKNOWN_CMD);
    send(DECK_SET_BRIGHTNESS, 2, (const uint8_t[]){101}, 1);
    expect_nack(2, DECK_ERR_FORMAT);
    send(DECK_KNOB_VALUE, 3, (const uint8_t[]){2, 50}, 2);
    expect_nack(3, DECK_ERR_RANGE);
    send(DECK_KNOB_VALUE, 4, (const uint8_t[]){1, DECK_KNOB_HIDE}, 2);
    expect_reply(DECK_ACK, 4);
    assert(m.knob == 1 && m.knob_value == DECK_KNOB_HIDE);
    send(DECK_ICON_DATA, 5, (const uint8_t[]){0, 0, 0, 0, 1}, 5);
    expect_nack(5, DECK_ERR_ICON_ORDER);
    send(DECK_ICON_BEGIN, 6, (const uint8_t[]){8, 0x80, 0x70, 0, 0, 0, 0, 0, 0}, 9);
    expect_nack(6, DECK_ERR_RANGE);
    send(DECK_ICON_BEGIN, 7, (const uint8_t[]){0, 0x80, 0x70, 0, 0, 0, 0, 0, 0}, 9);
    expect_reply(DECK_ACK, 7);
    send(DECK_ICON_DATA, 8, (const uint8_t[]){4, 0, 0, 0, 1}, 5);
    expect_nack(8, DECK_ERR_ICON_ORDER);
    send(DECK_ICON_END, 9, (const uint8_t[]){0}, 1);
    expect_nack(9, DECK_ERR_ICON_CRC);
    assert(m.draws == 0);
}

static void test_waiting_screen(void)
{
    start();
    deck_device_tick(&dev, 5000);
    assert(m.waiting);
    uint8_t frame[DECK_OVERHEAD];
    deck_device_rx(&dev, frame, deck_encode(frame, DECK_PING, 1, NULL, 0), 5000);
    assert(!m.waiting);
    deck_device_tick(&dev, 8000);
    assert(!m.waiting);
    deck_device_tick(&dev, 8001);
    assert(m.waiting);
}

static void test_events_match_document(void)
{
    start();
    dev.seq = 6;
    deck_device_key(&dev, 3, true);
    EXPECT_TX(0xAA, 0x02, 0x00, 0x90, 0x07, 0x03, 0x01, 0x2D, 0x83);
    deck_device_knob(&dev, 0, DECK_KNOB_ROTATE, -2);
    EXPECT_TX(0xAA, 0x03, 0x00, 0x91, 0x08, 0x00, 0x00, 0xFE, 0x85, 0x2E);
}

static int changes;
static int last_index;
static bool last_down;

static void on_button(void *ctx, uint8_t index, bool down)
{
    (void)ctx;
    changes++;
    last_index = index;
    last_down = down;
}

static void test_buttons_ignore_bounce(void)
{
    static deck_buttons buttons;
    changes = 0;
    const uint16_t bounce[] = {0x08, 0x00, 0x08, 0x00, 0x08};
    for (uint32_t ms = 0; ms < 5; ms++)
        deck_buttons_update(&buttons, bounce[ms], ms, on_button, NULL);
    for (uint32_t ms = 5; ms < 14; ms++)
        deck_buttons_update(&buttons, 0x08, ms, on_button, NULL);
    assert(changes == 0);
    deck_buttons_update(&buttons, 0x08, 14, on_button, NULL);
    assert(changes == 1 && last_index == 3 && last_down);
    deck_buttons_update(&buttons, 0x08, 500, on_button, NULL);
    assert(changes == 1);

    deck_buttons_update(&buttons, 0x00, 600, on_button, NULL);
    deck_buttons_update(&buttons, 0x08, 605, on_button, NULL);
    deck_buttons_update(&buttons, 0x00, 606, on_button, NULL);
    deck_buttons_update(&buttons, 0x00, 615, on_button, NULL);
    assert(changes == 1);
    deck_buttons_update(&buttons, 0x00, 616, on_button, NULL);
    assert(changes == 2 && last_index == 3 && !last_down);
}

static void test_buttons_are_independent(void)
{
    static deck_buttons buttons;
    changes = 0;
    deck_buttons_update(&buttons, 0x201, 0, on_button, NULL);
    deck_buttons_update(&buttons, 0x201, 10, on_button, NULL);
    assert(changes == 2 && last_index == 9 && last_down);
    deck_buttons_update(&buttons, 0x200, 20, on_button, NULL);
    deck_buttons_update(&buttons, 0x200, 30, on_button, NULL);
    assert(changes == 3 && last_index == 0 && !last_down);
}

static void turn(deck_encoder *encoder, const uint8_t *states, size_t count)
{
    for (size_t i = 0; i < count; i++)
        deck_encoder_update(encoder, states[i] >> 1, states[i] & 1);
}

static void test_encoder_counts_detents(void)
{
    deck_encoder encoder;
    deck_encoder_init(&encoder, 0, 0);
    turn(&encoder, (const uint8_t[]){2, 3, 1, 0, 2, 3}, 6);
    assert(deck_encoder_take(&encoder) == 3);
    assert(deck_encoder_take(&encoder) == 0);
    turn(&encoder, (const uint8_t[]){2, 0, 1, 3}, 4);
    assert(deck_encoder_take(&encoder) == -2);
}

static void test_encoder_ignores_bounce_and_glitches(void)
{
    deck_encoder encoder;
    deck_encoder_init(&encoder, 0, 0);
    turn(&encoder, (const uint8_t[]){2, 0, 2, 0, 1, 0}, 6);
    assert(deck_encoder_take(&encoder) == 0);
    turn(&encoder, (const uint8_t[]){2, 3, 2, 3, 2, 3}, 6);
    assert(deck_encoder_take(&encoder) == 1);
    turn(&encoder, (const uint8_t[]){0, 3, 1, 0}, 4);
    assert(deck_encoder_take(&encoder) == 1);
}

static void test_encoder_take_is_clamped(void)
{
    deck_encoder encoder;
    deck_encoder_init(&encoder, 0, 0);
    for (int i = 0; i < 100; i++)
        turn(&encoder, (const uint8_t[]){2, 3, 1, 0}, 4);
    assert(deck_encoder_take(&encoder) == 127);
    assert(deck_encoder_take(&encoder) == 73);
}

int main(void)
{
    test_buttons_ignore_bounce();
    test_buttons_are_independent();
    test_encoder_counts_detents();
    test_encoder_ignores_bounce_and_glitches();
    test_encoder_take_is_clamped();
    test_crc();
    test_encode_matches_document();
    test_parser_resyncs();
    test_parser_drops_stalled_packet();
    test_hello_returns_info();
    test_duplicate_is_answered_without_running_again();
    test_hello_is_never_a_duplicate();
    test_icon_transfer();
    test_errors();
    test_waiting_screen();
    test_events_match_document();
    puts("ok");
    return 0;
}
