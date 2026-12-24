/* The Small and functional Pirate Taverns share the ordinary tariff.
 * Both the city and the panel use the current climate/world price of
 * Vodka as their reference, including when a save has old price tables. */
#ifndef ANNO_TAVERN_PRICES_H
#define ANNO_TAVERN_PRICES_H

static inline unsigned int drink_definition_id(const void *definition) {
    /* tAnlage::GetID, also read by the placement and upgrade code. */
    return definition ? *(const unsigned short *)((const unsigned char *)definition + 8) : 0;
}

static inline unsigned int drink_capacity_tonnes(unsigned int definition) {
    return definition == 1336 ? 30u : 20u;
}

static inline unsigned int drink_markup(unsigned int definition) {
    return definition == 1336 ? 5u : 0u;
}

static inline unsigned int drink_price(unsigned int vodka, unsigned int id, unsigned int definition) {
    return vodka + (id == 54 ? 5u : id == 55 ? 10u : 0u) + drink_markup(definition);
}

#endif
