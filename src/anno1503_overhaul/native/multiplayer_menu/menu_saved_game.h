/* The stock guest receives the selected filename but never visits the host's
 * multiplayer Load Game selector. Keep the profile choice local. Neither
 * machine's profile directory is sent in the selection packet. */
enum {
    MENU_SELECTION_BYTES = 0x1ac,
    MENU_MP_PROFILE = 0xc7c40,
    MENU_DOCUMENTS = 0xc7040,
    MENU_ADDON = 0xc6c09,
    MENU_SAVED_HEADS = 0x243c,
    MENU_SAVED_HIGHEST = 0x30f4,
    MENU_HEAD_SIZE = 0x6c,
    MENU_HEAD_LIMIT = 30,
    MENU_HEAD_NAME = 8,
    MENU_HEAD_GUID = 0x38,
    MENU_HEAD_FLAG = 0x4c,
};

_Static_assert(MENU_SAVED_HEADS + MENU_HEAD_LIMIT * MENU_HEAD_SIZE == MENU_LOBBY_COLOUR_TABLE,
               "Native player table must end at the flag controls");

static bool menu_saved_pair(const TrialSettings *plan)
{
    return plan && !menu_room_transport(plan) &&
           (plan->role == TRIAL_HOST || plan->role == TRIAL_GUEST);
}

/* Read only the local file header, including when there is no scenario
 * catalog entry for the saved world. Preserve the game's own manifest,
 * open-file and version checks. Never infer the edition from the peer. */
static bool menu_saved_edition(unsigned char *frame, const char *profile)
{
    const char *const filename = (const char *)frame + MENU_COOP_SCENARIO_NAME;
    const char *const directory = (const char *)frame + MENU_DOCUMENTS;
    char path[MAX_PATH];
    if (!menu_save_filename(filename) || !profile || !*profile)
        return false;
    const size_t length = strlen(filename);
    const size_t root = strnlen(directory, MAX_PATH);
    if (!root || root + sizeof("\\SaveGame\\") + strlen(profile) + 1 + length > sizeof path)
        return false;
    memcpy(path, directory, root);
    memcpy(path + root, "\\SaveGame\\", sizeof("\\SaveGame\\"));
    strcat(path, profile);
    strcat(path, "\\");
    strcat(path, filename);
    HANDLE file = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE)
        return false;
    unsigned char header[16];
    DWORD read = 0;
    const bool complete = ReadFile(file, header, sizeof header, &read, NULL) && read == sizeof header;
    CloseHandle(file);
    if (!complete)
        return false;
    if (memcmp(header, "ANNO", sizeof("ANNO")) == 0)
        frame[MENU_ADDON] = 0;
    else if (memcmp(header, "ANNOADDON1", sizeof("ANNOADDON1")) == 0)
        frame[MENU_ADDON] = 1;
    else
        return false;
    return true;
}

static void menu_receive_selection(unsigned char *frame, const void *payload, unsigned int length,
                                   const TrialSettings *plan)
{
    if (!payload || length > MENU_SELECTION_BYTES)
        return;
    memcpy(frame + MENU_COOP_SCENARIO_NAME, payload, length);
    if (length != MENU_SELECTION_BYTES || !menu_saved_pair(plan) || plan->role != TRIAL_GUEST)
        return;
    const bool saved = frame[MENU_COOP_SCENARIO_MODE] == 1;
    frame[MENU_MP_PROFILE] = saved;
    char profile[50];
    if (saved && menu_copy_save_profile(profile))
        menu_saved_edition(frame, profile);
}

__declspec(dllexport) void AnnoMenuReceiveSelection(const void *payload, unsigned int length)
{
    unsigned char *const frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (frame)
        menu_receive_selection(frame, payload, length, named_direct_session(frame));
}

/* HEAD GUIDs can be zero in fresh LAN saves. Match the occupied human
 * records, never their archive order, their current seat or a guessed flag.
 * A stock refresh may have copied a name into a vacant 0xff placeholder. */
