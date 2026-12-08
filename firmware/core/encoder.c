#include "encoder.h"

static const int8_t STEP[16] = {
    0, -1, +1, 0,
    +1, 0, 0, -1,
    -1, 0, 0, +1,
    0, +1, -1, 0,
};

static uint8_t read_state(bool a, bool b)
{
    return (uint8_t)(a << 1 | b);
}

static bool at_rest(uint8_t state)
{
    return state == 3 || (DECK_ENCODER_EDGES_PER_DETENT == 2 && state == 0);
}

void deck_encoder_init(deck_encoder *encoder, bool a, bool b)
{
    encoder->state = read_state(a, b);
    encoder->edges = 0;
    encoder->detents = 0;
}

void deck_encoder_update(deck_encoder *encoder, bool a, bool b)
{
    uint8_t state = read_state(a, b);
    if (state == encoder->state)
        return;
    encoder->edges += STEP[encoder->state << 2 | state];
    encoder->state = state;
    if (at_rest(state)) {
        encoder->detents += encoder->edges / DECK_ENCODER_EDGES_PER_DETENT;
        encoder->edges = 0;
    }
}

int8_t deck_encoder_take(deck_encoder *encoder)
{
    int16_t taken = encoder->detents;
    if (taken > INT8_MAX)
        taken = INT8_MAX;
    if (taken < INT8_MIN)
        taken = INT8_MIN;
    encoder->detents -= taken;
    return (int8_t)taken;
}
