#ifndef DECK_ENCODER_H
#define DECK_ENCODER_H

#include <stdbool.h>
#include <stdint.h>

#define DECK_ENCODER_A_EDGES_PER_DETENT 1
#define DECK_ENCODER_A_LEVEL_AT_DETENT true

typedef struct {
    bool a;
    int8_t edges;
    int16_t detents;
} deck_encoder;

void deck_encoder_init(deck_encoder *encoder, bool a);
void deck_encoder_update(deck_encoder *encoder, bool a, bool b);
int8_t deck_encoder_take(deck_encoder *encoder);

#endif
