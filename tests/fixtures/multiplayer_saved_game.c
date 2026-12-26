#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>
#include <stdio.h>
#include "multiplayer_adapter.c"

static unsigned char frame[0xd0000], lobby[0x3200], roster[0x30], host[0x50], guest[0x50], kicks[16];
static unsigned char *first, *second;
static TrialSettings plan = {.role=TRIAL_HOST, .host_name="North", .guest_name="South"};
static int refreshed;

static void native_refresh(void *target)
{
    assert(target == lobby);
    ++refreshed;
    /* +4b520 writes transient account names on every update. */
    memcpy(first + MENU_HEAD_NAME, "clientA", 8);
    if (second[MENU_HEAD_FLAG] != 255)
        memcpy(second + MENU_HEAD_NAME, "clientB", 8);
}

static void edition(void)
{
    unsigned char packet[MENU_SELECTION_BYTES] = "roundtrip.sav";
    plan.role = TRIAL_GUEST;
    menu_set_plan(&plan);
    assert(menu_remember_save_profile("Native_1"));
    strcpy((char *)frame + MENU_DOCUMENTS, ".");
    frame[MENU_ADDON] = 1;
    packet[0x124] = 1;
    menu_receive_selection(frame, packet, sizeof packet, &plan);
    assert(!frame[MENU_ADDON] && frame[MENU_MP_PROFILE] == 1);
    assert(!memcmp(frame + MENU_COOP_SCENARIO_NAME, packet, sizeof packet));
    strcpy((char *)packet, "expansion.sav");
    menu_receive_selection(frame, packet, sizeof packet, &plan);
    assert(frame[MENU_ADDON] == 1);
    strcpy((char *)packet, "invalid.sav");
    menu_receive_selection(frame, packet, sizeof packet, &plan);
    assert(frame[MENU_ADDON] == 1);
    assert(!menu_saved_edition(frame, "Native_1"));
    strcpy((char *)packet, "..\\roundtrip.sav");
    menu_receive_selection(frame, packet, sizeof packet, &plan);
    assert(!menu_saved_edition(frame, "Native_1"));
    packet[0x124] = 0;
    menu_receive_selection(frame, packet, sizeof packet, &plan);
    assert(!frame[MENU_MP_PROFILE]);
    packet[0x124] = 1;
    menu_receive_selection(frame, packet, sizeof packet, NULL);
    assert(!frame[MENU_MP_PROFILE]);
    plan.role = TRIAL_HOST;
}

static void negative_cases(void)
{
    unsigned char *heads[2];
    assert(menu_resume_problem(frame, lobby, NULL, kicks));
    assert(!menu_saved_bind(frame, lobby, &plan, heads)); /* guest not yet present */
    *(void **)(guest + 8) = host;
    assert(menu_saved_players(lobby, &plan, heads));
    assert(heads[0] == first && heads[1] == second);
    const unsigned char old = second[MENU_HEAD_FLAG];
    second[MENU_HEAD_FLAG] = first[MENU_HEAD_FLAG];
    assert(!menu_saved_bind(frame, lobby, &plan, heads));
    second[MENU_HEAD_FLAG] = 9;
    assert(!menu_saved_bind(frame, lobby, &plan, heads));
    second[MENU_HEAD_FLAG] = old;
    char saved[32];
    strcpy(saved, plan.guest_name);
    strcpy(plan.guest_name, "Other");
    assert(!menu_saved_bind(frame, lobby, &plan, heads));
    strcpy(plan.guest_name, plan.host_name);
    assert(!menu_saved_bind(frame, lobby, &plan, heads));
    strcpy(plan.guest_name, saved);
    unsigned char high = lobby[MENU_SAVED_HIGHEST];
    lobby[MENU_SAVED_HIGHEST] = 32;
    assert(!menu_saved_bind(frame, lobby, &plan, heads));
    lobby[MENU_SAVED_HIGHEST] = high;
    guest[0x10] = host[0x10];
    assert(!menu_saved_bind(frame, lobby, &plan, heads));
    guest[0x10] = 2;
    frame[MENU_COOP_SCENARIO_MODE] = 0;
    assert(!menu_saved_bind(frame, lobby, &plan, heads));
    frame[MENU_COOP_SCENARIO_MODE] = 1;
    memcpy(plan.signature, "ANNOCOOP", 8);
    assert(!menu_saved_bind(frame, lobby, &plan, heads));
    memcpy(plan.signature, "ANNOROOM", 8);
    plan.player_count = 3;
    plan.extra_guest_count = 1;
    assert(!menu_saved_bind(frame, lobby, &plan, heads));
    memset(plan.signature, 0, 8);
    plan.player_count = 2;
    plan.extra_guest_count = 0;
    assert(host[NODE_COLOR] == 255 && guest[NODE_COLOR] == 255 && !frame[MENU_COOP_ROSTER_DIRTY]);
}

