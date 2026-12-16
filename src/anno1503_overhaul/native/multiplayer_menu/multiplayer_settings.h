/* Validated in-memory settings for a directly hosted match. */
enum { TRIAL_DEFAULT = 0, TRIAL_HOST = 1, TRIAL_GUEST = 2, TRIAL_INVALID = 3 };

typedef struct {
    char signature[8];
    uint32_t role;
    uint32_t local;
    uint32_t peer;
    uint32_t prefix;
    char host_name[32];
    char guest_name[32];
    uint32_t player_count;
    uint32_t extra_guest_count;
    struct { uint32_t address; char name[32]; } extra_guests[6];
    char internet_tickets[7][24];
} TrialSettings;

_Static_assert(sizeof(TrialSettings) == 480, "Direct LAN settings size");


static unsigned int private_range(uint32_t address)
{
    address = ntohl(address);
    if ((address & 0xff000000) == 0x0a000000)
        return 8;
    if ((address & 0xfff00000) == 0xac100000)
        return 12;
    if ((address & 0xffff0000) == 0xc0a80000)
        return 16;
    return 0;
}

static bool public_unicast(uint32_t address)
{
    if (private_range(address))
        return false;
    address = ntohl(address);
    if (address == UINT32_C(0xc0000009) || address == UINT32_C(0xc000000a))
        return true;
    static const struct {
        uint32_t mask;
        uint32_t network;
    } non_public[] = {
        {0xff000000, 0x00000000}, /* This network */
        {0xffc00000, 0x64400000}, /* Shared carrier address space */
        {0xff000000, 0x7f000000}, /* Loopback */
        {0xffff0000, 0xa9fe0000}, /* Link-local */
        {0xffffff00, 0xc0000000}, /* IETF protocol assignments */
        {0xffffff00, 0xc0000200}, /* Documentation */
        {0xffffff00, 0xc0586300}, /* Deprecated 6to4 relay */
        {0xfffe0000, 0xc6120000}, /* Benchmarking */
        {0xffffff00, 0xc6336400}, /* Documentation */
        {0xffffff00, 0xcb007100}, /* Documentation */
        {0xe0000000, 0xe0000000}, /* Multicast and reserved */
    };
    for (size_t index = 0; index < sizeof(non_public) / sizeof(non_public[0]); ++index)
        if ((address & non_public[index].mask) == non_public[index].network)
            return false;
    return true;
}

static bool valid_trial_name(const char name[32])
{
    size_t length = 0;
    while (length < 32 && name[length]) {
        if ((unsigned char)name[length] < 32 || (unsigned char)name[length] > 126)
            return false;
        ++length;
    }
    return length != 0 && length < 32;
}

static bool valid_settings(const TrialSettings *settings)
{
    if ((settings->role != TRIAL_HOST && settings->role != TRIAL_GUEST) ||
        !valid_trial_name(settings->host_name) || !valid_trial_name(settings->guest_name))
        return false;
    if (settings->prefix == 0 && settings->local != settings->peer) {
        if (memcmp(settings->signature, "ANNOINET", 8) == 0 || memcmp(settings->signature, "ANNOCNET", 8) == 0)
            return (private_range(settings->local) || public_unicast(settings->local)) &&
                   public_unicast(settings->peer);
        if (memcmp(settings->signature, "ANNOLAB1", 8) == 0 || memcmp(settings->signature, "ANNOCOOP", 8) == 0)
            return private_range(settings->local) && private_range(settings->peer);
    }
    if (memcmp(settings->signature, "ANNOLAN2", 8) != 0)
        return false;
    const unsigned int first_private_prefix = private_range(settings->local);
    if (!first_private_prefix || settings->prefix < first_private_prefix || settings->prefix > 30)
        return false;
    const uint32_t mask = UINT32_MAX >> settings->prefix;
    const uint32_t local = ntohl(settings->local);
    const uint32_t peer = ntohl(settings->peer);
    return local != peer && (local & ~mask) == (peer & ~mask) &&
           (local & mask) != 0 && (local & mask) != mask &&
           (peer & mask) != 0 && (peer & mask) != mask;
}

#if defined(ANNO_LOOPBACK_FIXTURE)
__declspec(dllexport) int AnnoTrialValidateSettings(const TrialSettings *data)
{
    return data && valid_settings(data);
}
#endif

#include "menu_room_plan.h"
#include "menu_session_settings.h"
