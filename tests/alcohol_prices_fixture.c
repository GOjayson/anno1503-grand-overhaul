/* Run the production sale and save helpers without licensed game inputs. */
#undef NDEBUG
#include <assert.h>
#ifndef _WIN32
#define __declspec(...)
#endif
#define _DllMainCRTStartup fixture_dll_entry
#include "../src/anno1503_overhaul/native/alcohol_tavern.c"

static u32 register_sale(void *city, u32 good, u32 amount, u32 tier, u32 warehouse) {
    assert(!warehouse && tier == MERCHANT);
    record(city, good)->sold += (u16)amount;
    return amount;
}

int main(void) {
    const u32 drinks[] = {VODKA, BEER, RUM};
    const u16 definitions[] = {1335, 1336, 2957};
    Price prices[56] = {0};
    for (u32 climate = 0; climate < 7; ++climate) {
        for (u32 level = 0; level < 4; ++level) {
            u32 bonus = (climate % 2 + level) * 5;
            for (u32 i = 0; i < 3; ++i) {
                /* An older table can still have equal prices. */
                prices[drinks[i]].climate[climate] = (u16)(50 + (climate % 2) * 5);
                prices[drinks[i]].level[level] = (u16)(level * 5);
            }
            for (u32 k = 0; k < 3; ++k) {
                _Alignas(8) u8 city[0x3260] = {0}, loaded[0x3260] = {0};
                u16 def[5] = {0, 0, 0, 0, definitions[k]};
                Tavern pub = {.definition = def, .city = city};
                u16 prior[5] = {0xa209, 5120, 257, 3, 42};
                tavern_load(&pub, prior);
                u32 expected = 128;
                for (u32 i = 0; i < 3; ++i) {
                    u32 good = drinks[i], amount = 257 + i;
                    u32 price = 50 + bonus + i * 5 + (k == 1 ? 5 : 0);
                    assert(drink_price(50 + bonus, good, definitions[k]) == price);
                    u32 limit = (k == 1 ? 30 : 20) * 256;
                    assert(local_stock(&pub, good) == prior[i + 1]);
                    assert(porter_deliver(&pub, good, 9000) == limit - prior[i + 1]);
                    sell(&pub, register_sale, good, amount, MERCHANT);
                    assert(local_stock(&pub, good) == limit - amount);
                    expected += amount * price;
                }
                for (u32 good = 0; good < 56; ++good)
                    city_stock_load(loaded, good, city_stock_save(city, good));
                assert(tavern_income(loaded, prices, climate, level) == expected);
                assert(tavern_income(loaded, prices, climate, level) == 128);
                assert(tavern_income(city, prices, climate, level) == expected);
            }
        }
    }
    return 0;
}
