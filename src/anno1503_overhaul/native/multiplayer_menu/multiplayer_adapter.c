#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#if defined(ANNO_DIRECT_TRIAL)
#include "multiplayer_settings.h"
#endif

/* The launcher pins the sole supported AnnoFrame build before loading this
   private DLL at the inspected direct transport and lobby call sites. */
enum {
    CLIENT_GLOBAL = 0xc6c10, SERVER_GLOBAL = 0xc6c18,
    CLIENT_VTABLE = 0xa6958, SERVER_VTABLE = 0xa6cc0,
    NATIVE_ALLOC = 0x978f4, NATIVE_FREE = 0x978ec, NATIVE_LINK = 0x6d720,
    BODY_AT = 10, GAME_ID_SIZE = 16, DISCOVERY = 1, JOIN = 3,
    OWN_HOST_PORT = 61503, NATIVE_RESERVED_SLOTS = 12,
    SCENARIO_VTABLE = 0xa5ce8, LOBBY_VTABLE = 0xa44c0,
    SCENARIO_SEND_STATE = 0x35b80, ONLINE_READY_IMPORT = 0x9e1f8,
    DISPLAY_INSTANCE = 0x1347450, SUPPRESS_NATIVE_PAINT = 0xc7c28,
};

#include "menu_lan_port.h"

typedef struct SessionRequest SessionRequest;
struct SessionRequest {
    SessionRequest *previous;
    SessionRequest *next;
    uint64_t kind;
    unsigned char *payload;
    struct sockaddr_in sender;
    uint64_t overlay_fields;
};

typedef struct SessionQueue {
    SessionRequest **begin;
    SessionRequest **end;
    SessionRequest **capacity;
    uint32_t size;
    uint32_t padding;
    SessionRequest *head;
    SessionRequest *tail;
} SessionQueue;

_Static_assert(sizeof(struct sockaddr_in) == 16, "Expected Winsock IPv4 address");
_Static_assert(sizeof(SessionRequest) == 0x38, "Native queue node size");
_Static_assert(offsetof(SessionRequest, sender) == 0x20, "Native sender offset");
_Static_assert(offsetof(SessionQueue, head) == 0x20, "Native queue head offset");

typedef struct {
    volatile LONG host_binds;
    volatile LONG self_receives;
    volatile LONG queued_discoveries;
    volatile LONG queued_joins;
    volatile LONG rejected_handshakes;
    volatile LONG stock_receives;
    volatile LONG queue_unavailable;
    volatile LONG direct_scenario_checks;
    volatile LONG online_scenario_checks;
    volatile LONG native_lobby_transitions;
    volatile LONG direct_lobby_render_setups;
} ProbeCounts;

__declspec(dllexport) ProbeCounts AnnoLoopbackProbeCounts;

static uint16_t get16(const unsigned char *bytes)
{
    return (uint16_t)(bytes[0] | ((uint16_t)bytes[1] << 8));
}

static uint32_t get32(const unsigned char *bytes)
{
    return get16(bytes) | ((uint32_t)get16(bytes + 2) << 16);
}

static uint32_t host_address(void)
{
#if defined(ANNO_DIRECT_TRIAL)
    const TrialSettings *const plan = settings();
    if (plan->role == TRIAL_HOST)
        return plan->local;
#endif
    return htonl(INADDR_LOOPBACK);
}

static bool direct_mode(void)
{
    const unsigned char *display = (const unsigned char *)GetModuleHandleW(L"AnnoDisplay.dll");
    if (!display)
        return false;
    const unsigned char *instance = *(const unsigned char *const *)(display + DISPLAY_INSTANCE);
    if (!instance)
        return false;
    const unsigned char *options = *(const unsigned char *const *)(instance + 0x58);
    return options && options[3] == 1;
}

static bool local_host_objects(unsigned char *frame, unsigned char **client_out,
                               unsigned char **server_out)
{
    if (!frame)
        return false;
    unsigned char *client = *(unsigned char **)(frame + CLIENT_GLOBAL);
    unsigned char *server = *(unsigned char **)(frame + SERVER_GLOBAL);
    if (!client || !server || *(void **)client != frame + CLIENT_VTABLE ||
        *(void **)server != frame + SERVER_VTABLE ||
        *(void **)(client + 0x30) != server || *(void **)(server + 8) != client ||
        !client[0x14c2] || !server[0x1010])
        return false;
    *client_out = client;
    *server_out = server;
    return true;
}

#include "menu_room_admission.h"