static void shared_resume(void)
{
    unsigned char id[16], *heads[2], records[2 * ROSTER_RECORD_SIZE];
    memcpy(plan.signature, "ANNOCOOP", 8);
    plan.role = TRIAL_HOST;
    frame[MENU_LOBBY_LOCAL_ID] = 0;
    host[NODE_COLOR] = guest[NODE_COLOR] = 255;
    assert(!menu_saved_bind(frame, lobby, &plan, heads)); /* two occupied nations */
    second[MENU_HEAD_FLAG] = 255;
    strcpy((char *)second + MENU_HEAD_NAME, plan.host_name);
    assert(menu_saved_players(lobby, &plan, heads) && heads[0] == first && !heads[1]);
    first[MENU_HEAD_NAME] ^= 1;
    assert(menu_resume_problem(frame, lobby, &plan, kicks));
    first[MENU_HEAD_NAME] ^= 1;
    memcpy(plan.signature, "ANNOLAB1", 8);
    assert(!menu_saved_bind(frame, lobby, &plan, heads)); /* one nation cannot start versus */
    memcpy(plan.signature, "ANNOCOOP", 8);
    menu_set_plan(&plan);
    menu_update_start_control(frame, lobby, &plan);
    assert(!strcmp((char *)first + MENU_HEAD_NAME, plan.host_name));
    assert(!strcmp((char *)second + MENU_HEAD_NAME, plan.host_name));
    assert(host[NODE_COLOR] == first[MENU_HEAD_FLAG] && guest[NODE_COLOR] == host[NODE_COLOR]);
    assert(frame[MENU_COOP_ROSTER_DIRTY] && menu_resume_problem(frame, lobby, &plan, kicks));
    frame[MENU_COOP_ROSTER_DIRTY] = 0;
    assert(!menu_resume_problem(frame, lobby, &plan, kicks));
    memcpy(records, host + 0x10, ROSTER_RECORD_SIZE);
    memcpy(records + ROSTER_RECORD_SIZE, guest + 0x10, ROSTER_RECORD_SIZE);
    for (unsigned int role = 0; role < 2; ++role) {
        plan.role = role ? TRIAL_GUEST : TRIAL_HOST;
        frame[MENU_LOBBY_LOCAL_ID] = role;
        menu_set_plan(&plan);
        for (unsigned int reverse = 0; reverse < 2; ++reverse) {
            unsigned char *a = reverse ? guest : host, *b = reverse ? host : guest;
            *(void **)(roster + 0x20) = a;
            *(void **)(a + 8) = b;
            *(void **)(b + 8) = NULL;
            guest[NODE_COLOR] = 255;
            assert(!menu_resume_local_id(frame, &plan, id));
            assert(reconcile_guest_colors(a, b, records, sizeof records));
            assert(menu_resume_local_id(frame, &plan, id) && !memcmp(id, a + 0x10, 16));
            assert(host[0x10] == 1 && guest[0x10] == 2 && !host[0x20] && guest[0x20] == 1);
        }
    }
    edition(); /* Both the ordinary and co-op client select their own save folder. */
}

