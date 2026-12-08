#include "encoder.h"

void deck_encoder_init(deck_encoder *encoder, bool a)
{
    encoder->a = a;
    encoder->edges = 0;
    encoder->detents = 0;
}

void deck_encoder_update(deck_encoder *encoder, bool a, bool b)
{
    if (a == encoder->a)
        return;
    encoder->a = a;
    encoder->edges += (a != b) ? 1 : -1;
    if (DECK_ENCODER_A_EDGES_PER_DETENT == 1 || a == DECK_ENCODER_A_LEVEL_AT_DETENT) {
        encoder->detents += encoder->edges / DECK_ENCODER_A_EDGES_PER_DETENT;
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