static bool local_session_ready(unsigned char *frame)
{
    unsigned char *client;
    unsigned char *server;
    if (!local_host_objects(frame, &client, &server) || !server[0x1011] || !server[0x5b2])
        return false;
    const uint16_t session_id = get16(client + 0x92);
    if (!session_id || session_id != get16(server + 0x5b0))
        return false;

    const SOCKET client_socket = *(SOCKET *)(client + 0x40);
    const SOCKET host_socket = *(SOCKET *)(server + 0x150);
    struct sockaddr_in client_address, listener, peer;
    int client_length = sizeof(client_address);
    int listener_length = sizeof(listener);
    int peer_length = sizeof(peer);
    if (client_socket == host_socket || client_socket == INVALID_SOCKET ||
        host_socket == INVALID_SOCKET ||
        getsockname(client_socket, (struct sockaddr *)&client_address, &client_length) != 0 ||
        getsockname(host_socket, (struct sockaddr *)&listener, &listener_length) != 0 ||
        getpeername(client_socket, (struct sockaddr *)&peer, &peer_length) != 0)
        return false;

    struct sockaddr_in registered;
    memcpy(&registered, server + 0xdbc, sizeof(registered));
    const uint32_t local = host_address();
    return listener_length == sizeof(listener) && peer_length == sizeof(peer) &&
           client_length == sizeof(client_address) && listener.sin_family == AF_INET &&
           peer.sin_family == AF_INET && client_address.sin_family == AF_INET &&
           registered.sin_family == AF_INET && listener.sin_addr.s_addr == local &&
           listener.sin_port == htons(trial_host_port()) && peer.sin_addr.s_addr == local &&
           peer.sin_port == listener.sin_port && client_address.sin_addr.s_addr == local &&
           registered.sin_addr.s_addr == local && client_address.sin_port &&
           registered.sin_port == client_address.sin_port && !get32(server + 0xdd0);
}

#if defined(ANNO_DIRECT_TRIAL)
#include "scene_shadow.h"
#include "menu_save_profile.h"
#include "menu_dialog.h"

__declspec(dllexport) SOCKET WSAAPI AnnoTrialDirectSocket(int family, int type, int protocol)
{
    const SOCKET created = socket(family, type, protocol);
    const TrialSettings *const plan = settings();
    if (created == INVALID_SOCKET || !direct_mode() || plan->role != TRIAL_GUEST ||
        plan->prefix != 0 || family != AF_INET || type != SOCK_DGRAM || protocol != IPPROTO_UDP)
        return created;

    struct sockaddr_in local = {0};
    local.sin_family = AF_INET;
    local.sin_addr.s_addr = plan->local;
    if (bind(created, (const struct sockaddr *)&local, sizeof(local)) != SOCKET_ERROR)
        return created;

    const int error = WSAGetLastError();
    closesocket(created);
    WSASetLastError(error);
    return INVALID_SOCKET;
}

typedef int (*ClientInitialize)(void *, const void *, const void *, const char *,
                                unsigned int, const char *);

static bool client_matches(unsigned char *frame, unsigned char *client)
{
    return frame && client && *(void **)client == frame + CLIENT_VTABLE &&
           *(void **)(frame + CLIENT_GLOBAL) == client;
}

static bool planned_guest(unsigned char *frame, unsigned char *client)
{
    if (!client_matches(frame, client) || !client[0x14c2] || *(void **)(frame + SERVER_GLOBAL) ||
        settings()->role != TRIAL_GUEST)
        return false;
    const struct sockaddr_in *const destination = (const struct sockaddr_in *)(client + 0x50);
    const SOCKET socket = *(SOCKET *)(client + 0x40);
    return socket != 0 && socket != INVALID_SOCKET && destination->sin_family == AF_INET &&
           destination->sin_addr.s_addr == settings()->peer &&
           destination->sin_port == htons(trial_host_port());
}

static const TrialSettings *named_direct_session(unsigned char *frame)
{
    if (!frame || !direct_mode())
        return NULL;
    const TrialSettings *const plan = settings();
    unsigned char *client = *(unsigned char **)(frame + CLIENT_GLOBAL);
    if (plan->role == TRIAL_GUEST)
        return planned_guest(frame, client) && get16(client + 0x92) ? plan : NULL;

    unsigned char *server;
    if (plan->role != TRIAL_HOST || !local_host_objects(frame, &client, &server))
        return NULL;
    const uint16_t session = get16(client + 0x92);
    if (!session || session != get16(server + 0x5b0))
        return NULL;

    /* Start closes admission before loading the world. The established
       native endpoints and player indexes still identify the two seats. */
    const struct sockaddr_in *const host = (const struct sockaddr_in *)(server + 0xdbc);
    const struct sockaddr_in *const guest = (const struct sockaddr_in *)(server + 0xdd4);
    if (menu_room_transport(plan)) {
        return host->sin_family == AF_INET && host->sin_addr.s_addr == plan->local &&
            host->sin_port && get32(server + 0xdd0) == 0 ? plan : NULL;
    }
    if (host->sin_family != AF_INET || host->sin_addr.s_addr != plan->local || !host->sin_port ||
        guest->sin_family != AF_INET || guest->sin_addr.s_addr != plan->peer || !guest->sin_port ||
        get32(server + 0xdd0) != 0 || get32(server + 0xde8) != 1)
        return NULL;
    return plan;
}

