#ifndef DECK_BUTTONS_H
#define DECK_BUTTONS_H

#include <stdbool.h>
#include <stdint.h>

#define DECK_BUTTONS 10
#define DECK_DEBOUNCE_MS 10

typedef void (*deck_button_fn)(void *ctx, uint8_t index, bool down);

typedef struct {
    uint16_t stable;
    uint16_t changing;
    uint32_t since[DECK_BUTTONS];
} deck_buttons;

void deck_buttons_update(deck_buttons *buttons, uint16_t raw, uint32_t now_ms, deck_button_fn on_change, void *ctx);

#endif