static bool menu_saved_players(unsigned char *lobby, const TrialSettings *plan, unsigned char *heads[2])
{
    /* The reader includes the special seat 31 in its maximum but only
     * materializes player records for indices 0 through 29. */
    const uint32_t highest = get32(lobby + MENU_SAVED_HIGHEST);
    if (highest > 31 || !plan->host_name[0] || !plan->guest_name[0] ||
        _stricmp(plan->host_name, plan->guest_name) == 0)
        return false;
    heads[0] = heads[1] = NULL;
    for (unsigned int i = 0; i <= highest && i < MENU_HEAD_LIMIT; ++i) {
        unsigned char *const head = lobby + MENU_SAVED_HEADS + i * MENU_HEAD_SIZE;
        const uint32_t kind = get32(head);
        if ((kind != 8 && kind != 11) || head[MENU_HEAD_FLAG] == 0xff)
            continue;
        const char *const name = (const char *)head + MENU_HEAD_NAME;
        if (!menu_native_flag(head[MENU_HEAD_FLAG]) || !memchr(name, 0, MENU_HEAD_GUID - MENU_HEAD_NAME))
            return false;
        const int id = !strcmp(name, plan->host_name) ? 0 : !strcmp(name, plan->guest_name) ? 1 : -1;
        if (id < 0 || heads[id])
            return false;
        heads[id] = head;
    }
    /* A co-op save records only the host's nation. Never convert a
       two-nation save by dropping the guest or choosing a vacant seat. */
    if (menu_coop_plan(plan))
        return heads[0] && !heads[1];
    return heads[0] && heads[1] && heads[0][MENU_HEAD_FLAG] != heads[1][MENU_HEAD_FLAG];
}

static bool menu_saved_bind(unsigned char *frame, unsigned char *lobby, const TrialSettings *plan,
                            unsigned char *heads[2])
{
    unsigned char *nodes[2];
    if (!menu_saved_pair(plan) || plan->role != TRIAL_HOST ||
        frame[MENU_COOP_SCENARIO_MODE] != 1 || *(void **)lobby != frame + LOBBY_VTABLE ||
        !menu_live_pair(*(unsigned char **)(frame + ROSTER_GLOBAL), nodes) ||
        !menu_saved_players(lobby, plan, heads))
        return false;
    for (unsigned int i = 0; i < 2; ++i) {
        const unsigned char flag = heads[menu_coop_plan(plan) ? 0 : i][MENU_HEAD_FLAG];
        if (nodes[i][NODE_COLOR] != flag) {
            nodes[i][NODE_COLOR] = flag;
            frame[MENU_COOP_ROSTER_DIRTY] = 1;
        }
    }
    return true;
}

/* Both the roster event and the normal lobby tick call +1b8. Its stock
 * saved-game path refreshes GUIDs but also writes transport account names
 * over the two display names. Keep the latter stable across later ticks. */
static void menu_update_start_control(unsigned char *frame, unsigned char *lobby, const TrialSettings *plan)
{
    unsigned char *heads[2];
    const bool bound = menu_saved_bind(frame, lobby, plan, heads);
    void **const methods = *(void ***)lobby;
    void (*const update)(void *) = (void (*)(void *))methods[0x1b8 / sizeof(void *)];
    update(lobby);
    if (bound) {
        memcpy(heads[0] + MENU_HEAD_NAME, plan->host_name, strlen(plan->host_name) + 1);
        if (heads[1])
            memcpy(heads[1] + MENU_HEAD_NAME, plan->guest_name, strlen(plan->guest_name) + 1);
    }
}

__declspec(dllexport) void AnnoMenuRosterStartControl(unsigned char *lobby)
{
    unsigned char *const frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (frame && lobby)
        menu_update_start_control(frame, lobby, named_direct_session(frame));
}

/* Load assigns the current GUID of each matched roster node (cap 0xe).
 * Select this machine by that same value, even after switching profiles. */
static bool menu_resume_local_id(unsigned char *frame, const TrialSettings *plan, void *destination)
{
    unsigned char *nodes[2];
    unsigned char *const roster = *(unsigned char **)(frame + ROSTER_GLOBAL);
    if (!menu_saved_pair(plan) || frame[MENU_COOP_SCENARIO_MODE] != 1 ||
        !menu_live_pair(roster, nodes))
        return false;
    const unsigned int local = get32(frame + MENU_LOBBY_LOCAL_ID);
    const bool shared = menu_coop_plan(plan);
    if (local != (plan->role == TRIAL_GUEST ? 1u : 0u) ||
        (nodes[0][NODE_COLOR] == nodes[1][NODE_COLOR]) != shared ||
        !menu_native_flag(nodes[0][NODE_COLOR]) || !menu_native_flag(nodes[1][NODE_COLOR]))
        return false;
    /* Frame +560cc assigns the first matching node in linked-list order.
       Both connections must look up that same World GUID in co-op. The
       roster itself keeps both connection GUIDs and socket IDs intact. */
    const unsigned char *const owner = shared ? *(unsigned char **)(roster + 0x20) : nodes[local];
    memcpy(destination, owner + 0x10, 16);
    return true;
}

__declspec(dllexport) void *AnnoMenuResumeLocalId(void *context, void *destination)
{
    unsigned char *const frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!frame || menu_resume_local_id(frame, named_direct_session(frame), destination))
        return destination;
    void *(*const original)(void *, void *, bool) = (void *(*)(void *, void *, bool))(frame + 0x38a80);
    return original(context, destination, false);
}
