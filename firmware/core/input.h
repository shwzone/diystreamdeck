#ifndef DECK_INPUT_H
#define DECK_INPUT_H

#include "buttons.h"
#include "device.h"
#include "encoder.h"

#define DECK_KNOB_REPORT_MS 20

typedef struct {
    uint8_t keys_pressed;
    uint8_t knobs_pressed;
    uint8_t knob_a_high;
    uint8_t knob_b_high;
} deck_pins;

typedef struct {
    deck_buttons buttons;
    deck_encoder encoders[DECK_KNOBS];
    uint32_t reported_ms;
} deck_input;

void deck_input_init(deck_input *input, const deck_pins *pins, uint32_t now_ms);
void deck_input_update(deck_input *input, deck_device *device, const deck_pins *pins, uint32_t now_ms);

#endif
