#include "buttons.h"

void deck_buttons_update(deck_buttons *buttons, uint16_t raw, uint32_t now_ms, deck_button_fn on_change, void *ctx)
{
    for (uint8_t index = 0; index < DECK_BUTTONS; index++) {
        uint16_t bit = (uint16_t)(1u << index);
        if (!((raw ^ buttons->stable) & bit)) {
            buttons->changing &= (uint16_t)~bit;
        } else if (!(buttons->changing & bit)) {
            buttons->changing |= bit;
            buttons->since[index] = now_ms;
        } else if (now_ms - buttons->since[index] >= DECK_DEBOUNCE_MS) {
            buttons->changing &= (uint16_t)~bit;
            buttons->stable ^= bit;
            on_change(ctx, index, buttons->stable & bit);
        }
    }
}
