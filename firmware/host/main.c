#define _POSIX_C_SOURCE 200809L

#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include "device.h"

enum {
    REC_SERIAL = 'D',
    REC_KEY = 'K',
    REC_KNOB = 'N',
    REC_ICON = 'I',
    REC_KNOB_VALUE = 'V',
    REC_BRIGHTNESS = 'B',
    REC_WAITING = 'W',
    REC_RESET = 'Z',
};

#define REC_HEADER 3
#define REC_MAX_BODY 2048
#define TICK_MS 50

static void fail(const char *what)
{
    perror(what);
    exit(1);
}

static void put(const uint8_t *data, size_t len)
{
    while (len) {
        ssize_t written = write(STDOUT_FILENO, data, len);
        if (written < 0)
            fail("deck_host: write");
        data += written;
        len -= (size_t)written;
    }
}

static void emit(uint8_t type, const uint8_t *head, size_t head_len, const uint8_t *body, size_t body_len)
{
    size_t total = head_len + body_len;
    const uint8_t header[REC_HEADER] = {type, (uint8_t)total, (uint8_t)(total >> 8)};
    put(header, sizeof header);
    put(head, head_len);
    put(body, body_len);
}

static void port_write(void *ctx, const uint8_t *data, size_t len)
{
    (void)ctx;
    emit(REC_SERIAL, NULL, 0, data, len);
}

static void port_reset(void *ctx)
{
    (void)ctx;
    emit(REC_RESET, NULL, 0, NULL, 0);
}

static void port_draw_icon(void *ctx, uint8_t key, const uint8_t *rgb565)
{
    (void)ctx;
    emit(REC_ICON, &key, 1, rgb565, DECK_ICON_BYTES);
}

static void port_knob_value(void *ctx, uint8_t knob, uint8_t value)
{
    (void)ctx;
    const uint8_t body[] = {knob, value};
    emit(REC_KNOB_VALUE, body, sizeof body, NULL, 0);
}

static void port_brightness(void *ctx, uint8_t percent)
{
    (void)ctx;
    emit(REC_BRIGHTNESS, &percent, 1, NULL, 0);
}

static void port_waiting(void *ctx, bool waiting)
{
    (void)ctx;
    const uint8_t body = waiting;
    emit(REC_WAITING, &body, 1, NULL, 0);
}

static uint32_t now_ms(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) < 0)
        fail("deck_host: clock_gettime");
    return (uint32_t)(ts.tv_sec * 1000 + ts.tv_nsec / 1000000);
}

static deck_device device;

static void dispatch(uint8_t type, const uint8_t *body, size_t len)
{
    if (type == REC_SERIAL) {
        deck_device_rx(&device, body, len, now_ms());
    } else if (type == REC_KEY && len == 2) {
        deck_device_key(&device, body[0], body[1]);
    } else if (type == REC_KNOB && len == 3) {
        deck_device_knob(&device, body[0], body[1], (int8_t)body[2]);
    } else {
        fprintf(stderr, "deck_host: bad record type 0x%02X length %zu\n", type, len);
        exit(1);
    }
}

int main(void)
{
    static uint8_t buf[REC_HEADER + REC_MAX_BODY];
    size_t held = 0;
    const deck_port port = {NULL, port_write, port_reset, port_draw_icon, port_knob_value, port_brightness, port_waiting};

    deck_device_init(&device, &port);
    port_waiting(NULL, true);
    for (;;) {
        struct pollfd input = {STDIN_FILENO, POLLIN, 0};
        int ready = poll(&input, 1, TICK_MS);
        if (ready < 0)
            fail("deck_host: poll");
        if (ready > 0) {
            ssize_t got = read(STDIN_FILENO, buf + held, sizeof buf - held);
            if (got < 0)
                fail("deck_host: read");
            if (got == 0)
                return 0;
            held += (size_t)got;
            size_t at = 0;
            while (held - at >= REC_HEADER) {
                size_t len = deck_get16(buf + at + 1);
                if (len > REC_MAX_BODY) {
                    fprintf(stderr, "deck_host: record of %zu bytes exceeds %d\n", len, REC_MAX_BODY);
                    return 1;
                }
                if (held - at < REC_HEADER + len)
                    break;
                dispatch(buf[at], buf + at + REC_HEADER, len);
                at += REC_HEADER + len;
            }
            held -= at;
            memmove(buf, buf + at, held);
        }
        deck_device_tick(&device, now_ms());
    }
}