__declspec(dllexport) void AnnoTrialRosterPlayerName(const unsigned char *node, char *destination)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    const TrialSettings *const plan = named_direct_session(frame);
    const uint32_t player = get32(node + 0x20);
    const char *name = (const char *)(node + 0x24);
    if (plan && menu_room_transport(plan)) {
        const char *room_name = menu_room_roster_name(plan, *(const unsigned char **)(frame + SERVER_GLOBAL),
            player, get32(frame + 0xc6cc8));
        if (room_name) name = room_name;
    } else if (plan && player < 2)
        name = menu_coop_active() || player == 0 ? plan->host_name : plan->guest_name;
    memcpy(destination, name, strlen(name) + 1);
}

__declspec(dllexport) int AnnoTrialLocalProfileName(unsigned char *player, unsigned int capability,
                                                   unsigned char *caps)
{
    void **const methods = *(void ***)player;
    int (*const set_caps)(void *, unsigned int, void *) =
        (int (*)(void *, unsigned int, void *))methods[0xa0 / sizeof(void *)];
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    const unsigned char *world = (const unsigned char *)GetModuleHandleW(L"AnnoWelt.dll");
    const TrialSettings *const plan = named_direct_session(frame);
    if (plan && capability == 0x3d && caps && world &&
        (const unsigned char *)methods == world + 0xfabe0 &&
        methods[0xa0 / sizeof(void *)] == world + 0xa2ad0) {
        const char *const name = menu_coop_active() || plan->role == TRIAL_HOST ? plan->host_name : plan->guest_name;
        const size_t size = strlen(name) + 1;
        /* The stock roster pass already assigned this player its role's
           name. Keep that identity through the stock local-profile write. */
        if (memcmp(player + 0x48, name, size) == 0)
            memcpy(caps + 8, name, size);
    }
    return set_caps(player, capability, caps);
}

/* The stock CapsGet switch enters its 0x3d leaf with these four registers.
   The tail jump preserves the original Frame/View caller's return address. */
__declspec(dllexport) int AnnoTrialSaveProfile(const unsigned char *world, const void *target,
                                             unsigned char *caps, const unsigned char *player)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    const uintptr_t caller = (uintptr_t)__builtin_return_address(0);
    const bool path = menu_save_path_caller(caller, (uintptr_t)frame, (uintptr_t)GetModuleHandleW(L"View.dll")) &&
        world && target == world + 0xa2a22 && *(const void *const *)player == world + 0xfabe0 &&
        named_direct_session(frame);
    return menu_read_save_profile(caps, player, path);
}

__declspec(dllexport) void AnnoTrialSelectorPaint(unsigned char *selector, int elapsed)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!frame)
        return;

    bool paint = false;
    if (selector && *(void **)selector == frame + 0xa4810 && direct_mode() &&
        !*(void **)(selector + 0x2250) && !selector[0x225a]) {
        const unsigned int role = settings()->role;
        const HWND window = *(const HWND *)(selector + 0x2220);
        paint = role != TRIAL_INVALID && window &&
                (void *)GetWindowLongPtrA(window, GWLP_USERDATA) == selector;
    }
    frame[SUPPRESS_NATIVE_PAINT] = paint ? 0 : 1;
    void (*const stock_paint)(void *, int) = (void (*)(void *, int))(frame + 0x3cb80);
    stock_paint(selector, elapsed);
}

enum {
    ROSTER_GLOBAL = 0xc7c38, ROSTER_MESSAGE = 2, ROSTER_RECORD_SIZE = 0x34,
    ROSTER_IDENTITY_SIZE = 16, ROSTER_COLOR = 0x32, NODE_COLOR = 0x42,
    NATIVE_ROSTER_RECEIVE = 0x3be70, NATIVE_ROSTER_REFRESH = 0x4e190,
};

