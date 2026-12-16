/* The direct client receives the native local profile before any roster
   alias is applied. Retain its exact ANSI bytes for this menu session. */
static bool menu_remember_save_profile(const char *profile)
{
    if (!profile)
        return false;
    size_t length = 0;
    while (length < sizeof menu_save_profile && profile[length]) {
        if ((unsigned char)profile[length] < 32 || strchr("\\/:*?\"<>|", profile[length]))
            return false;
        ++length;
    }
    if (!length || length == sizeof menu_save_profile ||
        profile[length - 1] == '.' || profile[length - 1] == ' ')
        return false;
    AcquireSRWLockExclusive(&menu_plan_lock);
    memcpy(menu_save_profile, profile, length + 1);
    ReleaseSRWLockExclusive(&menu_plan_lock);
    return true;
}

static bool menu_copy_save_profile(char destination[50])
{
    AcquireSRWLockShared(&menu_plan_lock);
    const size_t length = strlen(menu_save_profile);
    memcpy(destination, menu_save_profile, length + 1);
    ReleaseSRWLockShared(&menu_plan_lock);
    return length != 0;
}

static bool menu_save_path_caller(uintptr_t caller, uintptr_t frame, uintptr_t view)
{
    if (frame && caller == frame + 0x23f44) /* NetClient::SetProfilePath */
        return true;
    if (!view)
        return false;
    switch (caller - view) {
    case 0x1f0cd: /* tView::GetSaveGame */
    case 0x868a0: /* selected save */
    case 0x86cb3: /* load list */
    case 0x8bbc3: /* save list */
    case 0x8cce3: /* delete selected save */
        return true;
    default:
        return false;
    }
}

static int menu_read_save_profile(unsigned char *caps, const unsigned char *player, bool file_path)
{
    /* Preserve the native 0x3d getter for every simulation, serialization
       and single-player read. In particular Frame+0x767a8 round-trips the
       identities of all players, including the remote one. */
    caps[8] = 0;
    if (file_path) {
        menu_copy_save_profile((char *)caps + 8);
    } else {
        const char *profile = *(const char *const *)(player + 0x40);
        if (profile)
            memcpy(caps + 8, profile, strlen(profile) + 1);
    }
    return 1;
}
