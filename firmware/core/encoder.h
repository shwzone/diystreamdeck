#ifndef DECK_ENCODER_H
#define DECK_ENCODER_H

#include <stdbool.h>
#include <stdint.h>

// 한 칸에 에지가 몇 번 나오는지. ALPS EC11E 30칸/15펄스는 2, 20칸/20펄스나 Bourns 24/24는 4.
#define DECK_ENCODER_EDGES_PER_DETENT 2

typedef struct {
    uint8_t state;
    int8_t edges;
    int16_t detents;
} deck_encoder;

void deck_encoder_init(deck_encoder *encoder, bool a, bool b);
void deck_encoder_update(deck_encoder *encoder, bool a, bool b);
int8_t deck_encoder_take(deck_encoder *encoder);

#endif