static bool roster_record_matches(const unsigned char *record, const unsigned char *node)
{
    return get32(record + 0x10) == get32(node + 0x20) &&
           memcmp(record, node + 0x10, ROSTER_IDENTITY_SIZE) == 0;
}

#include "menu_room_roster.h"

static bool menu_wire_flag_pair(unsigned int first, unsigned int second, bool shared_flag);

static bool reconcile_guest_colors(unsigned char *first, unsigned char *second,
                                   const unsigned char *records, unsigned int length)
{
    if (!first || !second || first == second || !records || length != 2 * ROSTER_RECORD_SIZE)
        return false;
    const unsigned char *const other = records + ROSTER_RECORD_SIZE;
    if (get32(records + 0x10) == get32(other + 0x10))
        return false;
    const unsigned char first_color = records[ROSTER_COLOR];
    const unsigned char second_color = other[ROSTER_COLOR];
    if (!menu_wire_flag_pair(first_color, second_color, menu_coop_active()))
        return false;

    if (roster_record_matches(records, second)) {
        unsigned char *const saved = first;
        first = second;
        second = saved;
    }
    if (!roster_record_matches(records, first) || !roster_record_matches(other, second))
        return false;

    first[NODE_COLOR] = first_color;
    second[NODE_COLOR] = second_color;
    return true;
}

__declspec(dllexport) void AnnoMenuRefreshLobbyPlayers(unsigned char *lobby);

__declspec(dllexport) void AnnoTrialGuestRoster(unsigned char *lobby, unsigned int event,
                                               const unsigned char *records, unsigned int length)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!frame)
        return;
    int (*const receive)(void *, unsigned int, const void *, unsigned int) =
        (int (*)(void *, unsigned int, const void *, unsigned int))(frame + NATIVE_ROSTER_RECEIVE);
    const int handled = receive(lobby, event, records, length);

    /* The stock parser adds newcomers. Its online refresh updates existing
       colors from the provider. Apply the same colors from the paired host's
       actual roster on the raw guest before the stock UI refresh. */
    unsigned char *client = *(unsigned char **)(frame + CLIENT_GLOBAL);
    if (handled && event == ROSTER_MESSAGE && lobby && *(void **)lobby == frame + LOBBY_VTABLE &&
        direct_mode() && planned_guest(frame, client) && get16(client + 0x92) != 0) {
        unsigned char *const roster = *(unsigned char **)(frame + ROSTER_GLOBAL);
        unsigned char *const first = roster ? *(unsigned char **)(roster + 0x20) : NULL;
        unsigned char *const second = first ? *(unsigned char **)(first + 8) : NULL;
        const TrialSettings *const plan = settings();
        if (menu_room_transport(plan))
            menu_room_reconcile_colors(roster, records, length, plan->player_count);
        else if (second && !*(unsigned char **)(second + 8))
            reconcile_guest_colors(first, second, records, length);
    }
    AnnoMenuRefreshLobbyPlayers(lobby);
}

#if defined(ANNO_LOOPBACK_FIXTURE)
__declspec(dllexport) bool AnnoLoopbackReconcileColors(
    unsigned char *first, unsigned char *second, const unsigned char *records, unsigned int length)
{
    return reconcile_guest_colors(first, second, records, length);
}
#endif

static int initialize_direct_client(unsigned char *client, const char *profile, const void *name,
                                    const char *stock_host, unsigned int stock_port,
                                    const char *proxy, bool host)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!client_matches(frame, client))
        return E_FAIL;
    ClientInitialize const initialize = (ClientInitialize)(frame + 0x70560);
    const void *const game_id = frame + 0xc5048;
    if (!direct_mode())
        return initialize(client, game_id, name, stock_host, stock_port, proxy);
    const TrialSettings *const plan = settings();
    if ((host && plan->role != TRIAL_HOST && plan->role != TRIAL_DEFAULT) ||
        (!host && plan->role != TRIAL_GUEST))
        return E_INVALIDARG;

    struct in_addr address;
    address.s_addr = host ? host_address() : plan->peer;
    char destination[INET_ADDRSTRLEN];
    if (!InetNtopA(AF_INET, &address, destination, sizeof(destination)))
        return E_FAIL;
    if (plan->role != TRIAL_DEFAULT && !menu_remember_save_profile(profile))
        return E_INVALIDARG;
    WCHAR room_name[32];
    if (menu_room_transport(plan)) {
        menu_room_client_name(plan, room_name);
        name = room_name;
    }
    int result = initialize(client, game_id, name, destination, stock_port, NULL);
    if (result >= 0) {
        /* Direct clients must discover the real session before keepalives. */
        client[0x14b0] = 0;
    }
    return result;
}

