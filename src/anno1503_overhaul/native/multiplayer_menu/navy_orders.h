/* Navy uses the same client queue, server clock, reliable delivery, replay
 * cursor and pause handling as ship orders. HE accepts 64h..C7h in that
 * queue and dispatches its own orders only through 98h. */
#include "../navy/sync.h"

_Static_assert(NAVY_OPCODE > (int)COOP_LAST_STOCK_COMMAND && NAVY_OPCODE <= 0xc7,
               "Navy must occupy an unused slot in the native command range");
static unsigned char navy_flags[MENU_NATIVE_FLAG_COUNT];
static NavyBegin navy_begin;
static NavyReplay navy_replay;

/* Snapshot the same roster that Frame maps to the World immediately after
 * scene construction. Socket numbers and World player indices can differ.
 * The server stamps the flag, never a value asserted in a client's order. */
static void navy_snapshot_players(unsigned char *frame)
{
    unsigned char *roster = coop_pointer(frame, ROSTER_GLOBAL);
    unsigned char *node = roster ? coop_pointer(roster, 0x20) : NULL;
    unsigned char flags[MENU_NATIVE_FLAG_COUNT] = {0};
    unsigned int seen = 0;
    while (node) {
        const uint32_t sender = get32(node + 0x20);
        const unsigned int colour = node[NODE_COLOR];
        if (sender >= MENU_NATIVE_FLAG_COUNT || flags[sender] || !menu_native_flag(colour) ||
            ((seen & (1u << colour)) && !menu_coop_active())) return;
        flags[sender] = (unsigned char)colour;
        seen |= 1u << colour;
        node = coop_pointer(node, 8);
    }
    memcpy(navy_flags, flags, sizeof flags);
}

typedef struct {
    unsigned char *frame, *actor, *network;
} NavyClient;

/* Resolve the current game window only on a confirmed click. Never retain
 * a borrowed Frame or network pointer over a return to the menu. */
static BOOL CALLBACK navy_game_window(HWND window, LPARAM context)
{
    NavyClient *client = (NavyClient *)context;
    if (GetWindowThreadProcessId(window, NULL) != GetCurrentThreadId()) return TRUE;
    unsigned char *game = (unsigned char *)GetWindowLongPtrW(window, GWLP_USERDATA);
    unsigned char *vt = NULL;
    if (!game || !ReadProcessMemory(GetCurrentProcess(), game, &vt, sizeof vt, NULL) ||
        (vt != client->frame + COOP_GAME_VTABLE && vt != client->frame + 0xa0ce8)) return TRUE;
    unsigned char *network = coop_pointer(game, 0x40);
    unsigned char *world = coop_pointer(game, COOP_GAME_WORLD);
    if (!network || !world || coop_pointer(game, COOP_GAME_ACTOR) != client->actor ||
        coop_pointer(client->actor, 0x10) != world || get32(world + COOP_VIEWER) != get32(client->actor + 8) ||
        coop_pointer(network, 0) != client->frame + COOP_NET_VTABLE ||
        coop_pointer(network, 0x18) != game || coop_pointer(network, 0x10) != world ||
        !coop_pointer(network, 0xb00) || coop_method(network, 0x288) != client->frame + 0x80f40)
        return TRUE;
    client->network = network;
    return FALSE;
}

static BOOL CALLBACK navy_top_window(HWND window, LPARAM context)
{
    if (!navy_game_window(window, context)) return FALSE;
    EnumChildWindows(window, navy_game_window, context);
    return !((NavyClient *)context)->network;
}

static void navy_queue(void *actor, const NavyOrder *order)
{
    typedef int (*Send)(void *, const void *, unsigned int);
    NavyClient client = {(unsigned char *)GetModuleHandleW(L"AnnoFrame.dll"), actor, NULL};
    if (!navy_replay || !menu_network_active(client.frame) || !actor || !order ||
        order->owner != get32(client.actor + 8)) return;
    EnumThreadWindows(GetCurrentThreadId(), navy_top_window, (LPARAM)&client);
    if (!client.network) return;
    unsigned char command[1 + sizeof *order];
    command[0] = NAVY_OPCODE;
    memcpy(command + 1, order, sizeof *order);
    ((Send)coop_method(client.network, 0x288))(client.network, command, sizeof command);
}

static void navy_close_session(void)
{
    if (navy_begin) navy_begin(NULL);
    navy_begin = NULL;
    navy_replay = NULL;
    memset(navy_flags, 0, sizeof navy_flags);
}

static bool navy_prepare_session(unsigned char *frame)
{
    navy_close_session();
    HMODULE library = GetModuleHandleW(L"NavyOverhaul.dll");
    if (!library || !menu_network_active(frame)) return false;
    NavyBegin begin = (NavyBegin)GetProcAddress(library, "navy_begin_session");
    NavyReplay replay = (NavyReplay)GetProcAddress(library, "navy_replay_order");
    if (!begin || !replay) return false;
    navy_begin = begin;
    navy_replay = replay;
    begin(navy_queue);
    return true;
}

static void navy_dispatch(unsigned char *frame, unsigned char *network, const unsigned char *record, unsigned tag)
{
    if (!navy_replay || !menu_native_flag(tag) || get16(record + 2) != sizeof(NavyOrder) ||
        !network || coop_pointer(network, 0) != frame + COOP_NET_VTABLE) return;
    NavyOrder order;
    memcpy(&order, record + 4, sizeof order);
    navy_replay(coop_pointer(network, 0x10), tag, &order);
}
