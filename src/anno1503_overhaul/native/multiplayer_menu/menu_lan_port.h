/* The in-game LAN plan uses the paired UDP port. The native, Internet and
   historical trial plans retain the stock port. */
static uint16_t trial_host_port(void)
{
    const TrialSettings *const plan = settings();
    if (!plan->prefix && (plan->role == TRIAL_HOST || plan->role == TRIAL_GUEST) &&
        (memcmp(plan->signature, "ANNOLAB1", 8) == 0 ||
         memcmp(plan->signature, "ANNOCOOP", 8) == 0 ||
         (menu_room_transport(plan) && !menu_internet_room(plan))))
        return ANNO_PAIRED_LAN_PORT;
    return OWN_HOST_PORT;
}

/* Stock client initialization calls htons(61503) before starting its receiver. */
__declspec(dllexport) u_short WSAAPI AnnoTrialPeerPort(u_short port)
{
    return htons(port == OWN_HOST_PORT ? trial_host_port() : port);
}