__declspec(dllexport) int AnnoTrialHostInitialize(unsigned char *client, const char *profile,
                                                 const void *name, const char *host,
                                                 unsigned int port, const char *proxy)
{
    return initialize_direct_client(client, profile, name, host, port, proxy, true);
}

__declspec(dllexport) int AnnoTrialGuestInitialize(unsigned char *client, const char *profile,
                                                  const void *name, const char *host,
                                                  unsigned int port, const char *proxy)
{
    return initialize_direct_client(client, profile, name, host, port, proxy, false);
}

__declspec(dllexport) bool AnnoTrialGuestWait(void)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!frame)
        return false;
    if (direct_mode() && settings()->role == TRIAL_GUEST) {
        unsigned char *client = *(unsigned char **)(frame + CLIENT_GLOBAL);
        return planned_guest(frame, client);
    }
    return (*(bool (**)(void))(frame + 0x9e2c8))();
}

/* The pinned worker reserves a 24-byte address record for Winsock's
   16-byte sockaddr, followed by stock transport metadata. */
__declspec(dllexport) int WSAAPI AnnoTrialGuestReceive(
    SOCKET socket, char *buffer, int capacity, int flags, struct sockaddr *address, int *address_length)
{
    int received = recvfrom(socket, buffer, capacity, flags, address, address_length);
    if (received <= 0 || settings()->role != TRIAL_GUEST)
        return received;
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!frame)
        return 0;
    unsigned char *client = *(unsigned char **)(frame + CLIENT_GLOBAL);
    if (!planned_guest(frame, client) || *(SOCKET *)(client + 0x40) != socket ||
        *address_length != sizeof(struct sockaddr_in))
        return 0;
    const struct sockaddr_in *sender = (const struct sockaddr_in *)address;
    if (sender->sin_family != AF_INET || sender->sin_addr.s_addr != settings()->peer ||
        sender->sin_port != htons(trial_host_port()))
        return 0;
    memset((unsigned char *)address + sizeof(*sender), 0, 8);
    return received;
}
#endif

/* These two selector call sites ask whether their selected match path is
   available. The original online provider call remains the online branch. */
__declspec(dllexport) bool AnnoLoopbackScenarioReady(void)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!frame)
        return false;
    if (direct_mode()) {
        InterlockedIncrement(&AnnoLoopbackProbeCounts.direct_scenario_checks);
        return anno_shadow_selection_allowed((const char *)(frame + 0xc7150),
            (const char *)(frame + 0xc7430)) && local_session_ready(frame);
    }
    InterlockedIncrement(&AnnoLoopbackProbeCounts.online_scenario_checks);
    return (*(bool (**)(void))(frame + ONLINE_READY_IMPORT))();
}

/* The patched caller retains the stock child setup, modal loop, parent
   restore and result handling. The return value selects its child index. */
__declspec(dllexport) int AnnoLoopbackScenarioChild(unsigned char *parent, unsigned int event,
                                                 const void *data, unsigned int size)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!frame || !parent || *(void **)parent != frame + SCENARIO_VTABLE)
        return -1;

    void (*const send_state)(void *, unsigned int, const void *, unsigned int) =
        (void (*)(void *, unsigned int, const void *, unsigned int))(frame + SCENARIO_SEND_STATE);
    unsigned int reserved_child = get32(parent + 0x2394);
    if (reserved_child >= 2 && !anno_shadow_selection_allowed((const char *)(frame + 0xc7150),
        (const char *)(frame + 0xc7430))) return -1;
    send_state(parent, event, data, size);

    const uint32_t index = get32(parent + 0x2394);
    if (index != 2 && index != 3)
        return index < 2 ? (int)index : -1;
    if (!direct_mode() || !local_session_ready(frame))
        return -1;

    void **children = *(void ***)(parent + 0x21b0);
    const HWND window = *(const HWND *)(parent + 0x2220);
    if (!children || !children[index] || *(void **)children[index] != frame + LOBBY_VTABLE ||
        !window || (void *)GetWindowLongPtrA(window, GWLP_USERDATA) != parent)
        return -1;

    InterlockedIncrement(&AnnoLoopbackProbeCounts.native_lobby_transitions);
    return (int)index;
}

