#include <stdio.h>
#include <string.h>

#include "input.h"

static int failures;
static const char *current_test;

#define CHECK(condition)                                                                     \
    do {                                                                                     \
        if (!(condition)) {                                                                  \
            failures++;                                                                      \
            printf("  FAIL %s (%s:%d): %s\n", current_test, __FILE__, __LINE__, #condition); \
        }                                                                                    \
    } while (0)

#define RUN(test)                       \
    do {                                \
        int before = failures;          \
        current_test = #test;           \
        test();                         \
        printf("%s %s\n", failures == before ? "ok  " : "FAIL", #test); \
    } while (0)

#define BYTES(...) ((const uint8_t[]){__VA_ARGS__})
#define COUNT(...) (sizeof(BYTES(__VA_ARGS__)))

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
    CHECK(len <= sizeof m->tx);
    if (len > sizeof m->tx)
        return;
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

static bool tx_is(const uint8_t *bytes, size_t len)
{
    return m.tx_len == len && memcmp(m.tx, bytes, len) == 0;
}

static bool replied(uint8_t cmd, uint8_t seq)
{
    return m.tx[3] == cmd && m.tx[4] == seq;
}

static bool nacked(uint8_t seq, uint8_t code)
{
    return replied(DECK_NACK, seq) && m.tx[5] == code;
}

static void test_crc(void)
{
    const uint8_t check[] = "123456789";
    CHECK(deck_crc16(check, 9) == 0x29B1);
    CHECK(deck_crc32(check, 9) == 0xCBF43926);
    CHECK(deck_crc32(check, 0) == 0);
}

static void test_encode_matches_document(void)
{
    uint8_t out[16];
    const uint8_t hello[] = {0xAA, 0x00, 0x00, 0x01, 0x01, 0xD0, 0xA7};
    const uint8_t brightness[] = {0xAA, 0x01, 0x00, 0x21, 0x05, 0x50, 0xAB, 0xAF};
    CHECK(deck_encode(out, DECK_HELLO, 1, NULL, 0) == sizeof hello);
    CHECK(memcmp(out, hello, sizeof hello) == 0);
    CHECK(deck_encode(out, DECK_SET_BRIGHTNESS, 5, BYTES(80), 1) == sizeof brightness);
    CHECK(memcmp(out, brightness, sizeof brightness) == 0);
}

static const uint8_t KEY_FRAME[] = {0xAA, 0x02, 0x00, 0x90, 0x07, 0x03, 0x01, 0x2D, 0x83};

static int feed(deck_parser *parser, const uint8_t *data, size_t len, uint32_t now_ms, deck_packet *last)
{
    int seen = 0;
    while (len) {
        size_t used = deck_parser_write(parser, data, len, now_ms);
        data += used;
        len -= used;
        while (deck_parser_read(parser, last))
            seen++;
    }
    return seen;
}

static void test_parser_resyncs(void)
{
    static deck_parser parser;
    deck_packet packet;
    const uint8_t noise[] = {0x00, 0xAA, 0xFF, 0xFF, 0x13, 0xAA, 0x02, 0x00};
    uint8_t broken[sizeof KEY_FRAME];
    memcpy(broken, KEY_FRAME, sizeof KEY_FRAME);
    broken[5] ^= 0x01;
    memset(&parser, 0, sizeof parser);

    CHECK(feed(&parser, noise, sizeof noise, 0, &packet) == 0);
    CHECK(feed(&parser, broken, sizeof broken, 0, &packet) == 0);
    CHECK(feed(&parser, KEY_FRAME, 4, 0, &packet) == 0);
    CHECK(deck_parser_write(&parser, KEY_FRAME + 4, sizeof KEY_FRAME - 4, 50) == sizeof KEY_FRAME - 4);
    CHECK(deck_parser_read(&parser, &packet));
    CHECK(packet.cmd == DECK_KEY_EVENT && packet.seq == 7 && packet.len == 2);
    CHECK(packet.payload[0] == 3 && packet.payload[1] == 1);
    CHECK(!deck_parser_read(&parser, &packet));
}

static void test_parser_reads_back_to_back_packets(void)
{
    static deck_parser parser;
    deck_packet packet;
    uint8_t stream[sizeof KEY_FRAME * 3];
    for (int i = 0; i < 3; i++)
        memcpy(stream + i * sizeof KEY_FRAME, KEY_FRAME, sizeof KEY_FRAME);
    memset(&parser, 0, sizeof parser);
    CHECK(feed(&parser, stream, sizeof stream, 0, &packet) == 3);
}

static void test_parser_handles_input_larger_than_buffer(void)
{
    static deck_parser parser;
    static uint8_t stream[DECK_MAX_FRAME * 3];
    deck_packet packet;
    uint8_t payload[DECK_MAX_PAYLOAD];
    memset(payload, 0xAA, sizeof payload);
    memset(&parser, 0, sizeof parser);
    size_t size = 0;
    for (uint8_t seq = 0; seq < 3; seq++)
        size += deck_encode(stream + size, DECK_ICON_DATA, seq, payload, sizeof payload);
    CHECK(feed(&parser, stream, size, 0, &packet) == 3);
    CHECK(packet.seq == 2 && packet.len == DECK_MAX_PAYLOAD);
}

static void test_parser_drops_stalled_packet(void)
{
    static deck_parser parser;
    deck_packet packet;
    memset(&parser, 0, sizeof parser);
    CHECK(feed(&parser, KEY_FRAME, 4, 0, &packet) == 0);
    CHECK(feed(&parser, KEY_FRAME + 4, sizeof KEY_FRAME - 4, 101, &packet) == 0);
    CHECK(feed(&parser, KEY_FRAME, sizeof KEY_FRAME, 102, &packet) == 1);
}

static void test_hello_returns_info(void)
{
    start();
    send(DECK_HELLO, 1, NULL, 0);
    CHECK(replied(DECK_INFO, 1));
    CHECK(m.tx_len == DECK_OVERHEAD + DECK_INFO_BYTES);
    CHECK(memcmp(m.tx + 5, BYTES(0, 0, 1, 0, 8, 2, 120, 0, 120, 0), DECK_INFO_BYTES) == 0);
    CHECK(m.resets == 1 && !m.waiting);
}

static void test_duplicate_is_answered_without_running_again(void)
{
    start();
    send(DECK_SET_BRIGHTNESS, 5, BYTES(80), 1);
    send(DECK_SET_BRIGHTNESS, 5, BYTES(80), 1);
    CHECK(m.brightness == 80 && m.brightness_calls == 1 && m.writes == 2);
    CHECK(replied(DECK_ACK, 5));
    send(DECK_SET_BRIGHTNESS, 6, BYTES(40), 1);
    CHECK(m.brightness == 40 && m.brightness_calls == 2);
}

static void test_hello_is_never_a_duplicate(void)
{
    start();
    send(DECK_PING, 1, NULL, 0);
    send(DECK_HELLO, 1, NULL, 0);
    CHECK(replied(DECK_INFO, 1));
    send(DECK_HELLO, 1, NULL, 0);
    CHECK(m.resets == 2);
    send(DECK_PING, 1, NULL, 0);
    CHECK(replied(DECK_ACK, 1));
}

static uint8_t send_icon(uint8_t key, uint32_t crc, uint8_t seq)
{
    const uint8_t begin[9] = {key, DECK_ICON_BYTES & 0xFF, DECK_ICON_BYTES >> 8, 0, 0, (uint8_t)crc, (uint8_t)(crc >> 8), (uint8_t)(crc >> 16), (uint8_t)(crc >> 24)};
    send(DECK_ICON_BEGIN, seq, begin, sizeof begin);
    CHECK(replied(DECK_ACK, seq));
    for (uint32_t offset = 0; offset < DECK_ICON_BYTES; offset += 1016) {
        uint8_t chunk[DECK_MAX_PAYLOAD] = {(uint8_t)offset, (uint8_t)(offset >> 8), (uint8_t)(offset >> 16), 0};
        uint16_t count = DECK_ICON_BYTES - offset < 1016 ? (uint16_t)(DECK_ICON_BYTES - offset) : 1016;
        memcpy(chunk + 4, icon + offset, count);
        send(DECK_ICON_DATA, ++seq, chunk, (uint16_t)(count + 4));
        CHECK(replied(DECK_ACK, seq));
    }
    send(DECK_ICON_END, ++seq, &key, 1);
    return seq;
}

static void test_icon_transfer(void)
{
    start();
    for (size_t i = 0; i < sizeof icon; i++)
        icon[i] = (uint8_t)(i * 7 + 3);
    uint32_t crc = deck_crc32(icon, sizeof icon);

    uint8_t seq = send_icon(5, crc, 10);
    CHECK(replied(DECK_ACK, seq));
    CHECK(m.draws == 1 && m.drawn_key == 5 && m.first_pixel == 3);

    seq = send_icon(2, crc ^ 1, 100);
    CHECK(nacked(seq, DECK_ERR_ICON_CRC));
    CHECK(m.draws == 1);
}

static void test_errors(void)
{
    start();
    send(0x7F, 1, NULL, 0);
    CHECK(nacked(1, DECK_ERR_UNKNOWN_CMD));
    send(DECK_SET_BRIGHTNESS, 2, BYTES(101), 1);
    CHECK(nacked(2, DECK_ERR_FORMAT));
    send(DECK_KNOB_VALUE, 3, BYTES(2, 50), 2);
    CHECK(nacked(3, DECK_ERR_RANGE));
    send(DECK_KNOB_VALUE, 4, BYTES(1, DECK_KNOB_HIDE), 2);
    CHECK(replied(DECK_ACK, 4));
    CHECK(m.knob == 1 && m.knob_value == DECK_KNOB_HIDE);
    send(DECK_ICON_DATA, 5, BYTES(0, 0, 0, 0, 1), 5);
    CHECK(nacked(5, DECK_ERR_ICON_ORDER));
    send(DECK_ICON_BEGIN, 6, BYTES(8, 0x80, 0x70, 0, 0, 0, 0, 0, 0), 9);
    CHECK(nacked(6, DECK_ERR_RANGE));
    send(DECK_ICON_BEGIN, 7, BYTES(0, 0x80, 0x70, 0, 0, 0, 0, 0, 0), 9);
    CHECK(replied(DECK_ACK, 7));
    send(DECK_ICON_DATA, 8, BYTES(4, 0, 0, 0, 1), 5);
    CHECK(nacked(8, DECK_ERR_ICON_ORDER));
    send(DECK_ICON_END, 9, BYTES(0), 1);
    CHECK(nacked(9, DECK_ERR_ICON_CRC));
    CHECK(m.draws == 0);
}

static void test_waiting_screen(void)
{
    start();
    deck_device_tick(&dev, 5000);
    CHECK(m.waiting);
    uint8_t frame[DECK_OVERHEAD];
    deck_device_rx(&dev, frame, deck_encode(frame, DECK_PING, 1, NULL, 0), 5000);
    CHECK(!m.waiting);
    deck_device_tick(&dev, 8000);
    CHECK(!m.waiting);
    deck_device_tick(&dev, 8001);
    CHECK(m.waiting);
}

static void test_events_match_document(void)
{
    start();
    dev.seq = 6;
    deck_device_key(&dev, 3, true);
    CHECK(tx_is(KEY_FRAME, sizeof KEY_FRAME));
    deck_device_knob(&dev, 0, DECK_KNOB_ROTATE, -2);
    CHECK(tx_is(BYTES(0xAA, 0x03, 0x00, 0x91, 0x08, 0x00, 0x00, 0xFE, 0x85, 0x2E), 10));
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
    deck_buttons buttons;
    deck_buttons_init(&buttons, 0);
    changes = 0;
    const uint16_t bounce[] = {0x08, 0x00, 0x08, 0x00, 0x08};
    for (uint32_t ms = 0; ms < 5; ms++)
        deck_buttons_update(&buttons, bounce[ms], ms, on_button, NULL);
    for (uint32_t ms = 5; ms < 14; ms++)
        deck_buttons_update(&buttons, 0x08, ms, on_button, NULL);
    CHECK(changes == 0);
    deck_buttons_update(&buttons, 0x08, 14, on_button, NULL);
    CHECK(changes == 1 && last_index == 3 && last_down);
    deck_buttons_update(&buttons, 0x08, 500, on_button, NULL);
    CHECK(changes == 1);

    deck_buttons_update(&buttons, 0x00, 600, on_button, NULL);
    deck_buttons_update(&buttons, 0x08, 605, on_button, NULL);
    deck_buttons_update(&buttons, 0x00, 606, on_button, NULL);
    deck_buttons_update(&buttons, 0x00, 615, on_button, NULL);
    CHECK(changes == 1);
    deck_buttons_update(&buttons, 0x00, 616, on_button, NULL);
    CHECK(changes == 2 && last_index == 3 && !last_down);
}

static void test_buttons_are_independent(void)
{
    deck_buttons buttons;
    deck_buttons_init(&buttons, 0);
    changes = 0;
    deck_buttons_update(&buttons, 0x8001, 0, on_button, NULL);
    deck_buttons_update(&buttons, 0x8001, 10, on_button, NULL);
    CHECK(changes == 2 && last_index == 15 && last_down);
    deck_buttons_update(&buttons, 0x8000, 20, on_button, NULL);
    deck_buttons_update(&buttons, 0x8000, 30, on_button, NULL);
    CHECK(changes == 3 && last_index == 0 && !last_down);
}

static void test_button_held_at_start_is_not_an_event(void)
{
    deck_buttons buttons;
    deck_buttons_init(&buttons, 0x04);
    changes = 0;
    deck_buttons_update(&buttons, 0x04, 0, on_button, NULL);
    deck_buttons_update(&buttons, 0x04, 100, on_button, NULL);
    CHECK(changes == 0);
    deck_buttons_update(&buttons, 0x00, 200, on_button, NULL);
    deck_buttons_update(&buttons, 0x00, 210, on_button, NULL);
    CHECK(changes == 1 && last_index == 2 && !last_down);
}

static void test_buttons_survive_timer_wraparound(void)
{
    deck_buttons buttons;
    deck_buttons_init(&buttons, 0);
    changes = 0;
    deck_buttons_update(&buttons, 0x01, 0xFFFFFFFC, on_button, NULL);
    deck_buttons_update(&buttons, 0x01, 0x00000005, on_button, NULL);
    CHECK(changes == 0);
    deck_buttons_update(&buttons, 0x01, 0x00000006, on_button, NULL);
    CHECK(changes == 1);
}

static void turn(deck_encoder *encoder, const uint8_t *ab, size_t count)
{
    for (size_t i = 0; i < count; i++)
        deck_encoder_update(encoder, ab[i] >> 1, ab[i] & 1);
}

#define TURN(encoder, ...) turn(encoder, BYTES(__VA_ARGS__), COUNT(__VA_ARGS__))

static void test_encoder_counts_detents(void)
{
    deck_encoder encoder;
    deck_encoder_init(&encoder, 0);
    TURN(&encoder, 2, 3, 1, 0, 2, 3);
    CHECK(deck_encoder_take(&encoder) == 3);
    CHECK(deck_encoder_take(&encoder) == 0);
    TURN(&encoder, 2, 0, 1, 3);
    CHECK(deck_encoder_take(&encoder) == -2);
}

static void test_encoder_ignores_b_at_detent(void)
{
    deck_encoder encoder;
    deck_encoder_init(&encoder, 1);
    TURN(&encoder, 3, 2, 3, 2, 3, 2);
    CHECK(deck_encoder_take(&encoder) == 0);
    TURN(&encoder, 0);
    CHECK(deck_encoder_take(&encoder) == -1);
    TURN(&encoder, 1, 0, 1, 0);
    CHECK(deck_encoder_take(&encoder) == 0);
}

static void test_encoder_bounce_on_a_cancels(void)
{
    deck_encoder encoder;
    deck_encoder_init(&encoder, 0);
    TURN(&encoder, 2, 0, 2, 0, 2);
    CHECK(deck_encoder_take(&encoder) == 1);
    TURN(&encoder, 0, 2, 0);
    CHECK(deck_encoder_take(&encoder) == -1);
}

static void test_encoder_take_is_clamped(void)
{
    deck_encoder encoder;
    deck_encoder_init(&encoder, 0);
    for (int i = 0; i < 100; i++)
        TURN(&encoder, 2, 3, 1, 0);
    CHECK(deck_encoder_take(&encoder) == 127);
    CHECK(deck_encoder_take(&encoder) == 73);
}

static void test_input_sends_key_and_knob_press(void)
{
    static deck_input input;
    deck_pins pins = {0, 0, 0, 0};
    start();
    deck_input_init(&input, &pins, 0);

    pins.keys_pressed = 1 << 3;
    deck_input_update(&input, &dev, &pins, 1);
    CHECK(m.writes == 0);
    deck_input_update(&input, &dev, &pins, 11);
    CHECK(m.writes == 1 && m.tx[3] == DECK_KEY_EVENT && m.tx[5] == 3 && m.tx[6] == 1);

    pins.knobs_pressed = 1 << 1;
    deck_input_update(&input, &dev, &pins, 30);
    deck_input_update(&input, &dev, &pins, 40);
    CHECK(m.writes == 2 && m.tx[3] == DECK_KNOB_EVENT);
    CHECK(m.tx[5] == 1 && m.tx[6] == DECK_KNOB_PRESS && m.tx[7] == 0);

    pins.knobs_pressed = 0;
    deck_input_update(&input, &dev, &pins, 50);
    deck_input_update(&input, &dev, &pins, 60);
    CHECK(m.writes == 3 && m.tx[5] == 1 && m.tx[6] == DECK_KNOB_RELEASE);
}

static void test_input_reports_rotation_in_batches(void)
{
    static deck_input input;
    deck_pins pins = {0, 0, 0, 0};
    const uint8_t clockwise[] = {2, 3, 1, 0};
    start();
    deck_input_init(&input, &pins, 0);

    for (uint32_t ms = 1; ms <= 6; ms++) {
        uint8_t ab = clockwise[(ms - 1) % 4];
        pins.knob_a_high = (uint8_t)(ab >> 1);
        pins.knob_b_high = (uint8_t)(ab & 1);
        deck_input_update(&input, &dev, &pins, ms);
    }
    CHECK(m.writes == 0);
    deck_input_update(&input, &dev, &pins, 20);
    CHECK(m.writes == 1 && m.tx[3] == DECK_KNOB_EVENT);
    CHECK(m.tx[5] == 0 && m.tx[6] == DECK_KNOB_ROTATE && (int8_t)m.tx[7] == 3);
    deck_input_update(&input, &dev, &pins, 40);
    CHECK(m.writes == 1);

    pins.knob_a_high |= 1 << 1;
    pins.knob_b_high |= 1 << 1;
    deck_input_update(&input, &dev, &pins, 41);
    deck_input_update(&input, &dev, &pins, 60);
    CHECK(m.writes == 2 && m.tx[5] == 1 && (int8_t)m.tx[7] == -1);
}

int main(void)
{
    RUN(test_crc);
    RUN(test_encode_matches_document);
    RUN(test_parser_resyncs);
    RUN(test_parser_reads_back_to_back_packets);
    RUN(test_parser_handles_input_larger_than_buffer);
    RUN(test_parser_drops_stalled_packet);
    RUN(test_hello_returns_info);
    RUN(test_duplicate_is_answered_without_running_again);
    RUN(test_hello_is_never_a_duplicate);
    RUN(test_icon_transfer);
    RUN(test_errors);
    RUN(test_waiting_screen);
    RUN(test_events_match_document);
    RUN(test_buttons_ignore_bounce);
    RUN(test_buttons_are_independent);
    RUN(test_button_held_at_start_is_not_an_event);
    RUN(test_buttons_survive_timer_wraparound);
    RUN(test_encoder_counts_detents);
    RUN(test_encoder_ignores_b_at_detent);
    RUN(test_encoder_bounce_on_a_cancels);
    RUN(test_encoder_take_is_clamped);
    RUN(test_input_sends_key_and_knob_press);
    RUN(test_input_reports_rotation_in_batches);
    printf("%s\n", failures ? "FAILED" : "all passed");
    return failures != 0;
}
