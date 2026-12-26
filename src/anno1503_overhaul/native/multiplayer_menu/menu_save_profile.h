/* Capture the selected local profile before the native menu can replace it
   with an overlay name. The network initializer can supply a fallback only
   when no local profile was selected. A new plan clears the selection. */
enum { MENU_CURRENT_PROFILE = 0xc6c90, MENU_PATH_FORMATTER = 0x13a0 };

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
    if (!menu_save_profile[0])
        memcpy(menu_save_profile, profile, length + 1);
    ReleaseSRWLockExclusive(&menu_plan_lock);
    return true;
}

static bool menu_begin_save_profile(const unsigned char *frame)
{
    const char *selected = (const char *)frame + MENU_CURRENT_PROFILE;
    return !*selected || menu_remember_save_profile(selected);
}

static bool menu_copy_save_profile(char destination[50])
{
    AcquireSRWLockShared(&menu_plan_lock);
    const size_t length = strlen(menu_save_profile);
    memcpy(destination, menu_save_profile, length + 1);
    ReleaseSRWLockShared(&menu_plan_lock);
    return length != 0;
}

typedef int (*MenuPathFormatter)(char *, const char *, ...);

/* The Load Game list runs before the guest has joined. It cannot depend on
   a full roster. Only an active direct plan has a retained local profile.
   The same eight native callers also serve ordinary singleplayer paths. */
static int menu_format_save_path(MenuPathFormatter format_path, char *path, const char *format,
                                 const char *documents, const char *directory,
                                 const char *profile, const char *filename)
{
    char local[50];
    if (direct_mode() && menu_copy_save_profile(local)) {
        if (strnlen(documents, MAX_PATH) + strlen(directory) + strlen(local) +
            strnlen(filename, MAX_PATH) + 3 >= MAX_PATH) {
            path[0] = 0;
            return -1;
        }
        profile = local;
    }
    return format_path(path, format, documents, directory, profile, filename);
}

__declspec(dllexport) int AnnoMenuSavePath(char *path, const char *format, const char *documents,
                                          const char *directory, const char *profile, const char *filename)
{
    unsigned char *frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    if (!frame) {
        path[0] = 0;
        return -1;
    }
    return menu_format_save_path((MenuPathFormatter)(frame + MENU_PATH_FORMATTER), path, format,
                                 documents, directory, profile, filename);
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