static bool use_native_lobby_paint(unsigned char *frame)
{
    unsigned char *client;
    unsigned char *server;
#if defined(ANNO_DIRECT_TRIAL)
    client = *(unsigned char **)(frame + CLIENT_GLOBAL);
    if (direct_mode() && planned_guest(frame, client) && get16(client + 0x92) != 0)
        return true;
#endif
    return direct_mode() && local_host_objects(frame, &client, &server) &&
           get16(client + 0x92) != 0 && get16(client + 0x92) == get16(server + 0x5b0);
}

/* The stock native child was configured to be hidden behind the online
   overlay. Only its isolated, accepted local session uses native paint. */
__declspec(dllexport) void AnnoLoopbackLobbyPaintSetup(void)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!frame)
        return;
    const bool paint = use_native_lobby_paint(frame);
    frame[SUPPRESS_NATIVE_PAINT] = paint ? 0 : 1;
    if (paint)
        InterlockedIncrement(&AnnoLoopbackProbeCounts.direct_lobby_render_setups);
}

static void menu_coop_sync_lobby_flags(unsigned char *frame, unsigned char *lobby);
static void menu_update_start_control(unsigned char *frame, unsigned char *lobby, const TrialSettings *plan);

__declspec(dllexport) void AnnoLoopbackLobbyUpdate(unsigned char *lobby)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!frame || !lobby)
        return;
    void **methods = *(void ***)lobby;
    frame[SUPPRESS_NATIVE_PAINT] =
        (unsigned char *)methods == frame + LOBBY_VTABLE && use_native_lobby_paint(frame) ? 0 : 1;
    menu_coop_sync_lobby_flags(frame, lobby);
    menu_update_start_control(frame, lobby, named_direct_session(frame));
}

static uint32_t native_checksum(const unsigned char *packet, int length)
{
    uint32_t sum = 0;
    for (int offset = 0; offset + 1 < length; offset += 2) {
        if (offset < 4 || offset >= 8)
            sum += get16(packet + offset);
    }
    return ~((sum & 0xffff) + (sum >> 16));
}

static int pre_session_kind(const unsigned char *packet, int length,
                            const unsigned char *game_id)
{
    if (length < BODY_AT + GAME_ID_SIZE || length > 0x1000 ||
        get16(packet) != 0 || get16(packet + 2) != length ||
        packet[8] != 0 || memcmp(packet + BODY_AT, game_id, GAME_ID_SIZE) != 0)
        return 0;

    int kind = packet[9];
    if (kind == DISCOVERY) {
        if (length != BODY_AT + GAME_ID_SIZE)
            return 0;
    } else if (kind == JOIN) {
        if (length < 47)
            return 0;
        const unsigned int name_bytes = packet[28];
        if ((name_bytes & 1) || (unsigned int)length != 47 + name_bytes ||
            packet[length - 1] != 0)
            return 0;
    } else {
        return 0;
    }

    return get32(packet + 4) == native_checksum(packet, length) ? kind : 0;
}

#if defined(ANNO_LOOPBACK_FIXTURE)
__declspec(dllexport) int AnnoLoopbackClassify(
    const unsigned char *packet, int length, const unsigned char *game_id)
{
    return pre_session_kind(packet, length, game_id);
}
#endif

#include "menu_room_discovery.h"

static int queue_request(unsigned char *frame, unsigned char *server,
                         const unsigned char *packet, int length, int kind,
                         const struct sockaddr_in *sender, unsigned int seat, const unsigned char *ticket)
{
    SessionQueue *queue = (SessionQueue *)(server + 0xfe0);
    HANDLE mutex = *(HANDLE *)(server + 0x5a8);
    DWORD wait = WaitForSingleObject(mutex, 100);
    if (wait != WAIT_OBJECT_0) {
        if (wait == WAIT_ABANDONED)
            ReleaseMutex(mutex);
        return 0;
    }

    int queued = 0;
    if (!server[0x5b2] || !server[0x112] || queue->head || queue->tail || !queue->begin ||
        queue->capacity != queue->begin + NATIVE_RESERVED_SLOTS ||
        queue->end < queue->begin || queue->end > queue->capacity)
        goto unlock;
    const bool room = seat == MENU_ROOM_NEXT_SEAT;
    unsigned int admitted_peer = MENU_ROOM_NO_SEAT;
    if (room) {
        seat = menu_room_queue_seat(server, packet, (unsigned int)length, kind, sender, ticket, &admitted_peer);
        if (seat >= MENU_ROOM_SEATS) goto unlock;
    } else if (kind == JOIN) {
        for (size_t index = 0; index < 8; ++index) {
            const bool occupied = get16(server + 0xDBE + 24 * index) != 0;
            if (occupied != (index < seat))
                goto unlock;
        }
    }

    SessionRequest **slot = queue->begin;
    while (slot < queue->end && *slot)
        ++slot;
    if (slot == queue->capacity)
        goto unlock;

    void *(*const allocate)(size_t) = (void *(*)(size_t))(frame + NATIVE_ALLOC);
    void (*const release)(void *, size_t) = (void (*)(void *, size_t))(frame + NATIVE_FREE);
    void (*const link)(SessionQueue *, SessionRequest *) =
        (void (*)(SessionQueue *, SessionRequest *))(frame + NATIVE_LINK);

    SessionRequest *request = allocate(sizeof(*request));
    if (!request)
        goto unlock;
    const size_t payload_size = (size_t)(length - BODY_AT);
    unsigned char *payload = allocate(payload_size);
    if (!payload) {
        release(request, sizeof(*request));
        goto unlock;
    }
    memcpy(payload, packet + BODY_AT, payload_size);
    *request = (SessionRequest){
        .kind = (uint64_t)kind, .payload = payload, .sender = *sender,
        .overlay_fields = (uint64_t)seat << 32,
    };
    *slot = request;
    if (slot == queue->end) {
        ++queue->end;
        queue->size = (uint32_t)(queue->end - queue->begin);
    }
    link(queue, request);
    if (room) menu_room_request_queued(kind, sender, admitted_peer);
    queued = 1;

unlock:
    ReleaseMutex(mutex);
    return queued;
}