int main(int argc, char **argv)
{
    edition();
    *(void **)lobby = frame + LOBBY_VTABLE;
    *(void **)(frame + LOBBY_VTABLE + 0x1b8) = native_refresh;
    *(void **)(frame + ROSTER_GLOBAL) = roster;
    *(void **)(roster + 0x20) = guest; /* opposite the transport ID order */
    host[0x10] = 1;
    guest[0x10] = 2;
    guest[0x20] = 1;
    host[NODE_COLOR] = guest[NODE_COLOR] = 255;
    unsigned char *const table = lobby + MENU_SAVED_HEADS;
    lobby[MENU_SAVED_HIGHEST] = 31;
    memset(table, 0xff, MENU_HEAD_LIMIT * MENU_HEAD_SIZE);
    if (argc == 2) {
        /* Optional offline local replay of extracted HEAD records. */
        FILE *input = fopen(argv[1], "rb");
        assert(input && fread(table, MENU_HEAD_SIZE, MENU_HEAD_LIMIT, input) == MENU_HEAD_LIMIT);
        assert(fread(plan.host_name, 32, 1, input) && fread(plan.guest_name, 32, 1, input));
        assert(fgetc(input) == EOF && !fclose(input));
        unsigned char *heads[2];
        assert(menu_saved_players(lobby, &plan, heads));
        first = heads[0];
        second = heads[1];
    } else {
        first = table + 7 * MENU_HEAD_SIZE;
        second = table;
        memset(first, 0, MENU_HEAD_SIZE);
        memset(second, 0, MENU_HEAD_SIZE);
        first[0] = 8;
        second[0] = 11;
        first[MENU_HEAD_FLAG] = 7;
        second[MENU_HEAD_FLAG] = 3;
        strcpy((char *)first + MENU_HEAD_NAME, plan.host_name);
        strcpy((char *)second + MENU_HEAD_NAME, plan.guest_name);
        /* Empty human placeholders may contain stale names. Ignore AI. */
        memset(table + 8 * MENU_HEAD_SIZE, 0, 2 * MENU_HEAD_SIZE);
        table[8 * MENU_HEAD_SIZE] = table[9 * MENU_HEAD_SIZE] = 8;
        table[8 * MENU_HEAD_SIZE + MENU_HEAD_FLAG] = table[9 * MENU_HEAD_SIZE + MENU_HEAD_FLAG] = 255;
        strcpy((char *)table + 8 * MENU_HEAD_SIZE + MENU_HEAD_NAME, plan.host_name);
        memset(table + 2 * MENU_HEAD_SIZE, 0, MENU_HEAD_SIZE);
        table[2 * MENU_HEAD_SIZE] = 10;
        table[2 * MENU_HEAD_SIZE + MENU_HEAD_FLAG] = 4;
    }
    negative_cases();
    menu_update_start_control(frame, lobby, &plan);
    assert(refreshed == 1 && frame[MENU_COOP_ROSTER_DIRTY]);
    assert(host[NODE_COLOR] == first[MENU_HEAD_FLAG] && guest[NODE_COLOR] == second[MENU_HEAD_FLAG]);
    assert(menu_resume_problem(frame, lobby, &plan, kicks));
    unsigned char records[2 * ROSTER_RECORD_SIZE];
    memcpy(records, host + 0x10, ROSTER_RECORD_SIZE);
    memcpy(records + ROSTER_RECORD_SIZE, guest + 0x10, ROSTER_RECORD_SIZE);
    frame[MENU_COOP_ROSTER_DIRTY] = 0;
    menu_update_start_control(frame, lobby, &plan);
    assert(refreshed == 2 && !frame[MENU_COOP_ROSTER_DIRTY]);
    assert(!menu_resume_problem(frame, lobby, &plan, kicks));
    kicks[8] = 1;
    assert(menu_resume_problem(frame, lobby, &plan, kicks));
    kicks[8] = 0;
    unsigned char id[16];
    assert(menu_resume_local_id(frame, &plan, id) && !memcmp(id, host + 0x10, 16));
    plan.role = TRIAL_GUEST;
    host[NODE_COLOR] = guest[NODE_COLOR] = 255;
    assert(!menu_resume_local_id(frame, &plan, id));
    assert(reconcile_guest_colors(guest, host, records, sizeof records));
    assert(host[NODE_COLOR] == first[MENU_HEAD_FLAG] && guest[NODE_COLOR] == second[MENU_HEAD_FLAG]);
    assert(!menu_resume_local_id(frame, &plan, id)); /* wrong local id */
    frame[MENU_LOBBY_LOCAL_ID] = 1;
    assert(menu_resume_local_id(frame, &plan, id) && !memcmp(id, guest + 0x10, 16));
    shared_resume();
    return 0;
}
