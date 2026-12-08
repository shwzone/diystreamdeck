#include "device.h"

#include <string.h>

void deck_device_init(deck_device *device, const deck_port *port)
{
    memset(device, 0, sizeof *device);
    device->port = *port;
    device->waiting = true;
}

static void reply(deck_device *device, const deck_packet *request, uint8_t cmd, const uint8_t *payload, uint16_t len)
{
    device->last_len = (uint8_t)deck_encode(device->last_frame, cmd, request->seq, payload, len);
    device->last_cmd = request->cmd;
    device->last_seq = request->seq;
    device->has_last = true;
    device->port.write(device->port.ctx, device->last_frame, device->last_len);
}

static void ack(deck_device *device, const deck_packet *request)
{
    reply(device, request, DECK_ACK, NULL, 0);
}

static void nack(deck_device *device, const deck_packet *request, uint8_t code)
{
    reply(device, request, DECK_NACK, &code, 1);
}

static void hello(deck_device *device, const deck_packet *packet)
{
    const uint8_t info[DECK_INFO_BYTES] = {
        DECK_PROTOCOL_VERSION, DECK_FIRMWARE_MAJOR, DECK_FIRMWARE_MINOR, DECK_FIRMWARE_PATCH, DECK_KEYS, DECK_KNOBS,
        DECK_ICON_WIDTH & 0xFF, DECK_ICON_WIDTH >> 8, DECK_ICON_HEIGHT & 0xFF, DECK_ICON_HEIGHT >> 8,
    };
    device->receiving = false;
    device->port.reset(device->port.ctx);
    reply(device, packet, DECK_INFO, info, sizeof info);
}

static void icon_begin(deck_device *device, const deck_packet *packet)
{
    const uint8_t *data = packet->payload;
    if (packet->len != 9)
        return nack(device, packet, DECK_ERR_FORMAT);
    if (data[0] >= DECK_KEYS)
        return nack(device, packet, DECK_ERR_RANGE);
    if (deck_get32(data + 1) != DECK_ICON_BYTES)
        return nack(device, packet, DECK_ERR_FORMAT);
    device->receiving = true;
    device->icon_key = data[0];
    device->icon_crc = deck_get32(data + 5);
    device->icon_received = 0;
    ack(device, packet);
}

static void icon_data(deck_device *device, const deck_packet *packet)
{
    if (packet->len < 5)
        return nack(device, packet, DECK_ERR_FORMAT);
    uint32_t offset = deck_get32(packet->payload);
    uint32_t count = packet->len - 4u;
    if (!device->receiving || offset != device->icon_received || count > DECK_ICON_BYTES - offset)
        return nack(device, packet, DECK_ERR_ICON_ORDER);
    memcpy(device->icon + offset, packet->payload + 4, count);
    device->icon_received += count;
    ack(device, packet);
}

static void icon_end(deck_device *device, const deck_packet *packet)
{
    if (packet->len != 1)
        return nack(device, packet, DECK_ERR_FORMAT);
    if (!device->receiving || device->icon_key != packet->payload[0])
        return nack(device, packet, DECK_ERR_ICON_ORDER);
    device->receiving = false;
    if (device->icon_received != DECK_ICON_BYTES || deck_crc32(device->icon, DECK_ICON_BYTES) != device->icon_crc)
        return nack(device, packet, DECK_ERR_ICON_CRC);
    device->port.draw_icon(device->port.ctx, device->icon_key, device->icon);
    ack(device, packet);
}

static void handle(deck_device *device, const deck_packet *packet, uint32_t now_ms)
{
    const uint8_t *data = packet->payload;

    device->last_rx_ms = now_ms;
    if (device->waiting) {
        device->waiting = false;
        device->port.waiting(device->port.ctx, false);
    }
    if (packet->cmd == DECK_HELLO)
        return hello(device, packet);
    if (device->has_last && device->last_cmd == packet->cmd && device->last_seq == packet->seq)
        return device->port.write(device->port.ctx, device->last_frame, device->last_len);

    switch (packet->cmd) {
    case DECK_PING:
        return ack(device, packet);
    case DECK_ICON_BEGIN:
        return icon_begin(device, packet);
    case DECK_ICON_DATA:
        return icon_data(device, packet);
    case DECK_ICON_END:
        return icon_end(device, packet);
    case DECK_KNOB_VALUE:
        if (packet->len != 2 || (data[1] > 100 && data[1] != DECK_KNOB_HIDE))
            return nack(device, packet, DECK_ERR_FORMAT);
        if (data[0] >= DECK_KNOBS)
            return nack(device, packet, DECK_ERR_RANGE);
        device->port.knob_value(device->port.ctx, data[0], data[1]);
        return ack(device, packet);
    case DECK_SET_BRIGHTNESS:
        if (packet->len != 1 || data[0] > 100)
            return nack(device, packet, DECK_ERR_FORMAT);
        device->port.brightness(device->port.ctx, data[0]);
        return ack(device, packet);
    default:
        return nack(device, packet, DECK_ERR_UNKNOWN_CMD);
    }
}

void deck_device_rx(deck_device *device, const uint8_t *data, size_t len, uint32_t now_ms)
{
    while (len) {
        size_t used = deck_parser_write(&device->parser, data, len, now_ms);
        data += used;
        len -= used;
        deck_packet packet;
        while (deck_parser_read(&device->parser, &packet))
            handle(device, &packet, now_ms);
    }
}

void deck_device_tick(deck_device *device, uint32_t now_ms)
{
    if (!device->waiting && now_ms - device->last_rx_ms > DECK_IDLE_TIMEOUT_MS) {
        device->waiting = true;
        device->port.waiting(device->port.ctx, true);
    }
}

static void event(deck_device *device, uint8_t cmd, const uint8_t *payload, uint16_t len)
{
    uint8_t frame[DECK_OVERHEAD + 3];
    size_t size = deck_encode(frame, cmd, ++device->seq, payload, len);
    device->port.write(device->port.ctx, frame, size);
}

void deck_device_key(deck_device *device, uint8_t key, bool down)
{
    const uint8_t payload[] = {key, down};
    event(device, DECK_KEY_EVENT, payload, sizeof payload);
}

void deck_device_knob(deck_device *device, uint8_t knob, uint8_t kind, int8_t delta)
{
    const uint8_t payload[] = {knob, kind, (uint8_t)delta};
    event(device, DECK_KNOB_EVENT, payload, sizeof payload);
}