#if defined(ANNO_DIRECT_TRIAL)
static struct {
    SOCKET listener;
    unsigned short discovered_port;
    bool join_queued;
} guest_admission;

static bool same_endpoint(const struct sockaddr_in *first, const struct sockaddr_in *second)
{
    return first->sin_family == AF_INET && second->sin_family == AF_INET &&
           first->sin_addr.s_addr == second->sin_addr.s_addr && first->sin_port == second->sin_port;
}

static bool expected_guest(unsigned char *server, SOCKET listener, const struct sockaddr_in *sender,
                           bool established)
{
    const TrialSettings *const plan = settings();
    if (plan->role != TRIAL_HOST || listener != guest_admission.listener ||
        sender->sin_addr.s_addr != plan->peer || !sender->sin_port)
        return false;
    const struct sockaddr_in *const guest_slot = (const struct sockaddr_in *)(server + 0xdd4);
    if (established)
        return guest_admission.join_queued && sender->sin_port == guest_admission.discovered_port &&
               same_endpoint(guest_slot, sender) && get32(server + 0xde8) == 1;
    return !guest_admission.join_queued && get16(server + 0xdbe) != 0 && guest_slot->sin_port == 0;
}
#endif

__declspec(dllexport) int WSAAPI AnnoLoopbackBind(
    SOCKET listener, const struct sockaddr *address, int address_length)
{
    if (address_length != sizeof(struct sockaddr_in) || !address || address->sa_family != AF_INET) {
        WSASetLastError(WSAEINVAL);
        return SOCKET_ERROR;
    }
    struct sockaddr_in loopback = *(const struct sockaddr_in *)address;
    if (loopback.sin_port != htons(OWN_HOST_PORT) || loopback.sin_addr.s_addr != 0) {
        WSASetLastError(WSAEADDRNOTAVAIL);
        return SOCKET_ERROR;
    }
#if defined(ANNO_DIRECT_TRIAL)
    const unsigned int role = settings()->role;
    if (role != TRIAL_HOST && role != TRIAL_DEFAULT) {
        WSASetLastError(WSAEINVAL);
        return SOCKET_ERROR;
    }
#endif
    loopback.sin_addr.s_addr = host_address();
    loopback.sin_port = htons(trial_host_port());
    int result = bind(listener, (const struct sockaddr *)&loopback, sizeof(loopback));
    if (result == 0) {
#if defined(ANNO_DIRECT_TRIAL)
        menu_room_reset_listener(listener);
        guest_admission.listener = listener;
        guest_admission.discovered_port = 0;
        guest_admission.join_queued = false;
#endif
        InterlockedIncrement(&AnnoLoopbackProbeCounts.host_binds);
    }
    return result;
}

