#include "input.h"

static uint16_t button_mask(const deck_pins *pins)
{
    return (uint16_t)(pins->keys_pressed | pins->knobs_pressed << DECK_KEYS);
}

static bool bit(uint8_t mask, uint8_t index)
{
    return mask >> index & 1;
}

void deck_input_init(deck_input *input, const deck_pins *pins, uint32_t now_ms)
{
    deck_buttons_init(&input->buttons, button_mask(pins));
    for (uint8_t knob = 0; knob < DECK_KNOBS; knob++)
        deck_encoder_init(&input->encoders[knob], bit(pins->knob_a_high, knob));
    input->reported_ms = now_ms;
}

static void on_button(void *ctx, uint8_t index, bool down)
{
    deck_device *device = ctx;
    if (index < DECK_KEYS)
        deck_device_key(device, index, down);
    else if (index < DECK_KEYS + DECK_KNOBS)
        deck_device_knob(device, (uint8_t)(index - DECK_KEYS), down ? DECK_KNOB_PRESS : DECK_KNOB_RELEASE, 0);
}

void deck_input_update(deck_input *input, deck_device *device, const deck_pins *pins, uint32_t now_ms)
{
    for (uint8_t knob = 0; knob < DECK_KNOBS; knob++)
        deck_encoder_update(&input->encoders[knob], bit(pins->knob_a_high, knob), bit(pins->knob_b_high, knob));
    deck_buttons_update(&input->buttons, button_mask(pins), now_ms, on_button, device);
    if (now_ms - input->reported_ms < DECK_KNOB_REPORT_MS)
        return;
    input->reported_ms = now_ms;
    for (uint8_t knob = 0; knob < DECK_KNOBS; knob++) {
        int8_t delta = deck_encoder_take(&input->encoders[knob]);
        if (delta)
            deck_device_knob(device, knob, DECK_KNOB_ROTATE, delta);
    }
}