__declspec(dllexport) int WSAAPI AnnoLoopbackReceive(
    SOCKET listener, char *buffer, int capacity, int flags,
    struct sockaddr *address, int *address_length)
{
    const int received = recvfrom(listener, buffer, capacity, flags, address, address_length);
    if (received <= 0)
        return received;
    if (received < 8 || !address || *address_length != sizeof(struct sockaddr_in)) {
#if defined(ANNO_DIRECT_TRIAL)
        if (settings()->role == TRIAL_HOST)
            return 0;
#endif
        return received;
    }
    const struct sockaddr_in *sender = (const struct sockaddr_in *)address;
    if (sender->sin_family != AF_INET)
        return 0;

    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    unsigned char *client;
    unsigned char *server;
    if (!local_host_objects(frame, &client, &server) || *(SOCKET *)(server + 0x150) != listener) {
#if defined(ANNO_DIRECT_TRIAL)
        if (settings()->role == TRIAL_HOST)
            return 0;
#endif
        return received;
    }

    struct sockaddr_in self;
    int self_length = sizeof(self);
    SOCKET self_socket = *(SOCKET *)(client + 0x40);
    const bool own_packet = sender->sin_addr.s_addr == host_address() &&
        self_socket != INVALID_SOCKET && self_socket != listener && sender->sin_port &&
        getsockname(self_socket, (struct sockaddr *)&self, &self_length) == 0 &&
        self_length == sizeof(self) && self.sin_family == AF_INET && self.sin_port == sender->sin_port &&
        (self.sin_addr.s_addr == 0 || self.sin_addr.s_addr == sender->sin_addr.s_addr);
    const unsigned char *packet = (const unsigned char *)buffer;
    const bool established = get16(packet) != 0;
    unsigned int seat = 0;
    if (own_packet) {
        InterlockedIncrement(&AnnoLoopbackProbeCounts.self_receives);
    } else {
#if defined(ANNO_DIRECT_TRIAL)
        if (menu_room_transport(settings())) {
            if (!established && !local_session_ready(frame)) return 0;
            seat = menu_room_receive_seat(server, listener, sender, established);
            if (seat == MENU_ROOM_NO_SEAT) return 0;
        } else {
            if (!expected_guest(server, listener, sender, established) ||
                (!established && !local_session_ready(frame)))
                return 0;
            seat = 1;
        }
#else
        return received;
#endif
    }

    /* The pinned caller reserves 24 bytes. Winsock fills only the first 16.
       Keep the same locally assigned index in both native address records. */
    const uint64_t trailer = (uint64_t)seat << 32;
    memcpy((unsigned char *)address + sizeof(*sender), &trailer, sizeof(trailer));
    if (established) {
        InterlockedIncrement(&AnnoLoopbackProbeCounts.stock_receives);
        return received;
    }
    if (!server[0x1011] || !server[0x5b2] || get16(client + 0x6a) != 0 ||
        memcmp(server + 0x57c, client + 0x98, GAME_ID_SIZE) != 0) {
        InterlockedIncrement(&AnnoLoopbackProbeCounts.rejected_handshakes);
        return 0;
    }
    const unsigned char *ticket = NULL;
    int stock_length = received;
    if (seat == MENU_ROOM_NEXT_SEAT && menu_internet_room(settings())) {
        ticket = menu_room_read_discovery_ticket(packet, received);
        if (ticket) stock_length = MENU_ROOM_DISCOVERY_STOCK_SIZE;
    }
    const int kind = pre_session_kind(packet, stock_length, server + 0x57c);
    if (!kind) {
        InterlockedIncrement(&AnnoLoopbackProbeCounts.rejected_handshakes);
        return 0;
    }
#if defined(ANNO_DIRECT_TRIAL)
    if (seat == 1 && (guest_admission.discovered_port
                      ? guest_admission.discovered_port != sender->sin_port
                      : kind != DISCOVERY))
        return 0;
#endif
    if (!queue_request(frame, server, packet, stock_length, kind, sender, seat, ticket)) {
        InterlockedIncrement(&AnnoLoopbackProbeCounts.queue_unavailable);
        return 0;
    }
#if defined(ANNO_DIRECT_TRIAL)
    if (seat == 1) {
        guest_admission.discovered_port = sender->sin_port;
        guest_admission.join_queued = kind == JOIN;
    }
#endif
    InterlockedIncrement(kind == DISCOVERY ? &AnnoLoopbackProbeCounts.queued_discoveries
                                           : &AnnoLoopbackProbeCounts.queued_joins);
    return 0;
}

#include "lobby_roster.h"

#ifdef ANNO_NAVY_OVERHAUL
#include "menu_factory_types.h"
static bool navy_prepare_session(unsigned char *frame);
static void navy_snapshot_players(unsigned char *frame);
#endif
#include "menu_coop.h"
#ifdef WS_UNIFIED_WORLD
#include "menu_shared_scene.h"
#endif
#include "lobby_start.h"
#include "lobby_background.h"

#include "coop_selection.h"
